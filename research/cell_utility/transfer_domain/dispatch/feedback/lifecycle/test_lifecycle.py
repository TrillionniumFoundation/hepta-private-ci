from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

from .authority import (Authority, Denied, empty, kernel, key, registry)
from .stress import challenge, corrupt, log, plan_for


BINARY = Path(os.getenv("CELL_BIN", ".")) / "lifecycle"


def fixture():
    weights = [[[0]*65 for _ in range(2)] for _ in range(8)]
    for i, w in enumerate(weights):
        w[i % 2][-1] = 1 << 24
    return dict(encoder=key(["binary-visible-actions", 1]), weights=weights)


class Catalog(unittest.TestCase):
    def setUp(self):
        parent = tempfile.TemporaryDirectory()
        self.addCleanup(parent.cleanup)
        self.folder = Path(parent.name)
        self.model = fixture()
        self.plan, self.base = plan_for(self.model)
        self.db = Authority.create(self.folder/"site", self.plan, BINARY)

    def test_parent_checks(self):
        for catalog in ([("x", {}, ["y"])], [("x", {}, []), ("x", {}, [])],
                        [("x", {}, []), ("y", {}, ["x", "x"])]):
            with self.assertRaises(Denied):
                registry(catalog)
        with self.assertRaises(Denied):
            Authority.create(self.folder/"y", {"a":dict(parents=["b"]), "b":dict(parents=["a"])},
                             BINARY)

    def test_catalog_mismatch_and_clock_rollback(self):
        other = dict(self.plan)
        other["join"] = dict(other["join"], parents=[])
        with self.assertRaises(Denied):
            replace(self.db, plan=other).state("join")
        with self.db.transaction() as c:
            c.execute("UPDATE meta SET floor=?", (2**63-1,))
        with self.assertRaises(Denied):
            self.db.state("join")

    def test_disjoint_grants(self):
        h, _ = self.db.state("left")
        twin, _ = self.db.state("right")
        self.assertNotEqual(twin.pointer, h.pointer)
        self.db.invalidate("a", "grant")
        for name in ("a", "left", "copy", "join"):
            with self.assertRaises(Denied):
                self.db.state(name)
        self.assertEqual(self.db.state("right")[0], twin)
        self.db.invalidate("left", "weights")
        with self.assertRaises(Denied):
            self.db.state("other")
        self.db.invalidate("b", "rotate")
        with self.assertRaises(Denied):
            self.db.state("right")

    def test_atomic_rollback_and_wrong_site(self):
        old, _ = self.db.state("copy")
        with self.assertRaises(RuntimeError):
            with self.db.transaction() as c:
                c.execute("DELETE FROM body")
                raise RuntimeError
        self.assertEqual(self.db.state("copy")[0], old)
        def make(name):
            if name == "corrupt":
                return self.db
            return Authority.create(self.folder/name, self.plan, BINARY)
        reasons = corrupt(make)
        self.assertEqual(reasons["swap"], "wrong snapshot owner")
        self.assertEqual(reasons["old_child"], "inactive ancestor")
        self.assertEqual(reasons["damaged"], "bad snapshot checksum")
        with self.assertRaises(sqlite3.OperationalError):
            self.db.state("copy")

    def test_refuse_clobber(self):
        with self.assertRaises(FileExistsError):
            Authority.create(self.db.path, self.plan, BINARY)

    def test_reference_ledger(self):
        prior = json.loads(Path(__file__).parents[1].joinpath("results.json").read_bytes())
        now = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(prior["receipt"]["packet_sha256"], now["payload"])
        r = now["replay"]
        self.assertEqual(r["calls"]["serve"], prior["audit"]["active"])
        self.assertEqual(r["calls"]["replay_and_feedback"],
                         prior["work"]["Fresh/Memo"]["evaluations"])
        self.assertEqual(r["native_invocations"], 1176)
        self.assertEqual(r["checked_probability_coordinates"], 7056)


@unittest.skipUnless(BINARY.is_file(), "build lifecycle and provide CELL_BIN")
class NativeLifecycle(unittest.TestCase):
    def setUp(self):
        parent = tempfile.TemporaryDirectory()
        self.addCleanup(parent.cleanup)
        self.folder = Path(parent.name)
        self.model = fixture()
        self.plan, _ = plan_for(self.model)
        self.db = Authority.create(self.folder/"site", self.plan, BINARY)
        self.bits = [0, 1, 0, 1, 1 << 63]
        self.labels = [0, 1, 1, 1, 0]

    def test_invalid_images(self):
        for v in (dict(empty(), p=[0]*6), dict(empty(), p=[2**64-1]*6),
                  dict(empty(), cells=[[0, [3]*6]]),
                  dict(empty(), cells=[[0, [0]*6], [4181, [1]*6]])):
            with self.assertRaises(subprocess.CalledProcessError):
                kernel(BINARY, self.model, self.bits, v)

    def test_no_reuse_of_operation_id(self):
        h, _ = self.db.state("left")
        self.db.serve(h, self.model, "x", self.bits)
        with self.assertRaises(Denied):
            self.db.serve(h, self.model, "y", self.bits)
        self.db.feedback(h, self.model, "x", self.bits, self.labels)
        h, _ = self.db.state("left")
        with self.assertRaises(Denied):
            self.db.serve(h, self.model, "x", self.bits)
        self.db.serve(h, self.model, "y", self.bits)
        got = self.db.feedback(h, self.model, "y", self.bits, self.labels)
        self.assertEqual(got["result"]["hits"], 3)
        self.assertEqual(got["result"]["misses"], 0)
        self.assertEqual(len(log(self.db)), 4)

    def test_corrupt_receipt(self):
        h, _ = self.db.state("left")
        self.db.serve(h, self.model, "x", self.bits)
        with self.db.transaction() as c:
            c.execute("UPDATE requests SET result='invalid'")
        with self.assertRaisesRegex(Denied, "replay"):
            self.db.feedback(h, self.model, "x", self.bits, self.labels)
        self.assertEqual(self.db.state("left"), (h, empty()))

    def test_crashes_races_and_expiry(self):
        r = challenge(self.folder, BINARY, self.model, self.bits, self.labels)
        self.assertEqual(len(r["faults"]), 6)
        self.assertEqual(len(r["races"]["same_feedback"]), 4)
        self.assertEqual(len(r["races"]["retirement"]), 4)
        self.assertEqual(r["expiry"], {"expire":"expired", "fresh":"done"})
