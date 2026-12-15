import math
import unittest

import numpy as np

from entrorr_af import classify_peaks
from study.comparators import block_cosen, compare_peaks


class ComparatorTests(unittest.TestCase):
    def test_missing_and_constant_intervals(self):
        for peaks in (None, [], [0, 100]):
            self.assertEqual(set(compare_peaks(peaks, 100).values()), {"U"})
        labels = compare_peaks(range(0, 6000, 100), 100)
        for method in ("R1", "S", "LR", "B1", "B10", "zero_to_U"):
            self.assertEqual(labels[method], "U")
        for method in ("CV", "P", "COSEn"):
            self.assertEqual(labels[method], "SR")

    def test_block_support_and_breaks(self):
        valid = np.ones(11, dtype=bool)
        self.assertAlmostEqual(block_cosen(np.ones(12), valid), math.log(0.06))
        valid[5] = False
        self.assertIsNone(block_cosen(np.ones(12), valid))
        self.assertIsNone(block_cosen(np.ones(11), valid[:10]))

    def test_sensitivity_does_not_change_r1(self):
        peaks = np.cumsum(np.random.default_rng(2).integers(45, 150, 90))
        peaks = peaks[peaks < 6000]
        result = compare_peaks(iter(peaks), 100)
        self.assertEqual(result["R1"], classify_peaks(peaks, 100)["rhythm"])
        self.assertEqual(result["S"], "AF")
        self.assertEqual(result["zero_to_U"], "U")

    def test_gap_does_not_create_an_adjacent_pair(self):
        peaks = np.r_[0, np.cumsum([100, 90, 20] * 16)]
        labels = compare_peaks(peaks, 100)
        self.assertEqual(labels["CV"], "SR")
        self.assertEqual(labels["P"], "U")
        self.assertEqual(labels["COSEn"], "U")
