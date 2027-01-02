"""Regression for rejecting malformed fixed-evidence records before persistence."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_local import DECISION, DELIVERY, Importer, inputs, records
from outbox import open_pair, transaction


class ImportInputBoundary(unittest.TestCase):
    def test_rejected_delivery_does_not_poison_recovery(self):
        data = inputs()
        original = next(records(data))
        malformed = (DELIVERY, "0" * 64, copy.deepcopy(original[2]))
        with tempfile.TemporaryDirectory() as directory:
            with open_pair(directory) as client:
                adapter = Importer(client, transaction)
                with self.assertRaises(ValueError):
                    adapter.ingest(malformed)
                self.assertEqual(client.db.execute("SELECT count(*) FROM import_observations").fetchone(), (0,))
                self.assertEqual(client.db.execute("SELECT count(*) FROM facts").fetchone(), (0,))
            with open_pair(directory) as client:
                adapter = Importer(client, transaction)
                self.assertEqual(adapter.resume(), 0)
                self.assertEqual([adapter.ingest(record) for record in records(data)], [1] * 7)
                self.assertEqual(adapter.ingest(original), 0)
                self.assertEqual(client.db.execute("SELECT task,kind FROM facts").fetchall(), [(original[2]["version"]["pin"], "D")])
                self.assertEqual(client.recover(), [])

    def test_changed_decision_cannot_reuse_an_original_source_id(self):
        original = next(record for record in records(inputs()) if record[0] == DECISION)
        changed = copy.deepcopy(original[2])
        changed["positive_on_both"] = True
        with tempfile.TemporaryDirectory() as directory:
            with open_pair(directory) as client:
                adapter = Importer(client, transaction)
                with self.assertRaises(ValueError):
                    adapter.ingest((DECISION, original[1], changed))
                self.assertEqual(client.db.execute("SELECT count(*) FROM import_observations").fetchone(), (0,))
                self.assertEqual(adapter.ingest(original), 1)
                self.assertEqual(adapter.ingest(original), 0)
                self.assertEqual(client.db.execute("SELECT count(*) FROM facts").fetchone(), (0,))
                self.assertEqual(client.recover(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
