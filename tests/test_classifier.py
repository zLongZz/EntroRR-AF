import json
import math
import subprocess
import sys
import unittest

import numpy as np

from entrorr_af import K0_THRESHOLD, classify_ecg, classify_peak_train, classify_peaks
from entrorr_af.core import _label, _matches


class ClassifierTests(unittest.TestCase):
    def test_example_and_cli(self):
        result = classify_peaks([100 * i + i % 3 for i in range(60)], 100)
        self.assertEqual(result["rhythm"], "SR")
        self.assertEqual((result["short_matches"], result["long_matches"]), (513, 513))
        self.assertAlmostEqual(result["entropy"], -5.184065782068741)
        output = subprocess.check_output([sys.executable, "-m", "entrorr_af", "--demo"])
        self.assertEqual(json.loads(output), result)

    def test_missing_and_empty_are_distinct(self):
        missing = classify_ecg(np.full(6000, np.nan), 100)
        self.assertEqual(missing, classify_peaks(None, 100))
        self.assertEqual(missing["unresolved_reason"], "source_missing")
        self.assertIsNone(missing["peak_count"])
        for peaks, reason in [([], "zero_source_peaks"), ([5], "one_source_peak"),
                              ([5, 6], "all_rr_filtered")]:
            r = classify_peaks(peaks, 100)
            self.assertEqual((r["rhythm"], r["unresolved_reason"]), ("U", reason))

    def test_inclusive_rr_filter_and_gap(self):
        r = classify_peaks([0, 29, 59, 259, 460, 560, 660, 760], 100)
        self.assertEqual(r["kept_rr_count"], 5)
        self.assertEqual(r["template_starts"], 1)
        self.assertEqual(r["entropy_state"], "insufficient_rr")

    def test_gap_and_variance(self):
        self.assertEqual(classify_peaks(range(0, 6000, 85), 100)["entropy_state"],
                         "zero_variance")
        peaks = np.r_[10, 10 + np.cumsum(np.tile([65, 68, 65, 66], 10))]
        r = classify_peaks(peaks, 100)
        self.assertTrue(r["gap_at_least_30s"])
        self.assertEqual(r["rhythm"], "SR")
        self.assertTrue(classify_peaks([10, 3010, 5990], 100)["gap_at_least_30s"])
        self.assertFalse(classify_peaks([10, 3009, 5990], 100)["gap_at_least_30s"])

    def test_cross_run_matching_at_tolerance(self):
        left = np.array([0, 1, 2, 5, 6, 7])
        x = np.array([1, 2, 3, 2, 1, 5])
        self.assertEqual(_matches(x, left, left + 1, 1.0), (2, 0, 1))

    def test_insufficient_templates(self):
        peaks = np.r_[0, np.cumsum([100, 90, 20] * 16)]
        self.assertEqual(classify_peaks(peaks, 100)["entropy_state"],
                         "insufficient_templates")

    def test_short_match_support_precedes_infinity(self):
        peaks = np.cumsum(np.random.default_rng(11).integers(45, 205, 65))
        r = classify_peaks(peaks[peaks < 6000], 100)
        self.assertEqual((r["rhythm"], r["unresolved_reason"]),
                         ("U", "insufficient_short_matches"))

    def test_infinite_entropy_is_valid_af(self):
        peaks = np.cumsum(np.random.default_rng(2).integers(45, 150, 90))
        r = classify_peaks(peaks[peaks < 6000], 100)
        self.assertEqual((r["rhythm"], r["entropy_state"]), ("AF", "zero_long_matches"))
        self.assertIsNone(r["entropy"])
        json.dumps(r, allow_nan=False)

    def test_threshold_equality(self):
        self.assertEqual(_label(K0_THRESHOLD, K0_THRESHOLD), "AF")
        self.assertEqual(_label(math.nextafter(K0_THRESHOLD, -math.inf), K0_THRESHOLD), "SR")

    def test_batch_alignment_and_empty_minute(self):
        rows = list(classify_peak_train([0, 5999, 6000, 18001], 100, n_samples=18100))
        self.assertEqual([r["peak_count"] for r in rows], [2, 1, 0])
        self.assertEqual(rows[1]["head_gap_s"], 0.0)
        self.assertEqual(rows[2]["stop_sample"], 18000)

    def test_invalid_inputs_raise(self):
        for peaks in ([0, 0], [2, 1], [-1], [6000], [1.5], [True]):
            with self.assertRaises(ValueError):
                classify_peaks(peaks, 100)
        for fs in (0, -1, True, 100.0):
            with self.assertRaises(ValueError):
                classify_peaks([], fs)
        for ecg in (np.zeros(5999), np.zeros((6000, 1)), np.full(6000, np.inf)):
            with self.assertRaises(ValueError):
                classify_ecg(ecg, 100)
