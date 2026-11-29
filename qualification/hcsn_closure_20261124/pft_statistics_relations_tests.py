"""Check stored batch/sample relationships on isolated SQLite and TCP peers."""

import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from . import pft_statistics as statistics
from .pft_online_peer import PeerService, rpc
from .pft_statistics_tests import fixture


class RelationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.contract, self.packets, _, _ = fixture()

    def populated(self, name, indices=(0, 1, 2)):
        ledger = statistics.StatisticsLedger(self.root / (name + ".db"), self.contract)
        for index in indices:
            ledger.append(self.packets[index], ledger.state()["head"])
        return ledger

    def alias_first_batch(self, ledger):
        with ledger.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("PRAGMA defer_foreign_keys=ON")
            db.execute("UPDATE batches SET id=? WHERE id=?", ("alias-0", "batch-0"))
            db.execute(
                "UPDATE samples SET batch=? WHERE batch=?", ("alias-0", "batch-0")
            )
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def assert_snapshot_equal(self, left, right):
        self.assertEqual(left["candidate"], right["candidate"])
        for name in ("gram", "rhs", "yty"):
            np.testing.assert_array_equal(left[name], right[name])
            self.assertEqual(left[name].tobytes(), right[name].tobytes())

    def assert_warm_and_cold_refuse(self, ledger, message):
        before = ledger.state()
        with self.assertRaisesRegex(ValueError, message):
            ledger.snapshot()
        self.assertIsNone(ledger._snapshot_cache)
        cold = statistics.StatisticsLedger(ledger.path, self.contract)
        with self.assertRaisesRegex(ValueError, message):
            cold.snapshot()
        self.assertEqual(ledger.state(), before)

    def test_sql_batch_alias_is_rejected_even_with_valid_foreign_keys(self):
        ledger = self.populated("alias")
        expected = ledger.snapshot()
        self.alias_first_batch(ledger)
        self.assert_warm_and_cold_refuse(ledger, "stored batch identity")
        with ledger.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("PRAGMA defer_foreign_keys=ON")
            db.execute("UPDATE batches SET id=? WHERE id=?", ("batch-0", "alias-0"))
            db.execute(
                "UPDATE samples SET batch=? WHERE batch=?", ("batch-0", "alias-0")
            )
        self.assert_snapshot_equal(ledger.snapshot(), expected)

    def test_sample_directory_changes_cannot_hide_behind_an_unchanged_head(self):
        sample_id = self.packets[0]["body"]["sample_ids"][0]
        for mutation in ("missing", "replaced", "extra", "moved", "orphan", "invalid"):
            with self.subTest(mutation=mutation):
                ledger = self.populated(mutation)
                ledger.snapshot()
                state = ledger.state()
                replacement = statistics.digest(["directory-control", mutation])
                with ledger.connect() as db:
                    if mutation == "missing":
                        db.execute("DELETE FROM samples WHERE id=?", (sample_id,))
                    elif mutation == "replaced":
                        db.execute(
                            "UPDATE samples SET id=? WHERE id=?",
                            (replacement, sample_id),
                        )
                    elif mutation == "extra":
                        db.execute(
                            "INSERT INTO samples VALUES (?,?)",
                            (replacement, "batch-0"),
                        )
                    elif mutation == "moved":
                        db.execute(
                            "UPDATE samples SET batch=? WHERE id=?",
                            ("batch-1", sample_id),
                        )
                    elif mutation == "orphan":
                        # Only a local writer bypassing SQLite's FK check can do this.
                        db.execute("PRAGMA foreign_keys=OFF")
                        db.execute(
                            "INSERT INTO samples VALUES (?,?)",
                            (replacement, "absent-batch"),
                        )
                    else:
                        db.execute(
                            "UPDATE samples SET id=? WHERE id=?",
                            ("0" * 64, sample_id),
                        )
                self.assertEqual(ledger.state(), state)
                self.assert_warm_and_cold_refuse(ledger, "sample directory")
        # A lost local directory can allow append's existing PK check to miss
        # an old declaration. The read boundary must still refuse double counting.
        ledger = self.populated("duplicate-after-local-damage", (0,))
        ledger.snapshot()
        with ledger.connect() as db:
            db.execute("DELETE FROM samples")
        duplicate = copy.deepcopy(self.packets[0])
        duplicate["body"]["batch_id"] = "new-claim"
        duplicate["payload_sha256"] = statistics.digest(duplicate["body"])
        ledger.append(duplicate, ledger.state()["head"])
        self.assert_warm_and_cold_refuse(ledger, "sample directory")

    def test_valid_directory_reordering_and_prefix_append_preserve_cache_reuse(self):
        ledger = self.populated("valid", (0, 1))
        expected = ledger.snapshot()
        with ledger.connect() as db:
            rows = db.execute("SELECT id,batch FROM samples ORDER BY id").fetchall()
            db.execute("DELETE FROM samples")
            db.executemany("INSERT INTO samples VALUES (?,?)", reversed(rows))
        with (
            patch.object(statistics, "validate_packet", side_effect=AssertionError),
            patch.object(statistics, "solve_normal", side_effect=AssertionError),
        ):
            self.assert_snapshot_equal(ledger.snapshot(), expected)
        ledger.append(self.packets[2], ledger.state()["head"])
        with patch.object(
            statistics, "validate_packet", wraps=statistics.validate_packet
        ) as checked:
            actual = ledger.snapshot()
        self.assertEqual(checked.call_count, 1)
        cold = statistics.StatisticsLedger(ledger.path, self.contract)
        self.assert_snapshot_equal(actual, cold.snapshot())

    def test_corrupt_source_alias_is_stopped_before_tcp_receiver_admission(self):
        source = PeerService(self.root / "source.db", self.contract)
        self.addCleanup(source.close)
        source.start()
        target = PeerService(self.root / "target.db", self.contract)
        self.addCleanup(target.close)
        address = target.start()
        source.ledger.append(self.packets[0], source.ledger.state()["head"])
        self.alias_first_batch(source.ledger)
        before = target.ledger.state()
        with self.assertRaisesRegex(ValueError, "stored batch identity"):
            source.sync(address)
        self.assertEqual(target.ledger.state(), before)
        observed = rpc(address, target.ledger.contract_hash, "inventory", {})
        self.assertEqual(statistics.canonical(observed), statistics.canonical(before))


if __name__ == "__main__":
    unittest.main()
