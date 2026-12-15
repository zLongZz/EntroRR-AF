"""Stream one recording from a CSV with a zero-based sample column and one or more leads."""
import argparse
import csv
import json
import sys

from entrorr_af import classify_ecg
from entrorr_af.waveform import UNIT_TO_MV


def minutes(stream, fs, column, unit):
    """Require continuous sample numbers. Keep blank voltages as missing samples."""
    if fs <= 40:
        raise ValueError("XQRS requires a sampling rate above 40 Hz")
    reader = csv.reader(stream)
    header = next(reader, [])
    if header.count("sample") != 1 or column == "sample" or header.count(column) != 1:
        raise ValueError("Expected a sample column and a unique ECG column")
    index, lead = header.index("sample"), header.index(column)
    width, scale = 60 * fs, UNIT_TO_MV[unit]
    window = []
    count = 0
    for count, row in enumerate(reader, start=1):
        if len(row) != len(header) or int(row[index]) != count - 1:
            raise ValueError(f"Expected sample {count - 1} on CSV line {reader.line_num}")
        window.append(float(row[lead].strip() or "nan") * scale)
        if len(window) == width:
            yield {"start_sample": count - width, "stop_sample": count,
                   "fs": fs, "lead": column, **classify_ecg(window, fs)}
            window.clear()
    if count < width:
        raise ValueError("Need at least 60 seconds from one continuous recording")
    if window:
        print(f"Omitted {len(window)} trailing samples", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path")
    parser.add_argument("--fs", type=int, required=True, help="integer sampling rate in Hz")
    parser.add_argument("--column", required=True, help="ECG column name")
    parser.add_argument("--unit", required=True, choices=UNIT_TO_MV)
    args = parser.parse_args()
    try:
        with open(args.path, encoding="utf-8-sig", newline="") as stream:
            for row in minutes(stream, args.fs, args.column, args.unit):
                print(json.dumps(row, allow_nan=False))
    except (OSError, ValueError, RuntimeError, ImportError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
