import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import wfdb

from entrorr_af import classify_ecg, classify_record
from study.replay import reference


class WaveformTests(unittest.TestCase):
    def test_own_wfdb_record(self):
        fs = 200
        samples = np.arange(60 * fs)
        signal = np.zeros_like(samples, dtype=float)
        for i in range(1, 60):
            center = i * fs + (i % 4) * 3
            signal += np.exp(-0.5 * ((samples - center) / 3.0) ** 2)
        signal = signal.round(3)
        expected = classify_ecg(signal, fs)
        self.assertGreater(expected["peak_count"], 45)
        with TemporaryDirectory() as folder:
            values = np.r_[signal, signal, signal[:333]]
            wfdb.wrsamp("demo", fs=fs, units=["uV"], sig_name=["ECG"],
                        p_signal=(values * 1000)[:, None], fmt=["16"],
                        adc_gain=[1.0], baseline=[0], write_dir=folder)
            path = Path(folder) / "demo"
            rows = list(classify_record(path, all_windows=True))
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1]["start_sample"], 12000)
            self.assertEqual(expected["rhythm"], rows[0]["rhythm"])
            self.assertEqual(expected["peak_count"], rows[0]["peak_count"])
            self.assertEqual(rows[1], next(classify_record(path, start=12000)))
            json.dumps(rows, allow_nan=False)
            for kwargs in ({"start": 24000}, {"lead": 1}, {"start": -1}):
                with self.assertRaises(ValueError):
                    next(classify_record(path, **kwargs))

    def test_reference_rules_are_specific_to_database(self):
        times = [5, 105, 205, 305]
        tags = ["(N", "(SBR", "(AFIB", "(AFL"]
        self.assertEqual(reference(times, tags, 0, 5, True), "unknown")
        self.assertEqual(reference(times, tags, 5, 205, True), "SR")
        self.assertEqual(reference(times, tags, 5, 105, False), "N")
        self.assertEqual(reference(times, tags, 205, 305, False), "AF")
        self.assertEqual(reference(times, tags, 305, 405, False), "unknown")
        self.assertEqual(reference(times, tags, 200, 210, True), "unknown")
        self.assertEqual(reference([0], ["(J"], 0, 30, False), "unknown")
        self.assertEqual(reference([0, 20], ["(N", "(AFL"], 0, 30, False), "unknown")
