"""No training fixture required. Exercise the binary binding and read-only API."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from ..hidden_durable import durable as d
from . import reader, harness, publisher, study


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.gate = self.root/"witness"
        self.folder = self.root/"delivery"
        for path in (self.gate, self.folder, self.root/"coordinator"):
            path.mkdir()
        (self.gate/"writer.lock").touch()
        self.state = dict(version=8, basis="a"*64, digests=dict(model="b"*64), pending=None)
        self.cached = SimpleNamespace(head=bytes(10*8*97), digest="d"*64, seal="b"*64)
        self.payload = publisher.image(self.cached, self.state)
        self.state["delivery"] = dict(version=8, hash=sha256(self.payload).hexdigest())
        self.event = dict(operation="read", version=8, basis="a"*64)
        publisher.write_file(self.folder, self.payload, 0)
        with d.connect(self.gate, "gate", True) as gate:
            d.setup(gate)
            d.put(gate, self.state)

    def test_read(self):
        state = reader.witness(self.gate)
        record, data = reader.inspect(self.folder, state, self.event)
        self.assertEqual(data, self.cached.head)
        self.assertEqual(record["version"], 8)
        self.assertFalse((self.root/"coordinator/staging.tmp").exists())

    def test_deny_even_content_with_prior_permit(self):
        for wrong in (dict(self.state, digests=dict(model="c"*64)),
                      dict(self.state, pending={"id": "pending"}),
                      dict(self.state, delivery=dict(self.state["delivery"], version=9))):
            with self.assertRaises(PermissionError):
                reader.inspect(self.folder, wrong, self.event)
        for bad in (self.payload[:-1], self.payload+b"!", self.payload[:-1]+b"Q"):
            (self.folder/reader.NAME).write_bytes(bad)
            with self.assertRaises(PermissionError):
                reader.inspect(self.folder, self.state, self.event)

    def test_wrong_request(self):
        for query in (dict(self.event, version=True), dict(self.event, operation="materialize"),
                      dict(self.event, basis="b"*64), dict(self.event, version=9), dict(self.event, stale=True)):
            with self.assertRaises(PermissionError):
                reader.inspect(self.folder, self.state, query)

    def test_lightweight_binary_without_trainer(self):
        record, data = harness.cold("reader", self.root, self.event, "ready")
        self.assertEqual(record["digest"], self.cached.digest)
        self.assertEqual(data, self.cached.head)
        (self.gate/"gate.db").unlink()
        harness.cold("reader", self.root, self.event, "blocked")
        self.assertFalse((self.gate/"gate.db").exists())

    def test_evidence(self):
        path = study.HERE/"results.json"
        if not path.exists():
            self.skipTest("requires full study")
        data = json.loads(path.read_bytes())
        for f, value in data["sources"].items():
            self.assertEqual(study.c.digest((study.HERE/f).read_bytes()), value)
        self.assertTrue(data["metrics"]["offline"])
        self.assertTrue(all(data["negative"].values()))
        self.assertEqual(data["checks"]["parallel_authorized"], 2)
        self.assertEqual(len(data["checks"]["cut_ms"]), 4)
        self.assertEqual(data["snapshot_bytes"], reader.HEADER.size+193*10*8)
        for name, changes in data["differences"].items():
            self.assertFalse(any(changes.values()))
            for j, sample in enumerate(data["metrics"]["records"]):
                self.assertTrue(sample[name]["same"])
                self.assertEqual(sample[name]["version"], j+2)
                self.assertEqual(sample[name]["gap"], 0)
        self.assertEqual(data["hot_ok"], data["median_ms"]["light_hot"] <= data["median_ms"]["original_hot"])
        self.assertEqual(data["cold_ok"], data["median_ms"]["light_cold"] < .1*data["median_ms"]["original_cold"])
