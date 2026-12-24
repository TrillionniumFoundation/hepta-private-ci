"""Small local tests. The larger experiment exercises real coordinator and owner processes."""
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from ..hidden_durable import fixture, durable
from ..hidden_packed import codec as q
from . import participant, service, study, wire


class Loopback:
    def __init__(self, role, path, actor):
        if role != "participant":
            raise ValueError("unexpected route")
        self.owner = participant.Participant(path, actor)

    def request(self, doc, body=b""):
        reply, payload = self.owner.answer(doc, body)
        return reply, payload, len(body)+len(payload)

    def close(self):
        return 0


def initialize(root):
    rng = np.random.default_rng(73)
    cfg = q.Config(96, 12, 2., .1)
    geo = SimpleNamespace(identity="projection-set", ridge=10.,
                          mapping=q.Map.restore(cfg, q.center_packet(np.eye(96))))
    data = SimpleNamespace(domains={t: t % 10 for t in range(27)})
    x = {t: h.augment(rng.normal(size=(120 if t < 10 else 48, 96))) for t in range(27)}
    sizes = {t: len(a) for t, a in x.items()}
    first = root/"base"
    _, refs, events = fixture.bootstrap(first, geo, x, data, sizes, 11, 12)
    folder = root/"partition"
    study.separate(first, folder)
    server = service.Service(folder/"coordinator", folder/"witness", folder/"participants")
    return geo, refs, events, server, folder


def run(server, call):
    server.stats = dict(scanned=0, decoded=0, decoded_packets=0, calls=0, started=0, internal_bytes=0)
    return server.handle(call)


class IsolatedTest(unittest.TestCase):
    @patch.object(wire, "Peer", Loopback)
    def test_hot_and_snapshot_reload(self):
        with TemporaryDirectory() as tmp:
            geo, refs, events, server, folder = initialize(Path(tmp))
            with study.offline(folder, range(4)):
                response, _ = run(server, study.query(geo, 1))
                self.assertEqual(response["status"], "ready")
                self.assertEqual(server.stats["decoded_packets"], 118)
                self.assertEqual(server.stats["calls"], 0)
            with study.offline(folder, (1, 2, 3)):
                run(server, events[0])
                self.assertEqual(server.stats["decoded_packets"], 2)
                self.assertEqual(server.stats["calls"], 2)
            with study.offline(folder, range(4)):
                result, raw = run(server, study.query(geo, 2))
                study.verify(result, raw, refs[1])
                self.assertEqual(server.stats["decoded_packets"], 0)
                self.assertEqual(server.stats["scanned"], 0)
            with self.assertRaises(PermissionError):
                run(server, study.query(geo, 1))
            self.assertEqual(run(server, events[0])[0]["status"], "duplicate")
            server.close()
            fresh = service.Service(server.root, server.witness, server.route)
            ready, head = run(fresh, study.query(geo, 2))
            study.verify(ready, head, refs[1])

    @patch.object(wire, "Peer", Loopback)
    def test_other_writer_is_detected(self):
        with TemporaryDirectory() as tmp:
            geo, refs, events, server, _ = initialize(Path(tmp))
            run(server, study.query(geo, 1))
            with durable.connect(server.root, "model") as db:
                db.execute("UPDATE head SET digest='wrong'")
            with self.assertRaises(PermissionError):
                run(server, study.query(geo, 1))

    @patch.object(wire, "Peer", Loopback)
    def test_rejected_wrong_basis_does_not_contact_worker(self):
        with TemporaryDirectory() as tmp:
            geo, _, events, server, _ = initialize(Path(tmp))
            events[0]["request"]["basis"] = "wrong"
            with self.assertRaises(PermissionError):
                run(server, events[0])
            self.assertFalse(server.peers)
            self.assertEqual(run(server, study.query(geo, 1))[0]["status"], "ready")

    def test_frame(self):
        a, b = socket.socketpair()
        with a, b:
            sent = wire.send(a, {"a": 3}, b"xyz")
            self.assertEqual(wire.receive(b), ({"a": 3}, b"xyz", sent))
            with self.assertRaises(ValueError):
                wire.send(a, {}, bytes(wire.CAP))

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("requires full experiment")
        report = json.loads(path.read_bytes())
        self.assertTrue(all(report["checks"].values()))
        for f, digest in report["sources"].items():
            self.assertEqual(study.c.digest((study.HERE/f).read_bytes()), digest)
        for name, branch in report["sessions"].items():
            self.assertEqual(len(branch["records"]), 8)
            for j, row in enumerate(branch["records"], 1):
                self.assertTrue(row["read"]["same"])
                self.assertLess(row["read"]["gap"], 1e-7)
                self.assertFalse(any(row["changes"].values()))
                if name != "full":
                    self.assertEqual(row["read"]["scanned"], 0)
                    self.assertEqual(row["read"]["calls"], 0)
                if name == "hot":
                    self.assertEqual(row["submit"]["decoded_packets"], 2)
                    self.assertEqual(row["read"]["decoded_packets"], 0)
                if name == "interrupted":
                    self.assertEqual(row["offline"]["status"],
                        "idle" if j in (1, 8) else ("blocked" if j < 6 else "published"))
