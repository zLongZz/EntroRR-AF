"""Classify a local WFDB record or run the synthetic R-peak example."""
import argparse
import json

from . import classify_peaks, classify_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("record", nargs="?", help="local WFDB path without .hea or .dat")
    source.add_argument("--demo", action="store_true", help="synthetic peaks, no files required")
    parser.add_argument("--start", type=int, default=0, help="first sample (inclusive)")
    parser.add_argument("--lead", type=int, default=0, help="zero-based channel number")
    parser.add_argument("--all", action="store_true", help="all full minutes from --start")
    args = parser.parse_args()
    if args.demo:
        if args.start or args.lead or args.all:
            parser.error("Use --start, --lead and --all only with a recording")
        peaks = [100 * i + i % 3 for i in range(60)]
        print(json.dumps(classify_peaks(peaks, 100), allow_nan=False))
        return
    try:
        for row in classify_record(args.record, start=args.start, lead=args.lead,
                                   all_windows=args.all):
            print(json.dumps(row, allow_nan=False))
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
