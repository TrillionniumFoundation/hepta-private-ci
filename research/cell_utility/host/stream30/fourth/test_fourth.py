"""Offline structural tests without any public trajectories."""
from unittest import TestCase
from unittest.mock import patch

from ..connection.model import Rule, allow, decide
from .archive import jobs, scoped, verify
from .model import Branch, bind, votes


class Fourth(TestCase):
    def test_no_fourth_in_fitting(self):
        for bad in ("F", "GCFO", "FC"):
            with self.assertRaises(ValueError):
                scoped(None, bad, test=False)
        with self.assertRaises(ValueError):
            verify(b"wrong version")
        panels = list(jobs())
        self.assertEqual(len(set(panels)), 15)
        self.assertTrue(all(stage[0] not in pool for stage, pool, _ in panels))

    def test_vote_boundary(self):
        x, z = (0, 0, 1, 1), (1, 0, 1, 1)
        a = votes([(x, True), (x, False), (z, True), (z, False)])
        b = votes([(x, True)])
        self.assertEqual(a, [[1, 2], [1, 2]])
        t = Branch("T", a, b, None, None)
        v = Branch("V", a, b, None, None)
        self.assertFalse(t.choose(x, None))
        self.assertTrue(v.choose(x, None))
        self.assertFalse(v.choose(z, None))

    def test_only_empty_group_falls_back(self):
        x, z = (0, 0, 1, 1), (1, 0, 1, 1)
        m = Rule("M", ())
        empty_dev = Branch("H", votes([]), votes([(z, False)]), m, None)
        self.assertTrue(empty_dev.choose(x, None))
        self.assertFalse(empty_dev.choose(z, None))
        present = Branch("H", votes([]), votes([(x, True)]), m, None)
        self.assertFalse(present.choose(x, None))

    def test_withdraw_all_new_rules(self):
        g = allow()
        g.learn = False
        for arm in "THV":
            name, active = bind({arm: None, "E": Rule("E", ())}, arm)
            self.assertEqual(decide(name, active, {}, (0, 0, 0, 0), g), ("E", True))
            self.assertEqual(decide(name, active, {}, (1, 0, 0, 0), g), ("E", False))

    def test_task_roster(self):
        with patch("host.stream30.fourth.archive.material",
                   side_effect=[(list(range(50)), {i: [] for i in range(50)}, None),
                                (list(range(1, 51)), {}, None)]):
            with self.assertRaisesRegex(ValueError, "overlap"):
                scoped(None, "CO", test=False)
