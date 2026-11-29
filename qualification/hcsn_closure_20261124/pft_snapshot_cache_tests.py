"""Snapshot reuse controls on real SQLite/TCP paths; no training-quality claim."""

from concurrent.futures import ThreadPoolExecutor
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from . import pft_statistics as statistics
from .pft_online_peer import PeerService, rpc
from .pft_statistics_tests import fixture


class SnapshotCacheTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "ledger.db"
        self.contract, self.packets, self.x, self.y = fixture()
        self.ledger = statistics.StatisticsLedger(self.path, self.contract)

    def append(self, *indices):
        for index in indices:
            self.ledger.append(self.packets[index], self.ledger.state()["head"])

    def assert_snapshot_equal(self, left, right):
        self.assertEqual(left["candidate"], right["candidate"])
        for name in ("gram", "rhs", "yty"):
            np.testing.assert_array_equal(left[name], right[name])

    def cold(self):
        return statistics.StatisticsLedger(self.path, self.contract).snapshot()

    def test_repeated_and_appended_snapshots_match_cold_exactly(self):
        for index in range(3):
            self.append(index)
            with patch.object(
                statistics, "validate_packet", wraps=statistics.validate_packet
            ) as checked:
                actual = self.ledger.snapshot()
            self.assertEqual(checked.call_count, 1)
            with patch.object(
                statistics, "validate_packet", wraps=statistics.validate_packet
            ) as checked:
                expected = self.cold()
            self.assertEqual(checked.call_count, index + 1)
            self.assert_snapshot_equal(actual, expected)
        d = self.contract["dimension"]
        reference = np.linalg.lstsq(
            np.vstack((self.x, np.sqrt(self.contract["regularizer"]) * np.eye(d))),
            np.vstack((self.y, np.zeros((d, self.contract["outputs"])))),
            rcond=None,
        )[0]
        np.testing.assert_allclose(
            actual["candidate"]["weight"], reference, rtol=1e-11, atol=1e-11
        )
        with (
            patch.object(statistics, "validate_packet", side_effect=AssertionError),
            patch.object(statistics, "solve_normal", side_effect=AssertionError),
        ):
            self.assert_snapshot_equal(self.ledger.snapshot(), expected)

    def test_earlier_insertion_and_deletion_rebuild_in_canonical_order(self):
        self.append(2)
        self.ledger.snapshot()
        for index, count in ((0, 2), (1, 3)):
            self.append(index)
            with patch.object(
                statistics, "validate_packet", wraps=statistics.validate_packet
            ) as checked:
                actual = self.ledger.snapshot()
            self.assertEqual(checked.call_count, count)
            self.assert_snapshot_equal(actual, self.cold())
        with self.ledger.connect() as db:
            db.execute("DELETE FROM samples WHERE batch=?", ("batch-2",))
            db.execute("DELETE FROM batches WHERE id=?", ("batch-2",))
        with patch.object(
            statistics, "validate_packet", wraps=statistics.validate_packet
        ) as checked:
            actual = self.ledger.snapshot()
        self.assertEqual(checked.call_count, 2)
        self.assert_snapshot_equal(actual, self.cold())

    def test_raw_bytes_are_checked_even_when_recorded_head_is_unchanged(self):
        self.append(0)
        original = self.ledger.snapshot()
        state = self.ledger.state()
        body = copy.deepcopy(self.packets[0]["body"])
        body["gram"][0][0] += 1.0
        with self.ledger.connect() as db:
            db.execute(
                "UPDATE batches SET body=? WHERE id=?",
                (statistics.canonical(body), "batch-0"),
            )
        self.assertEqual(self.ledger.state(), state)
        with self.assertRaisesRegex(ValueError, "changed contribution"):
            self.ledger.snapshot()
        self.assertIsNone(self.ledger._snapshot_cache)
        with self.ledger.connect() as db:
            db.execute(
                "UPDATE batches SET body=? WHERE id=?",
                (statistics.canonical(self.packets[0]["body"]), "batch-0"),
            )
        self.assert_snapshot_equal(self.ledger.snapshot(), original)

    def test_changed_valid_body_and_digest_rebuild_under_same_batch_id(self):
        self.append(0)
        before = self.ledger.snapshot()
        x, y = self.x[:3], self.y[:3] + 1.0
        changed = statistics.make_packet(
            self.contract,
            "batch-0",
            statistics.digest([x.tolist(), y.tolist()]),
            self.packets[0]["body"]["sample_ids"],
            x,
            y,
        )
        with self.ledger.connect() as db:
            db.execute(
                "UPDATE batches SET body=?,digest=? WHERE id=?",
                (
                    statistics.canonical(changed["body"]),
                    changed["payload_sha256"],
                    "batch-0",
                ),
            )
        after = self.ledger.snapshot()
        self.assertNotEqual(before["candidate"], after["candidate"])
        self.assert_snapshot_equal(after, self.cold())

    def test_current_contract_is_checked_before_reusing_a_complete_snapshot(self):
        self.append(0)
        expected = self.ledger.snapshot()
        self.ledger.contract["epoch"] += 1
        with self.assertRaisesRegex(ValueError, "contract changed"):
            self.ledger.snapshot()
        self.ledger.contract = copy.deepcopy(self.contract)
        changed = dict(self.contract, epoch=self.contract["epoch"] + 1)
        with self.ledger.connect() as db:
            db.execute(
                "UPDATE contract SET body=? WHERE singleton=1",
                (statistics.canonical(changed),),
            )
        with self.assertRaisesRegex(ValueError, "contract/epoch"):
            self.ledger.snapshot()
        with self.ledger.connect() as db:
            db.execute(
                "UPDATE contract SET body=? WHERE singleton=1",
                (statistics.canonical(self.contract),),
            )
        self.assert_snapshot_equal(self.ledger.snapshot(), expected)

    def test_returned_values_do_not_alias_cache_or_ledger_contract(self):
        self.append(0, 1)
        first = self.ledger.snapshot()
        expected = copy.deepcopy(first)
        first["candidate"]["contract"]["epoch"] = 99
        first["candidate"]["weight"][0][0] += 10.0
        first["candidate"]["count"] = 999
        for name in ("gram", "rhs", "yty"):
            first[name].fill(99.0)
        second = self.ledger.snapshot()
        self.assert_snapshot_equal(second, expected)
        self.assertEqual(self.ledger.contract, self.contract)
        for name in ("gram", "rhs", "yty"):
            self.assertFalse(np.shares_memory(first[name], second[name]))
            second[name].fill(-99.0)
        self.append(2)
        self.assert_snapshot_equal(self.ledger.snapshot(), self.cold())

    def test_cache_bounds_fall_back_without_changing_the_candidate(self):
        self.append(0, 1)
        expected = self.cold()
        for setting in ("SNAPSHOT_CACHE_MAX_BYTES", "SNAPSHOT_CACHE_MAX_BATCHES"):
            ledger = statistics.StatisticsLedger(self.path, self.contract)
            with self.subTest(setting=setting), patch.object(statistics, setting, 1):
                self.assert_snapshot_equal(ledger.snapshot(), expected)
                self.assertIsNone(ledger._snapshot_cache)
                with patch.object(
                    statistics, "validate_packet", wraps=statistics.validate_packet
                ) as checked:
                    self.assert_snapshot_equal(ledger.snapshot(), expected)
                self.assertEqual(checked.call_count, 2)

    def test_failed_numerical_extension_cannot_publish_partial_cached_sums(self):
        contract = dict(self.contract, dimension=1, outputs=1)
        ledger = statistics.StatisticsLedger(self.path.with_name("large.db"), contract)
        for index in range(2):
            packet = statistics.make_packet(
                contract,
                f"large-{index}",
                statistics.digest(["large-source", index]),
                [statistics.digest(["large-row", index])],
                [[1e154]],
                [[0.0]],
            )
            ledger.append(packet, ledger.state()["head"])
            if index == 0:
                expected = ledger.snapshot()
        state = ledger.state()
        with self.assertRaisesRegex(ValueError, "accumulated statistics"):
            ledger.snapshot()
        self.assertEqual(ledger.state(), state)
        self.assertIsNone(ledger._snapshot_cache)
        with ledger.connect() as db:
            db.execute("DELETE FROM samples WHERE batch=?", ("large-1",))
            db.execute("DELETE FROM batches WHERE id=?", ("large-1",))
        self.assert_snapshot_equal(ledger.snapshot(), expected)
        self.append(0)
        self.ledger.snapshot()
        self.append(1)
        with (
            patch.object(
                statistics,
                "solve_normal",
                side_effect=np.linalg.LinAlgError("singular test injection"),
            ),
            self.assertRaisesRegex(np.linalg.LinAlgError, "singular test injection"),
        ):
            self.ledger.snapshot()
        self.assertIsNone(self.ledger._snapshot_cache)
        self.assert_snapshot_equal(self.ledger.snapshot(), self.cold())

    def test_concurrent_readers_reuse_only_a_complete_successful_snapshot(self):
        self.append(0, 1, 2)
        with (
            patch.object(
                statistics, "validate_packet", wraps=statistics.validate_packet
            ) as checked,
            ThreadPoolExecutor(max_workers=4) as pool,
        ):
            results = list(pool.map(lambda _: self.ledger.snapshot(), range(4)))
        self.assertEqual(checked.call_count, 3)
        expected = self.cold()
        for index, result in enumerate(results):
            self.assert_snapshot_equal(result, expected)
            for other in results[:index]:
                for name in ("gram", "rhs", "yty"):
                    self.assertFalse(np.shares_memory(result[name], other[name]))

    def test_tcp_snapshot_rechecks_cross_connection_append(self):
        self.append(0)
        service = PeerService(self.path, self.contract)
        address = service.start()
        self.addCleanup(service.close)
        contract_hash = self.ledger.contract_hash
        first = rpc(address, contract_hash, "snapshot", {})
        self.assertEqual(first, self.cold()["candidate"])
        with (
            patch.object(
                statistics, "validate_packet", wraps=statistics.validate_packet
            ) as checked,
            patch.object(
                statistics, "solve_normal", wraps=statistics.solve_normal
            ) as solved,
        ):
            self.assertEqual(rpc(address, contract_hash, "snapshot", {}), first)
        self.assertEqual((checked.call_count, solved.call_count), (0, 0))
        self.append(1)
        with patch.object(
            statistics, "validate_packet", wraps=statistics.validate_packet
        ) as checked:
            current = rpc(address, contract_hash, "snapshot", {})
        self.assertEqual(checked.call_count, 1)
        self.assertEqual(current, self.cold()["candidate"])


if __name__ == "__main__":
    unittest.main()
