"""Rebuild threshold selection or the secondary replay from local WFDB records."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
import wfdb

from entrorr_af import classify_ecg
from entrorr_af.waveform import UNIT_TO_MV


def rhythm_changes(record):
    annotations = wfdb.rdann(str(record), "atr")
    groups = defaultdict(set)
    for time, note in zip(annotations.sample, annotations.aux_note):
        token = note.strip("\x00 ")
        if token.startswith("("):
            groups[int(time)].add(token)
    times = sorted(groups)
    tokens = [next(iter(groups[t])) if len(groups[t]) == 1 else None for t in times]
    return times, tokens


def reference(times, tokens, start, stop, source):
    """Use prevailing rhythm at start and changes strictly before stop."""
    lo = bisect_right(times, start) - 1
    if lo < 0:
        return "unknown"
    active = set(tokens[lo:bisect_left(times, stop)])
    if active == {"(AFIB"}:
        return "AF"
    if source and active and active <= {"(N", "(SBR"}:
        return "SR"
    if not source and active == {"(N"}:
        return "N"
    return "unknown"


def replay_record(record, source):
    header = wfdb.rdheader(str(record))
    fs = int(header.fs)
    if fs != header.fs or fs != (128 if source else 250):
        raise ValueError("Unexpected native sampling frequency")
    times, tokens = rhythm_changes(record)
    minute = 60 * fs
    n = header.sig_len // minute
    if source:
        starts = [0, 360, 720, 1080]
        block = 60
    else:
        if n < 120:
            raise ValueError("AFDB replay requires four distinct half-hour blocks")
        starts = np.linspace(0, n // 30 - 1, 4).round().astype(int) * 30
        block = 30
    for first in starts:
        first = int(first)
        if first >= n:
            continue
        last = min(n, first + block)
        signal = wfdb.rdrecord(str(record), sampfrom=first * minute,
                               sampto=last * minute, channels=[0])
        mv = signal.p_signal[:, 0] * UNIT_TO_MV[signal.units[0]]
        for index in range(first, last):
            start = index * minute
            ref = reference(times, tokens, start, start + minute, source)
            if source and ref == "unknown":
                continue
            offset = (index - first) * minute
            result = classify_ecg(mv[offset:offset + minute], fs)
            yield start, ref, result


def replay(folder, source):
    files = sorted(folder.glob("*.dat"))
    if not files:
        raise ValueError("Expected .dat, .hea and .atr files in the database directory")
    counts = defaultdict(Counter)
    rows = []
    for path in files:
        for start, ref, result in replay_record(path.with_suffix(""), source):
            counts[ref][result["rhythm"]] += 1
            if source:
                rows.append((path.stem, start, ref, result))
    summary = {"records": len(files), "windows": sum(c.total() for c in counts.values()),
               "reference_by_output": dict(counts)}
    if source:
        from .threshold import fit
        summary["selection"] = fit(rows)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=("ltafdb", "afdb"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.directory, args.dataset == "ltafdb"),
                     allow_nan=False, indent=2, sort_keys=True))
