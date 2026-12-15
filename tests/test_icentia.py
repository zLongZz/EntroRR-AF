import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import wfdb

from entrorr_af import classify_peaks
from study.icentia import MINUTE, references, replay, subject_tables, summarize


class IcentiaTests(unittest.TestCase):
    def test_full_minute_requires_a_single_closed_region(self):
        m = MINUTE
        events = [(0, "(N"), (m - 1, ")"), (m, "(AFIB"), (2*m - 2, ")"),
                  (2*m, "(AFL"), (3*m - 1, ")"), (3*m, "(AFIB)"),
                  (4*m, "(N"), (4*m + 1, ")"), (4*m + 2, "(N"), (5*m - 1, ")"),
                  (5*m, "(AFIB"), (7*m - 1, ")")]
        self.assertEqual(references(events, 7*m + 1),
                         ["SR", None, None, None, None, "AF", "AF"])

    def test_invalid_regions_raise(self):
        for markers in ([(0, ")")], [(0, "(N")], [(0, "(N"), (1, "(AFIB")],
                        [(1, "(N"), (0, ")")], [(0, "(N"), (MINUTE, ")")],
                        [(0, "(N"), (1, ")"), (1, "(AFIB"), (2, ")")]):
            with self.assertRaises(ValueError):
                references(markers, MINUTE)

    def test_frozen_scenarios_and_unclassified_windows(self):
        u = classify_peaks(None, 100)
        finite = {"entropy": -1.4, "entropy_state": "finite", "rhythm": "AF"}
        fixed, calibrated = subject_tables(["AF", "SR"], [u, finite])
        self.assertEqual(calibrated.shape, (20, 3, 3))
        self.assertEqual(calibrated[:, 0, 2].sum(), 20)
        self.assertEqual(calibrated[:, 1, 0].sum(), 8)
        summary = summarize([(fixed, calibrated)])
        self.assertEqual(summary["K0_percent"]["Q_SR"][0], 0)
        self.assertEqual(summary["K8_percent"]["Q_SR"][0], 60)
        self.assertEqual(summary["K8_minus_K0_pp"]["G_all"][0], 0)
        json.dumps(summary, allow_nan=False)

    def test_wfdb_input_and_aggregate_output(self):
        m = MINUTE
        n = 69*m + 42
        with TemporaryDirectory() as folder:
            name = "synthetic_s00"
            wfdb.wrsamp(name, fs=250, units=["mV"], sig_name=["ECG"],
                        d_signal=np.zeros((n, 1), dtype=np.int64), fmt=["16"],
                        adc_gain=[1000.0], baseline=[0], write_dir=folder)
            wfdb.wrann(name, "atr", sample=np.array([0, m-1, m, 2*m-1]),
                       symbol=["+"] * 4, aux_note=["(N", ")", "(AFIB", ")"],
                       write_dir=folder)
            # Detector integration is covered separately by test_waveform.
            with patch("study.icentia.classify_ecg", return_value=classify_peaks([], 250)) as fn:
                summary = replay(Path(folder))
            self.assertEqual(fn.call_count, 69)
            self.assertEqual(summary["K0_reference_by_output"], [[0, 0, 1], [0, 0, 1], [0, 0, 67]])
            self.assertNotIn(name, json.dumps(summary))
