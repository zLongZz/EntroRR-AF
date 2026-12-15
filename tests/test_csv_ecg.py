from contextlib import redirect_stderr
import io
import unittest

from examples.csv_ecg import minutes
from entrorr_af import classify_ecg


class CsvExampleTests(unittest.TestCase):
    def test_units_timing_missing_sample_and_tail(self):
        fs = 100
        width = 60 * fs
        series = [1000 if i % fs == (i // fs) % 4 else 0 for i in range(width)]
        stream = io.StringIO("sample,I,II\n" + "".join(
            f"{i},0,{v}\n" for i, v in enumerate(series + [""] + series)))
        message = io.StringIO()
        with redirect_stderr(message):
            a, b = minutes(stream, fs, "II", "uV")
        expected = classify_ecg([x / 1000 for x in series], fs)
        self.assertGreater(expected["peak_count"], 30)
        self.assertEqual({k: a[k] for k in expected}, expected)
        self.assertEqual((a["start_sample"], b["start_sample"], b["stop_sample"]),
                         (0, width, width * 2))
        self.assertEqual((b["rhythm"], b["unresolved_reason"]), ("U", "source_missing"))
        self.assertIn("Omitted 1 trailing", message.getvalue())

    def test_short_gapped_and_ambiguous_inputs(self):
        for csv, reason in [
            ("sample,II\n0,1\n", "60 seconds"),
            ("sample,II\n0,1\n2,2\n", "Expected sample 1"),
            ("sample,II\n0,1\n0,1\n", "Expected sample 1"),
            ("sample,II,II\n0,1,2\n", "unique ECG"),
        ]:
            with self.subTest(csv=csv), self.assertRaisesRegex(ValueError, reason):
                list(minutes(io.StringIO(csv), 100, "II", "mV"))
