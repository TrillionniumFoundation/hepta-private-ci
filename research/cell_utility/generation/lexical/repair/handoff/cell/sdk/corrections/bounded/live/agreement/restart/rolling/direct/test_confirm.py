from contextlib import closing
from dataclasses import replace
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from ...durable import Refused, open_db
from ..deadline.custody import owner, Busy, CTX
from ..host import storage
from .confirm import confirm
from .fixtures import points, toy, crash, audit, snapshot_locked


def mutate(root, side, text):
    with owner(root), closing(storage.host_db(root) if side == "host" else open_db(root, side)) as db:
        with db:
            db.execute(text)


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        base = Path(cls.folder.name)
        cls.point = points(toy(True), base, (8,))[0][0]
        cls.grant = cls.point["grant"]
        cls.origins = {}
        for cut in ("done", "consumed", "admitted"):
            root = copytree(cls.point["root"], base/cut)
            crash(root, cls.grant, cut)
            cls.origins[cut] = root

    def duplicate(self, name):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return copytree(self.origins[name], Path(folder.name)/name)

    def test_done_and_consumed(self):
        for cut in ("done", "consumed"):
            root = self.duplicate(cut)
            before = audit(root)
            for stage in (cut, "done"):
                response, how, work = confirm(root, self.grant)
                self.assertEqual((response, how), (b"K", stage))
                self.assertEqual(work["transactions"], int(stage == "consumed"))
                self.assertEqual(work["db_wchar"] > 0, stage == "consumed")
                current = audit(root)
                self.assertEqual(current[0], self.point["final"])
                self.assertEqual(before[1:], current[1:])

    def test_denial(self):
        for kind in ("consumed", "done"):
            root = self.duplicate(kind)
            before = audit(root)
            grants = [None]+[replace(self.grant, **change) for change in (
                dict(approved=False), dict(scope=-1), dict(command=b"B"), dict(index=1),
                dict(version="old"), dict(host_version="old"))]
            for grant in grants:
                with self.assertRaises(Refused):
                    confirm(root, grant)
            with owner(root), self.assertRaises(Busy):
                confirm(root, self.grant)
            self.assertEqual(before, audit(root))
        for origin in (self.origins["admitted"], self.point["root"]):
            with self.assertRaises(Refused):
                confirm(origin, self.grant)

    def test_disagreement(self):
        for side, query in (("host", "UPDATE last SET op=x'42'"), ("sender", "UPDATE meta SET version='old'"),
                            ("reader", "UPDATE meta SET scope=-1"), ("reader", "UPDATE latest SET request=x'5700'"),
                            ("reader", "UPDATE latest SET reply=x'41'"), ("reader", "DELETE FROM latest"),
                            ("reader", "UPDATE latest SET seq=seq+1"), ("reader", "UPDATE latest SET m1=x''"),
                            ("sender", "UPDATE checkpoint SET trial=trial+1")):
            with self.subTest(query=query):
                root = self.duplicate("consumed")
                mutate(root, side, query)
                with owner(root):
                    original = snapshot_locked(root)
                with self.assertRaises(Refused):
                    confirm(root, self.grant)
                with owner(root):
                    self.assertEqual(original, snapshot_locked(root))

    def test_withdrawn(self):
        for side in ("host", "reader", "sender"):
            root = self.duplicate("consumed")
            mutate(root, side, "UPDATE meta SET disabled=1")
            with self.assertRaises(Refused):
                confirm(root, self.grant)
            with owner(root):
                for records in snapshot_locked(root):
                    self.assertTrue(records[0][0][-1])
                    self.assertTrue(all(not table for table in records[1:]))

    def test_own_interruption(self):
        for fault, next_stage in (("before_commit", "consumed"), ("after_commit", "done")):
            root = self.duplicate("consumed")
            child = CTX.Process(target=confirm, args=(root, self.grant, fault))
            child.start()
            child.join(15)
            self.assertEqual(child.exitcode, 91)
            child.close()
            self.assertEqual(confirm(root, self.grant)[1], next_stage)
            self.assertEqual(audit(root)[0], self.point["final"])
