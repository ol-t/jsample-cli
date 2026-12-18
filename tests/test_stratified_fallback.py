import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from jsample import label_balance, sample_records


class StratifiedFallbackTest(unittest.TestCase):
    def test_short_group_is_filled_from_other_labels(self):
        records = [{"id": 1, "label": "rare"}]
        records.extend({"id": index, "label": "common"} for index in range(2, 12))
        sample = sample_records(records, 4, 11, "label", True)
        counts = label_balance(sample, "label")
        self.assertEqual(counts["rare"]["count"], 1)
        self.assertEqual(counts["common"]["count"], 3)
        self.assertEqual(len(sample), 4)


if __name__ == "__main__":
    unittest.main()
