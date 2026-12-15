"""Verify the published AFDB replay totals against local WFDB files."""
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import json
from pathlib import Path

from .replay import replay_record, rhythm_changes

# Columns follow the order AF, SR, U. These are aggregate checks, not inputs
# to the classifier. No individual predictions or record IDs are required.
OUTPUTS = ("AF", "SR", "U")
EXPECTED = {"AFIB": (962, 27, 0), "N": (134, 1488, 26),
            "outside_comparison": (25, 98, 0)}
OUTSIDE = {"AFL": 30, "mixed": 70, "missing_at_start": 23}


def outside_reason(times, tokens, start, stop):
    """Explain a window excluded by the AFDB reference rule in study.replay."""
    first = bisect_right(times, start) - 1
    if first < 0:
        return "missing_at_start"
    active = set(tokens[first:bisect_left(times, stop)])
    if None in active:
        return "conflicting_annotations"
    if len(active) > 1:
        return "mixed"
    token = active.pop()
    return {"(AFL": "AFL", "(J": "J"}.get(token, "unexpected_annotation")


def check(folder):
    files = sorted(folder.glob("*.dat"))
    if len(files) != 23:
        raise ValueError(f"Expected 23 AFDB waveforms, found {len(files)}")
    if any(not path.with_suffix(ext).is_file() for path in files for ext in (".atr", ".hea")):
        raise ValueError("Each .dat file needs a matching .atr and .hea file")
    rows = {name: Counter() for name in EXPECTED}
    outside = Counter()
    groups = {"AF": "AFIB", "N": "N", "unknown": "outside_comparison"}
    for path in files:
        record = path.with_suffix("")
        times, tokens = rhythm_changes(record)
        starts = set()
        for start, ref, result in replay_record(record, source=False):
            starts.add(start)
            rows[groups[ref]][result["rhythm"]] += 1
            if ref == "unknown":
                outside[outside_reason(times, tokens, start, start + 60 * 250)] += 1
        if len(starts) != 120:
            raise ValueError("Expected 120 distinct minutes per AFDB waveform")

    expected = {key: dict(zip(OUTPUTS, values)) for key, values in EXPECTED.items()}
    totals = {key: dict.fromkeys(OUTPUTS, 0) | dict(row) for key, row in rows.items()}
    return {
        "records": len(files),
        "windows": sum(r.total() for r in rows.values()),
        "in_comparison": rows["AFIB"].total() + rows["N"].total(),
        "reference_by_output": totals,
        "outside_reference_counts": dict(outside),
        "matches_published_counts": totals == expected and outside == OUTSIDE,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="AFDB v1.0.0 waveforms and annotations")
    args = parser.parse_args()
    try:
        report = check(args.directory)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True, indent=2))
    if not report["matches_published_counts"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
