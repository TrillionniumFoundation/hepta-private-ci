"""Local synthetic admission cases, terminal transport failures, and frozen aggregate checks."""
import json
from hashlib import sha256
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from ..hidden_durable import durable as d
from ..hidden_hot import wire
from ..hidden_snapshot import publisher, reader
from . import bounded, guard, load, scenarios, study


class Partial:
    def __init__(self):
        self.calls = []

    def sendall(self, frame):
        self.calls.append(frame)
        if len(self.calls) == 1:
            raise socket.timeout


class PressureTest(unittest.TestCase):
    def setUp(self):
        fresh = TemporaryDirectory()
        self.addCleanup(fresh.cleanup)
        self.root = Path(fresh.name)
        self.witness = self.root/"witness"
        self.delivery = self.root/"delivery"
        for folder in (self.witness, self.delivery, self.root/"coordinator"):
            folder.mkdir()
        (self.witness/"writer.lock").touch()
        self.head = np.zeros((3, 10), "<f8")
        self.cache = SimpleNamespace(head=self.head.tobytes(), seal="b"*64, digest="c"*64)
        self.basis = "a"*64
        self.event = dict(operation="read", version=1, basis=self.basis)
        self.ticket = dict(id="testing", ordinal=5, owner=1, task=3, version=1, basis=self.basis, bits=12)
        self.command = dict(operation="submit", actor=1, request=self.ticket)
        with d.connect(self.witness, "gate", True) as db:
            d.setup(db)
            db.execute("CREATE TABLE receipt(event TEXT PRIMARY KEY,digest TEXT,version INTEGER)")
        self.publish(1)

    def publish(self, v):
        state = dict(version=v, basis=self.basis, bits=12, pending=None, digests=dict(model="b"*64))
        data = publisher.image(self.cache, state)
        state["delivery"] = dict(version=v, hash=sha256(data).hexdigest())
        publisher.write_file(self.delivery, data, 0)
        with d.connect(self.witness, "gate") as db:
            d.put(db, state)

    def test_remember_unfinished_intent(self):
        with load.client(self.root, True) as peer:
            self.assertEqual(peer.request(self.event)[0]["status"], "ready")
            with guard.queued(self.witness, self.command):
                self.assertEqual(peer.request(self.event)[0]["status"], "blocked")
                with self.assertRaises(PermissionError):
                    guard.finish(self.root, self.command)
        self.assertEqual((self.witness/guard.NAME).stat().st_size, 32)
        with self.assertRaises(PermissionError), guard.queued(self.witness, self.command):
            self.fail("second ingress")
        bad = dict(self.command, request=dict(self.ticket, id="changed"))
        with self.assertRaises(PermissionError), guard.queued(self.witness, bad, resume=True):
            self.fail("different withdrawal")
        self.publish(2)
        with guard.queued(self.witness, self.command, resume=True):
            with self.assertRaises(PermissionError):
                guard.finish(self.root, self.command)
            with d.connect(self.witness, "gate") as db:
                db.execute("INSERT INTO receipt VALUES(?,?,?)", ("testing", d.key(self.ticket), 2))
            with self.assertRaises(PermissionError):
                guard.finish(self.root, bad)
            guard.finish(self.root, self.command)
        with load.client(self.root, True) as fresh:
            self.assertEqual(fresh.request(self.event)[0]["status"], "blocked")
            self.assertEqual(fresh.request(dict(self.event, version=2))[0]["status"], "ready")
        self.assertTrue(guard.idle(self.witness))
        with self.assertRaises(PermissionError), guard.queued(self.witness, self.command):
            self.fail("stale request")

    def test_partial_send_stops_at_first_error(self):
        sender = Partial()
        self.assertFalse(bounded.answer(sender, self.witness, self.delivery, self.event, b""))
        self.assertEqual(len(sender.calls), 1)
        old = Partial()
        reader.answer(old, self.witness, self.delivery, self.event, b"")
        self.assertEqual(len(old.calls), 2)
        ref = self.head, bytes.fromhex(self.cache.digest)
        record = scenarios.parse_partial(old.calls[0][:-120]+old.calls[1], self.event, ref)
        self.assertEqual(record["missing_model_bytes"], 120)
        self.assertEqual(record["trailing_control_bytes"], len(old.calls[1]))
        with self.assertRaises(RuntimeError):
            scenarios.parse_partial(old.calls[0], self.event, ref)

    def test_admission_race(self):
        first, second = socket.socketpair()
        with first, second, patch.object(guard, "idle", side_effect=[True, False]) as check:
            self.assertTrue(bounded.answer(first, self.witness, self.delivery, self.event, b""))
            self.assertEqual(check.call_count, 2)
            self.assertEqual(wire.receive(second)[:2], (dict(status="blocked"), b""))

    def test_strict_terminal_checks(self):
        target = self.head, bytes.fromhex(self.cache.digest)
        good = dict(status="ready", version=1, digest=self.cache.digest)
        self.assertTrue(load.checked(good, self.cache.head, self.event, target))
        with self.assertRaises(ArithmeticError):
            load.checked(dict(good, version=2), self.cache.head, self.event, target)
        with self.assertRaises(ArithmeticError):
            load.checked(dict(status="blocked"), b"leak", self.event, target)
        with self.assertRaises(ArithmeticError):
            load.checked(good, self.cache.head[:-1], self.event, target)
        with self.assertRaises(ArithmeticError):
            load.checked(good, self.cache.head, self.event, target, "blocked")

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("full pressure recording required")
        result = json.loads(path.read_bytes())
        for name, digest in result["sources"].items():
            self.assertEqual(digest, study.c.digest((study.HERE/name).read_bytes()))
        for tag in ("original", "fenced"):
            data = result[tag]
            mixed = data["mixed"]
            self.assertEqual(len(mixed["records"]), 8)
            self.assertEqual(mixed["stable"]["complete"], 512)
            self.assertEqual(mixed["concurrent"]["n"], 2048)
            self.assertEqual(mixed["probes"]["complete"], 32)
            self.assertEqual(mixed["probes"]["refused"], 96)
            self.assertFalse(any(item["stale_starts"] for item in mixed["records"]))
            self.assertEqual(data["barge"]["attempted"], 24)
            self.assertTrue(data["queue"]["received_after_publication"])
            self.assertEqual(data["stall"]["complete_frames"], 0)
            self.assertGreater(data["stall"]["received_model_bytes"], 0)
            self.assertTrue(data["stall"]["reconnected"])
        self.assertEqual(result["fenced"]["barge"]["granted_total"], 0)
        self.assertEqual(result["fenced"]["stall"]["trailing_control_bytes"], 0)
        self.assertEqual([item["point"] for item in result["interruptions"]], [0, 2, 12])
        self.assertEqual([item["bypass_versions"] for item in result["interruptions"]], [[1], [], [2]])
        self.assertTrue(all(item["wrong_retry_rejected"] and item["receipts"] == 1
                            for item in result["interruptions"]))
