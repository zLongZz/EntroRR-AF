"""Evaluate fixed R1 thresholds on a user-selected Icentia11k cohort."""
import argparse
import json
from pathlib import Path

import numpy as np
import wfdb

from entrorr_af import classify_ecg
from entrorr_af.core import _label
from .metrics import counts, evaluate, selection
from .threshold import score

# R1 cutoffs from the 20 main eight-person calibration scenarios, in order.
# Repeated cutoffs retain their original weight. Inference always uses K0.
K8_THRESHOLDS = (
    -1.3922212599997021, -1.2074184536476622, -1.1881833567738678, -1.5665878482992692,
    -1.5665878482992692, -1.5665878482992692, -1.3922212599997021, -1.2074184536476622,
    -1.5665878482992692, -1.2074184536476622, -1.1693834484859584, -1.5665878482992692,
    -1.2074184536476622, -1.5665878482992692, -1.1888876609486538, -0.9132701287581553,
    -1.3922212599997021, -1.3922212599997021, -1.5665878482992692, -1.5665878482992692,
)
MINUTE = 60 * 250


def references(events, n_samples):
    """Only an explicit, closed rhythm region can cover a full minute.

    Events are (sample, auxiliary text) for rhythm markers alone. The main
    study counted the sample carrying the closing marker as part of its region.
    """
    labels = [None] * (n_samples // MINUTE)
    opens = {"(N": "SR", "(AFIB": "AF", "(AFL": None}
    start = None
    previous = last_end = -1
    for position, note in events:
        pos = int(position)
        if not 0 <= pos < n_samples or pos < previous:
            raise ValueError("Invalid rhythm marker coordinate")
        previous = pos
        token = note.strip("\x00")
        if token in opens and start is None and pos > last_end:
            start, label = pos, opens[token]
        elif token == ")" and start is not None:
            for i in range((start + MINUTE - 1) // MINUTE, (pos + 1) // MINUTE):
                labels[i] = label
            start, last_end = None, pos
        elif token in ("(N)", "(AFIB)", "(AFL)") and start is None:
            continue  # point markers never extend to adjacent samples
        else:
            raise ValueError("Invalid or overlapping Icentia11k rhythm regions")
    if start is not None:
        raise ValueError("Unclosed rhythm region")
    return labels


def record_windows(path, *, historical=False):
    """Classify from waveform samples independently of reference annotations."""
    record = wfdb.rdrecord(str(path))
    if record.fs != 250 or record.n_sig != 1 or record.units != ["mV"]:
        raise ValueError("Expected single-channel 250 Hz Icentia11k data in mV")
    if record.sig_len // MINUTE != 69:
        raise ValueError("Expected 69 full minutes in the first segment")
    windows = record.p_signal[:69 * MINUTE, 0].reshape(69, MINUTE)
    results = [classify_ecg(window, 250) for window in windows]
    if historical:
        from .historical import historical_scores
        baseline = historical_scores(windows, 250)
    ann = wfdb.rdann(str(path), "atr")
    events = ((t, note) for t, symbol, note in
              zip(ann.sample, ann.symbol, ann.aux_note, strict=True) if symbol == "+")
    refs = references(events, record.sig_len)
    return (refs, results, baseline) if historical else (refs, results)


def _tables(refs, scores, thresholds):
    return counts(refs, [[_label(x, t) for x in scores] for t in thresholds])


def subject_tables(refs, results, baseline=None):
    """Build K0 and K8 tables for one subject from the same minute scores."""
    scores = [score(row) for row in results]
    k0 = counts(refs, [[row["rhythm"] for row in results]])
    k8 = _tables(refs, scores, K8_THRESHOLDS)
    if baseline is not None:
        from .historical import K0, K8
        return k0, k8, _tables(refs, baseline, [K0]), _tables(refs, baseline, K8)
    return k0, k8


def criteria(differences):
    """Apply the six study criteria to unrounded paired percentage points."""
    balanced, lower, _ = differences["Q_bal"]
    passed = {"Q_bal": bool(balanced >= 1 and lower > 0)}
    for metric in ("Q_AF", "Q_SR", "G_AF", "G_SR", "G_all"):
        margin = -1 if metric.startswith("Q_") else -0.5
        passed[metric] = bool(differences[metric][1] >= margin)
    return {"by_metric": passed, "all_met": all(passed.values())}


def summarize(tables):
    """Return aggregate estimates, with optional paired historical results."""
    fixed, calibrated, *baseline = zip(*tables, strict=True)
    matrix = np.sum(fixed, axis=(0, 1))
    summary = {
        "subjects": len(fixed),
        "windows": int(matrix.sum()),
        "K0_reference_by_output": matrix.tolist(),
        "K0_percent": evaluate(fixed),
        "K8_percent": evaluate(calibrated),
        "K8_minus_K0_pp": evaluate(calibrated, fixed),
        "K0_selection": selection(fixed),
        "K8_selection": selection(calibrated),
    }
    if baseline:
        old_fixed, old_calibrated = baseline
        difference = evaluate(calibrated, old_calibrated)
        summary.update(historical_K0_percent=evaluate(old_fixed),
                       historical_K8_percent=evaluate(old_calibrated),
                       R1_minus_historical_K8_pp=difference,
                       primary_criteria=criteria(difference))
    return summary


def replay(folder, *, historical=False):
    paths = sorted(folder.rglob("*_s00.dat"), key=lambda p: p.stem)
    if not paths or len({p.stem for p in paths}) != len(paths):
        raise ValueError("Expected one unique *_s00.dat per participant")
    tables = []
    for path in paths:
        refs, results, *old = record_windows(path.with_suffix(""), historical=historical)
        if not any(refs):
            raise ValueError("Cohort contains a participant without an AF or SR reference")
        tables.append(subject_tables(refs, results, *old))
    return summarize(tables)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="selected *_s00 WFDB triplets only")
    parser.add_argument("--historical", action="store_true",
                        help="also run the historical detector and paired K8 comparison")
    args = parser.parse_args()
    print(json.dumps(replay(args.directory, historical=args.historical), allow_nan=False, indent=2))
