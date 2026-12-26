from contextlib import closing
from dataclasses import replace
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest

from ...durable import open_db
from ..deadline.custody import owner
from .finish import complete
from .replay import origin, check, denied, interrupted, event_count, fixture


class Purposes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        cls.grant, cls.renewal, cls.expected = origin(cls.root)

    def copy(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        return copytree(self.root/"unseen", Path(folder.name)/"fresh")

    def test_only_fixed_simulation(self):
        root = self.copy()
        self.assertEqual(event_count(root), 7)
        for key in ("acknowledge", "consume", "admit"):
            denied(root, replace(self.grant, **{key: False}), self.renewal)
            denied(root, self.grant, replace(self.renewal, **{key: False}))
        for key, value in (("command", b"B"), ("index", 31), ("version", "old"), ("approved", False)):
            foreign = replace(self.grant, request=replace(self.grant.request, **{key: value}))
            denied(root, foreign, foreign)
        denied(root, self.grant, replace(self.renewal, predecessor=b"R\x02"))
        self.assertEqual(event_count(root), 7)
        answer, phase, costs = complete(root, self.grant, self.renewal)
        self.assertEqual((answer, phase), (b"K", "unseen"))
        self.assertTrue(all(v["transactions"] == 1 for v in costs.values()))
        check(root, self.grant, self.renewal, self.expected)

    def test_original_approval_required(self):
        root = fixture(self.root, "admitted", self.grant)
        now = replace(self.renewal, admit=False)
        denied(root, self.grant, replace(now, consume=False))
        result, phase, costs = complete(root, self.grant, now)
        self.assertEqual((result, phase), (b"K", "admitted"))
        self.assertEqual(costs["host"]["transactions"], 0)
        check(root, self.grant, self.renewal, self.expected)

    def test_wrong_pending_state(self):
        for side, query in (("reader", "UPDATE latest SET seq=16"), ("reader", "UPDATE latest SET reply=x'02FF'"),
                            ("sender", "UPDATE intents SET op=x'5203' WHERE i=31"),
                            ("sender", "UPDATE meta SET version='old'")):
            root = self.copy()
            with owner(root), closing(open_db(root, side)) as db:
                with db:
                    db.execute(query)
            denied(root, self.grant, self.renewal)

    def test_reader_interrupted(self):
        for cut, events in (("before_reader", 7), ("after_reader", 8)):
            record = interrupted(self.root/"unseen", self.grant, self.renewal, self.expected, cut)
            self.assertEqual(record["initial"], events)
            self.assertEqual(record["final"], 8)
