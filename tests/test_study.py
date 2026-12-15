import unittest

from entrorr_af import K0_THRESHOLD, classify_peaks
from study.metrics import counts, evaluate, selection
from study.threshold import fit, score


class StudyTests(unittest.TestCase):
    def test_source_and_anchor(self):
        rows = [(str(i), 1, "AF" if i > 1 else "SR",
                 {"entropy_state": "finite", "entropy": float(i)}) for i in range(4)]
        self.assertEqual(fit(rows)["threshold"], 2.0)
        self.assertEqual(fit(rows, anchor=1.9)["origin"], "anchor")
        self.assertEqual(fit(rows[:1], anchor=K0_THRESHOLD)["origin"], "insufficient_support")
        with self.assertRaises(ValueError):
            fit(rows + rows)
        self.assertIsNone(score(classify_peaks(None, 100)))

    def test_subject_weighting_and_coverage(self):
        a = counts(["AF", "SR", None], [["U", "SR", "SR"]])
        b = counts(["AF", "AF"], [["AF", "AF"]])
        c = counts(["SR"], [["SR"]])
        x = [a, b, c]
        d = evaluate(x, repeats=10)
        self.assertEqual(d["Q_AF"][0], 50)
        self.assertEqual(d["Q_bal"][0], 75)
        self.assertAlmostEqual(d["G_all"][0], 100 * (2 / 3 + 2) / 3)
        self.assertEqual(selection(x)["evaluable"], 2)
        self.assertEqual(selection(x)["sr_outputs"], 3)
        self.assertEqual(evaluate(x, x, repeats=10)["Q_bal"], [0, 0, 0])
        with self.assertRaises(ValueError):
            evaluate(x, x[::-1])

    def test_scenario_averaging_and_unknown_reference(self):
        a = counts(["AF", "SR", None], [["SR", "SR", "U"], ["AF", "SR", "AF"]])
        self.assertEqual(evaluate([a], repeats=10)["Q_bal"][0], 75)
        self.assertAlmostEqual(selection([a])["af_percent"], 100 / 3)
        with self.assertRaises(ValueError):
            counts(["AF", "SR"], [["AF"]])
