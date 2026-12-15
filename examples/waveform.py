"""Exercise the ECG array, WFDB file and CLI paths without downloading data."""
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
import wfdb

from entrorr_af import classify_ecg, classify_record

FS = 200
WIDTH = FS * 60


def pulses(centers):
    """Artificial 1 mV pulses for testing software, not a physiological ECG."""
    samples = np.zeros(WIDTH)
    pulse = np.exp(-0.5 * (np.arange(-15, 16) / 3.0)**2).round(3)
    for center in centers:
        samples[center - 15:center + 16] = pulse
    return samples


def main():
    regular = pulses([i * FS + 3 * (i % 4) for i in range(1, 60)])
    rng = Random(0)
    centers = [FS]
    while (peak := centers[-1] + rng.randint(90, 280)) < WIDTH - FS // 2:
        centers.append(peak)
    irregular = pulses(centers)

    # The last second is a partial window and should produce no label.
    waveform = np.concatenate([regular, irregular, np.zeros(FS)])
    direct = [classify_ecg(x, FS) for x in (regular, irregular)]
    with TemporaryDirectory() as folder:
        wfdb.wrsamp("synthetic", fs=FS, units=["mV"], sig_name=["ECG"],
                    p_signal=waveform[:, None], fmt=["16"], adc_gain=[1000.0],
                    baseline=[0], write_dir=folder)
        path = Path(folder) / "synthetic"
        rows = list(classify_record(path, all_windows=True))
        output = subprocess.check_output(
            [sys.executable, "-m", "entrorr_af", str(path), "--all"], text=True)
        cli = [json.loads(line) for line in output.splitlines()]

    if cli != rows or len(rows) != 2:
        raise RuntimeError("Expected two identical decisions from the CLI and file API")
    for i, (row, decision) in enumerate(zip(rows, direct, strict=True)):
        if row["start_sample"] != i * WIDTH or row["stop_sample"] != (i + 1) * WIDTH:
            raise RuntimeError("Unexpected minute boundary")
        if any(row[key] != value for key, value in decision.items()):
            raise RuntimeError("Waveform array and WFDB file produced different decisions")
        print(row["start_sample"], row["stop_sample"], row["rhythm"],
              row["peak_count"], row["entropy_state"])


if __name__ == "__main__":
    main()
