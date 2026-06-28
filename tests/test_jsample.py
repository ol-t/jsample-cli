import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jsample import label_balance, main, read_jsonl, sample_records, split_records


class JsonlTest(unittest.TestCase):
    def test_reads_objects_and_skips_blanks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data.jsonl"
            path.write_text('{"label":"a"}\n\n{"label":"b"}\n', encoding="utf-8")
            records = read_jsonl(path)
            self.assertEqual([record["label"] for record in records], ["a", "b"])

    def test_reports_bad_json_with_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.jsonl"
            path.write_text('{"label":"a"}\nnot-json\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "bad.jsonl:2"):
                read_jsonl(path)


class SampleTest(unittest.TestCase):
    def records(self):
        return [{"id": index, "label": "a" if index % 2 else "b"} for index in range(10)]

    def test_same_seed_same_rows(self):
        first = sample_records(self.records(), 4, 99, "label", False)
        second = sample_records(self.records(), 4, 99, "label", False)
        self.assertEqual(first, second)

    def test_stratified_sample_balances_labels(self):
        sample = sample_records(self.records(), 4, 5, "label", True)
        self.assertEqual(label_balance(sample, "label")["a"]["count"], 2)
        self.assertEqual(label_balance(sample, "label")["b"]["count"], 2)

    def test_negative_size_is_rejected(self):
        with self.assertRaises(ValueError):
            sample_records(self.records(), -1, 1, "label", False)


class SplitTest(unittest.TestCase):
    def test_split_sizes_and_seed(self):
        records = [{"id": index} for index in range(20)]
        first = split_records(records, 3)
        second = split_records(records, 3)
        self.assertEqual(first, second)
        self.assertEqual(len(first["train"]), 16)
        self.assertEqual(len(first["validation"]), 2)
        self.assertEqual(len(first["test"]), 2)


class CliTest(unittest.TestCase):
    def test_main_writes_sample_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data.jsonl"
            data.write_text('{"label":"a"}\n{"label":"b"}\n{"label":"a"}\n', encoding="utf-8")
            report = root / "report.json"
            code = main([str(data), "--n", "2", "--seed", "4", "--out-dir", str(root / "out"), "--report", str(report)])
            self.assertEqual(code, 0)
            sample_lines = (root / "out" / "sample.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(sample_lines), 2)
            self.assertTrue(report.exists())

    def test_sqlite_report_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data.jsonl"
            data.write_text('{"label":"a"}\n{"label":"b"}\n', encoding="utf-8")
            database = root / "labels.sqlite"
            code = main([str(data), "--n", "2", "--sqlite", str(database)])
            self.assertEqual(code, 0)
            with sqlite3.connect(database) as connection:
                rows = connection.execute("SELECT label, count FROM labels ORDER BY label").fetchall()
            self.assertEqual(rows, [("a", 1), ("b", 1)])


if __name__ == "__main__":
    unittest.main()
