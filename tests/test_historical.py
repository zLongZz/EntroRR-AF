import json
import unittest

import numpy as np

from entrorr_af import classify_peaks
from study.historical import detect, historical_scores
from study.icentia import criteria, subject_tables, summarize


class HistoricalTests(unittest.TestCase):
    def test_detector_and_missing_minute(self):
        t = np.arange(15000)
        x = np.zeros_like(t, dtype=float)
        for i in range(1, 60):
            x += np.exp(-0.5 * ((t - 250*i - i % 3) / 3.0)**2)
        self.assertGreater(len(detect(x, 250)), 45)
        self.assertEqual(len(detect(np.zeros(15000), 250)), 0)
        self.assertEqual(historical_scores([np.full(15000, np.nan)], 250), [None])
        for sig, fs in [(x, 100), (np.full(15000, np.inf), 250), (np.zeros(4800), 80)]:
            with self.assertRaises(ValueError):
                detect(sig, fs)

    def test_historical_cutoff_does_not_replace_r1(self):
        finite = {"entropy": -1.4, "entropy_state": "finite", "rhythm": "AF"}
        u = classify_peaks([], 250)
        tables = subject_tables(["AF", "SR"], [finite, u], [-1.4, None])
        output = summarize([tables])
        self.assertEqual(output["K0_percent"]["Q_AF"][0], 100)
        self.assertEqual(output["historical_K0_percent"]["Q_AF"][0], 0)
        self.assertEqual(output["R1_minus_historical_K8_pp"]["G_SR"][0], 0)
        json.dumps(output, allow_nan=False)

    def test_criteria_are_joint_and_use_unrounded_bounds(self):
        paired = {"Q_bal": [1, 0.01, 2], "Q_AF": [0, -1, 1], "Q_SR": [0, -1, 1],
                  "G_AF": [0, -0.5, 1], "G_SR": [0, -0.5, 1], "G_all": [0, -0.5, 1]}
        self.assertTrue(criteria(paired)["all_met"])
        paired["G_all"][1] = -0.500001
        self.assertFalse(criteria(paired)["all_met"])
        paired["Q_bal"][1] = 0
        self.assertFalse(criteria(paired)["by_metric"]["Q_bal"])
