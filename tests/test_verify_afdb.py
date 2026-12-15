import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from study.verify_afdb import check, main, outside_reason


class AfdbVerificationTests(unittest.TestCase):
    def test_exclusion_boundaries(self):
        times, tokens = [5, 20, 30, 40], ["(AFL", "(J", "(N", None]
        self.assertEqual(outside_reason(times, tokens, 0, 10), "missing_at_start")
        self.assertEqual(outside_reason(times, tokens, 5, 20), "AFL")
        self.assertEqual(outside_reason(times, tokens, 5, 21), "mixed")
        self.assertEqual(outside_reason(times, tokens, 20, 30), "J")
        self.assertEqual(outside_reason(times, tokens, 30, 41), "conflicting_annotations")

    def test_incomplete_data(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaisesRegex(ValueError, "23 AFDB"):
                check(root)
            for i in range(23):
                (root / f"{i}.dat").touch()
            with self.assertRaisesRegex(ValueError, "matching"):
                check(root)

    def test_reference_exclusion_is_separate_from_abstention(self):
        # Two independent distinctions: N can receive U, and an excluded
        # reference can receive a definite label. Wrong totals must fail.
        def synthetic_record(record, source):
            for i in range(120):
                yield i * 15000, "N" if i else "unknown", {"rhythm": "U" if i else "SR"}

        with TemporaryDirectory() as folder:
            for i in range(23):
                for extension in ("dat", "hea", "atr"):
                    (Path(folder) / f"{i}.{extension}").touch()
            with (patch("study.verify_afdb.rhythm_changes", return_value=([0], ["(AFL"])),
                  patch("study.verify_afdb.replay_record", synthetic_record),
                  patch("sys.argv", ["verify_afdb", folder]),
                  patch("sys.stdout", new_callable=io.StringIO) as capture,
                  self.assertRaises(SystemExit) as raised):
                main()
            self.assertEqual(raised.exception.code, 1)
            result = json.loads(capture.getvalue())
            self.assertFalse(result["matches_published_counts"])
            self.assertEqual(result["outside_reference_counts"], {"AFL": 23})
            self.assertEqual(result["reference_by_output"]["N"]["U"], 23 * 119)
            self.assertEqual(result["reference_by_output"]["outside_comparison"]["SR"], 23)
