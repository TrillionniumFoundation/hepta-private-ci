"""Synthetic tests for local effect authority, crash order, and a checked timing boundary."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from ..hidden_durable import durable as d
from ..hidden_snapshot import publisher
from . import broker, exercise as ex, study


class ActionTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.guard = self.root/"witness"
        self.delivery = self.root/"delivery"
        for path in (self.guard, self.delivery, self.root/"coordinator"):
            path.mkdir()
        vector = np.array([1., -1., .5, 1.], "<f8")
        head = np.zeros((4, 10), "<f8")
        head[2, 6] = 2.
        head[3, 7] = .999
        self.cache = SimpleNamespace(head=head.tobytes(), seal="b"*64, digest="d"*64)
        self.basis = "a"*64
        self.state = dict(version=1, basis=self.basis, bits=12, digests=dict(model="b"*64), pending=None)
        image = publisher.image(self.cache, self.state)
        self.state["delivery"] = dict(version=1, hash=sha256(image).hexdigest())
        publisher.write_file(self.delivery, image, 0)
        with d.connect(self.guard, "gate", True) as db:
            d.setup(db)
            d.put(db, self.state)
            db.execute("CREATE TABLE receipt(event TEXT PRIMARY KEY,digest TEXT,version INTEGER)")
        broker.setup(self.root, self.basis, [vector.tobytes()])
        self.propose = ex.proposal("x")

    def queue(self):
        receipt = broker.handle(self.root, 0, self.propose)
        return dict(operation="perform", ticket=receipt["ticket"], event="x")

    def test_action_only(self):
        with ex.connected(self.root) as peer:
            proposal = ex.prepare(peer, "x")
            self.assertEqual(proposal, ex.prepare(peer, "x"))
            for doc in (dict(self.propose, actor=0), dict(self.propose, ttl_ms=True),
                        dict(self.propose, slot=True), dict(self.propose, slot=1),
                        dict(proposal, operation="read"), dict(proposal, event="wrong")):
                ex.call(peer, doc, "blocked")
            ex.call(peer, proposal, "applied")
            ex.call(peer, proposal, "recorded")
            self.assertEqual(ex.effect(self.root, "x"), (1, 6, 1))
            with ex.connected(self.root, actor=1) as other:
                ex.call(other, proposal, "blocked")
                ex.call(other, self.propose, "blocked")

    def test_sql_deadline_inclusive_deny(self):
        doc = self.queue()
        when = ex.deadline(self.root, "x")
        with patch.object(broker, "monotonic_ns", return_value=when), self.assertRaises(PermissionError):
            broker.handle(self.root, 0, doc)
        self.assertIsNone(ex.effect(self.root, "x"))
        with patch.object(broker, "monotonic_ns", return_value=when-1) as tick:
            self.assertEqual(broker.handle(self.root, 0, doc)["status"], "applied")
            self.assertEqual(tick.call_count, 1)
        with patch.object(broker, "monotonic_ns", return_value=when+1):
            self.assertEqual(broker.handle(self.root, 0, doc)["status"], "recorded")

    def test_pending_or_wrong_authority(self):
        doc = self.queue()
        for state in (dict(self.state, pending=dict(event="other")), dict(self.state, basis="x"),
                      dict(self.state, version=2), dict(self.state, digests=dict(model="other")),
                      dict(self.state, delivery=dict(self.state["delivery"], hash="other")),
                      dict(self.state, delivery=dict(self.state["delivery"], version=2))):
            with d.connect(self.guard, "gate") as db:
                d.put(db, state)
            with self.assertRaises(PermissionError):
                broker.handle(self.root, 0, doc)
            self.assertIsNone(ex.effect(self.root, "x"))

    def test_withdraw_intent_moves_first(self):
        doc = self.queue()
        cmd = dict(operation="submit", actor=0,
                   request=dict(id="row", bits=12, basis=self.basis, version=1, owner=0))
        broker.begin_withdrawal(self.root, cmd)
        with self.assertRaises(PermissionError):
            broker.begin_withdrawal(self.root, cmd)
        with self.assertRaises(PermissionError):
            broker.finish_withdrawal(self.root, cmd)
        with self.assertRaises(PermissionError):
            self.queue()
        with self.assertRaises(PermissionError):
            broker.handle(self.root, 0, doc)
        self.assertIsNone(ex.effect(self.root, "x"))

    def test_process_recover(self):
        ex.interrupt(self.root, "after_stage", self.propose)
        doc = self.queue()
        ex.interrupt(self.root, "before_commit", doc)
        self.assertIsNone(ex.effect(self.root, "x"))
        ex.interrupt(self.root, "after_commit", doc)
        self.assertEqual(ex.effect(self.root, "x"), (1, 6, 1))
        self.assertEqual(broker.handle(self.root, 0, doc)["status"], "recorded")

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("requires SLURP study")
        report = json.loads(path.read_bytes())
        for name, digest in report["sources"].items():
            self.assertEqual(study.c.digest((study.HERE/name).read_bytes()), digest)
        metrics = report["metrics"]
        self.assertEqual(metrics["verified"], 256)
        self.assertEqual(metrics["disagreements"], 0)
        self.assertEqual(metrics["after"]["effects"], metrics["verified"])
        self.assertEqual(metrics["action_binary_bytes"], 0)
        controls = report["controls"]
        self.assertEqual(controls["concurrent"], dict(applied=1, recorded=3))
        self.assertTrue(all(controls["mismatch"].values()))
        self.assertEqual(controls["repair"]["process_exits"], 4)
        self.assertEqual(controls["repair"]["effects"], 2)
        self.assertTrue(controls["inverse"]["checked_before_deadline"])
        self.assertGreater(controls["inverse"]["commit_after_deadline_at_least_ms"], 0.)
        for tag in ("stale", "expiry"):
            self.assertTrue(controls[tag]["legacy_executed"])
            self.assertFalse(controls[tag]["strict_executed"])
