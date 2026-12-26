from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from . import codec, ledger, study, support


def example(folder, mode):
    x = np.array([[1, 1, 1], [0, 0, 1], [1, 0, 1], [0, 1, 1]], dtype=np.int32)
    labels = np.array([0, 1, 1, 0], dtype=int)
    context = codec.Context(bytes(32), mode, 3, 2, 4)
    anchor = codec.Counts.build(x, labels, 2)
    path = Path(folder)/(mode.decode()+".db")
    ticket = ledger.create(path, context, anchor)
    return path, context, anchor, ticket, np.tile(x, (8, 1)), np.tile(labels, 8)


class SourceRestart(unittest.TestCase):
    def test_join_drop_and_replay_and_stale_handle(self):
        with TemporaryDirectory() as tmp:
            for mode in (codec.ROW, codec.MOMENT):
                path, ctx, anchor, initial, x, labels = example(tmp, mode)
                join = ctx.submit(1, 0, x, labels)
                with ledger.Ledger(path, initial) as server, ledger.Ledger(path) as stale:
                    ticket = server.apply(join)
                    with self.assertRaises(ValueError):
                        server.apply(join)
                    with self.assertRaises(ValueError):
                        stale.apply(join)
                    with self.assertRaises(ValueError):
                        stale.check(initial)
                    with self.assertRaises(ValueError):
                        server.apply(ctx.submit(1, 1, x, labels))
                    self.assertEqual(server.receipt, ticket)
                with self.assertRaises(ValueError):
                    ledger.Ledger(path, initial)
                drop = ctx.revoke(1, 1)
                with ledger.Ledger(path, ticket) as server:
                    final = server.apply(drop)
                self.assertNotEqual(initial, final)
                with ledger.Ledger(path, final) as server:
                    self.assertTrue(server.total.equal(anchor))
                    self.assertEqual(server.apply(drop), final)
                    self.assertEqual(server.records, {1: (2, None)})
                    with self.assertRaises(ValueError):
                        server.apply(ctx.submit(1, 2, x, labels))
                    with self.assertRaises(ValueError):
                        server.apply(ctx.revoke(1, 2))

    def test_child_exit_both_sides_of_commit(self):
        with TemporaryDirectory() as tmp:
            path, ctx, anchor, _, x, y = example(tmp, codec.MOMENT)
            with ledger.Ledger(path) as server:
                saved = server.apply(ctx.submit(3, 0, x, y))
            request = ctx.revoke(3, 1)
            study.execute_then_exit(path, "before", request)
            with ledger.Ledger(path, expected=saved) as recovery:
                self.assertEqual(recovery.revision, 1)
            study.execute_then_exit(path, "after", request)
            with ledger.Ledger(path) as restored:
                self.assertEqual(restored.revision, 2)
                self.assertEqual(restored.receipt, restored.apply(request))
                self.assertTrue(restored.total.equal(anchor))

    def test_corrupt_active_packet_missing_slot_or_state(self):
        for instruction in ("UPDATE state SET total=zeroblob(64)",
                            "UPDATE context SET base=zeroblob(64)",
                            "DELETE FROM active", "UPDATE active SET body=zeroblob(64)",
                            "UPDATE slots SET tag=NULL", "UPDATE state SET revision=2"):
            with self.subTest(sql=instruction), TemporaryDirectory() as tmp:
                path, ctx, _, _, x, y = example(tmp, codec.MOMENT)
                with ledger.Ledger(path) as server:
                    server.apply(ctx.submit(0, 0, x, y))
                with sqlite3.connect(path) as db:
                    db.execute(instruction)
                db.close()
                with self.assertRaises(ValueError):
                    ledger.Ledger(path)

    def test_recompute_even_if_total_and_root_agree(self):
        with TemporaryDirectory() as tmp:
            path, ctx, anchor, _, x, y = example(tmp, codec.ROW)
            with ledger.Ledger(path) as server:
                server.apply(ctx.submit(0, 0, x, y))
                wrong = anchor.combine(codec.Counts.build(x, 1-y, 2), 1).encode()
                stamp = ledger.root(ctx, 1, server.base_digest, wrong, server.records)
                server.db.execute("UPDATE state SET total=?, root=?", (wrong, stamp))
            with self.assertRaises(ValueError):
                ledger.Ledger(path)

    def test_residual_digest_rejected(self):
        with TemporaryDirectory() as tmp:
            path, ctx, _, _, x, labels = example(tmp, codec.ROW)
            upload = ctx.submit(4, 0, x, labels)
            with ledger.Ledger(path) as server:
                server.apply(upload)
                server.apply(ctx.revoke(4, 1))
                server.db.execute("UPDATE slots SET tag=?", (upload[-32:],))
            with self.assertRaises(ValueError):
                ledger.Ledger(path)

    def test_reject_damaged_messages_and_incompatible_versions(self):
        with TemporaryDirectory() as tmp:
            path, ctx, _, receipt, x, labels = example(tmp, codec.MOMENT)
            old = codec.Context(bytes([1])*32, ctx.mode, ctx.d, ctx.k, ctx.base)
            packet = ctx.submit(1, 0, x, labels)
            extra = packet[:-32]+b"X"
            with ledger.Ledger(path) as service:
                for frame in (packet[:-5], old.submit(1, 0, x, labels), ctx.revoke(2, 0),
                              extra+codec.digest(extra), ctx.submit(0, 1, x, labels)):
                    with self.assertRaises(ValueError):
                        service.apply(frame)
                    service.check(receipt)
            with self.assertRaises(ValueError):
                codec.unzip(codec.zlib.compress(bytes(1024)), 100)

    def test_rollback_pin_is_external(self):
        with TemporaryDirectory() as tmp:
            path, ctx, _, first, x, labels = example(tmp, codec.MOMENT)
            old = path.read_bytes()
            with ledger.Ledger(path) as service:
                latest = service.apply(ctx.submit(0, 0, x, labels))
            path.write_bytes(old)
            with ledger.Ledger(path) as unpinned:
                self.assertEqual(unpinned.receipt, first)
            with self.assertRaises(ValueError):
                ledger.Ledger(path, latest)


class StructuralLeakage(unittest.TestCase):
    def test_witness_and_assignment_are_distinct(self):
        rows = np.array([[1, 0, 1], [0, 1, 1]], dtype=np.int32)
        risk = support.profile(rows, np.array([0, 0]), 2)
        self.assertEqual(risk["class_witness"], 0)
        self.assertEqual(risk["coordinate_witness"], 2)
        self.assertEqual(risk["union_witness"], 2)
        self.assertEqual(risk["oracle_bound"], .5)

    def test_equal_support_can_be_guessed_for_every_position(self):
        rows = np.ones((3, 3), dtype=np.int32)
        risk = support.profile(rows, np.array([1, 1, 1]), 3)
        self.assertEqual(risk["union_witness"], 0)
        self.assertEqual(risk["oracle_bound"], 1.)
        self.assertEqual(risk["constant_slot"], 3)
