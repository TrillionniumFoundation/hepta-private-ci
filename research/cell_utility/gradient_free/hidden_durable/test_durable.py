"""Small duplicate, stale and interruption controls. Independent child exits are in study.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import numpy as np

import hybrid as h
from ..hidden_packed import codec as q

from . import durable as d, fixture, study


def miniature(root):
    rng = np.random.default_rng(42)
    cfg = q.Config(96, 12, 2., .1)
    geo = SimpleNamespace(identity="test", ridge=10.,
                          mapping=q.Map.restore(cfg, q.center_packet(np.eye(96))))
    data = SimpleNamespace(domains={t: t % 10 for t in range(27)})
    projected = {t: h.augment(rng.normal(size=(100 if t < 10 else 40, 96))) for t in range(27)}
    sizes = {t: len(x) for t, x in projected.items()}
    _, references, commands = fixture.bootstrap(root, geo, projected, data, sizes, 11, 12)
    return geo, references, commands


class DurableTest(unittest.TestCase):
    def test_rollback_of_uncommitted_metadata(self):
        with TemporaryDirectory() as tmp, d.connect(Path(tmp), "gate", True) as gate:
            d.setup(gate)
            d.put(gate, dict(version=1, pending=None))
            with self.assertRaises(ValueError):
                with d.transaction(gate):
                    d.put(gate, dict(version=2, pending=True))
                    raise ValueError("interrupted")
            self.assertEqual(d.admin(gate), dict(version=1, pending=None))

    def test_missing_gate_fails_closed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"writer.lock").touch()
            with self.assertRaises(d.sqlite3.OperationalError):
                d.session(root, {"operation": "recover"})
            self.assertFalse((root/"gate.db").exists())

    def test_retries_and_partial_exit(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"branch"
            geo, refs, calls = miniature(root)
            with self.assertRaises(PermissionError):
                d.session(root, dict(calls[0], actor=2))
            first = d.session(root, calls[0])
            self.assertEqual(first["version"], 2)
            self.assertEqual(first["decoded"], 12)
            self.assertEqual(d.session(root, calls[0])["status"], "duplicate")
            conflicting = dict(calls[0], request=dict(calls[0]["request"], ordinal=9999))
            with self.assertRaises(PermissionError):
                d.session(root, conflicting)
            with self.assertRaises(PermissionError):
                d.session(root, study.read(geo, 1))
            self.assertEqual(d.session(root, study.read(geo, 2))["digest"], refs[1][1].hex())
            # A real child stops after owner commit. Parent has no active handles to its databases.
            fixture.call(root, dict(calls[1], fault=4), None, crash=True)
            for version in (2, 3):
                with self.assertRaises(PermissionError):
                    d.session(root, study.read(geo, version))
            self.assertEqual(d.session(root, {"operation": "recover"})["version"], 3)
            self.assertEqual(d.session(root, calls[1])["status"], "duplicate")
            self.assertEqual(d.session(root, study.read(geo, 3))["digest"], refs[2][1].hex())
            with d.connect(root, "local1") as local:
                local.execute("DELETE FROM projection WHERE task=0")
            with self.assertRaises(PermissionError):
                d.session(root, study.read(geo, 3))

    def test_evidence(self):
        root = study.HERE
        if not (root/"results.json").exists():
            self.skipTest("requires recorded restart runs")
        result = json.loads((root/"results.json").read_bytes())
        for f, digest in result["sources"].items():
            self.assertEqual(study.c.digest((root/f).read_bytes()), digest)
        for record in result["records"].values():
            self.assertEqual(record["checks"]["concurrent"], ["blocked", "published"])
            self.assertEqual(record["checks"]["single_node_rollback_denied"], 3)
            self.assertEqual(record["checks"]["missing_denied"], 3)
            for mode in ("normal", "interrupted"):
                rows = record[mode]
                self.assertEqual(len(rows), 8)
                for i, r in enumerate(rows):
                    self.assertEqual(r["read"]["version"], i+2)
                    self.assertTrue(r["read"]["same"])
                    self.assertLess(r["read"]["difference"], 1e-7)
                    self.assertEqual(r["read"]["scanned"], 4392-i)
                    self.assertFalse(any(r["changes"].values()))
                    if mode == "interrupted":
                        self.assertEqual(r["failure"]["exit"], 73)
                        self.assertEqual(r["recovery"]["status"], "idle" if i in (0, 7) else "published")
