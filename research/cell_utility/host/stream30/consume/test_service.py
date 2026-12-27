"""Isolated synthetic controls for the actual downstream verifier."""
from dataclasses import replace
from unittest import TestCase

from .local import Approval, Card, Generic, Key, Local, body
from .study import training, cases


class Results(TestCase):
    def test_all_cards_and_bad_inputs(self):
        for site in range(6):
            for edition in (1, 2):
                for channel in range(6):
                    key = Key(site, edition, channel)
                    spec = Card(key)
                    low = [0]*key.columns
                    high = [key.bound(i) for i in range(key.columns)]
                    for values in (low, high):
                        valid = body(key, edition, values)
                        self.assertEqual(spec.verify(key, valid), Generic.verify(key, valid))
                    changes = [{"version": 3-edition}, {"version": True}, {"v0": -1},
                               {"v0": True}, {"v0": "1"}, {"v0": 1.0},
                               {"v0": high[0]+1}, {"method": "other"}, {"extra": 0}]
                    for sample in [dict(valid, **delta) for delta in changes]+[
                            body(key, edition, low[:-1])]:
                        for verifier in (spec, Generic):
                            with self.assertRaises(ValueError):
                                verifier.verify(key, sample)

    def test_schedule_and_targets(self):
        source = set((t.context, t.key, tuple(t.points)) for t in training())
        for size in (1, 6):
            tests = list(cases(size))
            self.assertEqual(len(tests), 24)
            self.assertTrue(all((t.context, t.key, tuple(t.points)) not in source for t in tests))
            self.assertEqual(sum(t.key.method == training()[t.context].key.method for t in tests), 18)
            self.assertTrue(all(t.key.reduce(t.points) == t.expected for t in tests))
            self.assertEqual(len({(t.context, t.key, tuple(t.points)) for t in tests}), len(tests))


class Consumer(TestCase):
    def setUp(self):
        self.time = 10
        self.site = Local("F", 1, clock=lambda: self.time)
        self.t = Approval("demo", 0, 1, True, True, 80)
        self.task = training()[0]
        self.args = (self.t, self.task.context, self.task.key, 1, self.task.points, 0)

    def test_separate_permits(self):
        with self.assertRaises(PermissionError):
            self.site.issue(replace(self.t, service=False))
        no_shadow = replace(self.t, observe=False)
        self.site.issue(no_shadow)
        with self.assertRaises(ValueError):
            self.site.propose(no_shadow, 0)
        self.assertEqual(self.site.demand(no_shadow, *self.args[1:]), self.task.expected)
        with self.assertRaises(PermissionError):
            self.site.demand(*self.args)
        self.assertEqual(self.site.meter["accepted"], 1)

    def test_wrong_card_and_retries(self):
        s = self.site
        s.issue(self.t)
        s.propose(self.t, 0)
        s.propose(self.t, 0)
        self.assertEqual(s.meter["spec"], 1)
        self.assertEqual(s.demand(*self.args), self.task.expected)
        self.assertEqual(s.meter["wrong"], 1)
        self.assertEqual(s.demand(*self.args), self.task.expected)
        with self.assertRaises(ValueError):
            s.demand(*self.args[:4], [2]*len(self.task.points), 0)
        with self.assertRaises(PermissionError):
            s.demand(replace(self.t, unit="another"), *self.args[1:])
        self.assertEqual(s.meter["accepted"], 1)
        self.assertEqual(s.meter["replayed"], 1)
        s.revoke()
        with self.assertRaises(PermissionError):
            s.demand(*self.args)
        self.assertFalse(s.cache)

    def test_version_change(self):
        s = self.site
        s.issue(self.t)
        s.propose(self.t, 0)
        s.demand(*self.args)
        s.epoch(2)
        self.assertEqual(s.meter["obsolete"], 2)
        self.assertFalse(s.cache)
        with self.assertRaises(PermissionError):
            s.demand(*self.args)
        with self.assertRaises(ValueError):
            s.issue(replace(self.t, version=2))
        t = replace(self.t, version=2, unit="fresh")
        s.issue(t)
        with self.assertRaises(ValueError):
            s.demand(t, *self.args[1:])
        key = replace(self.task.key, version=2)
        self.assertEqual(s.demand(t, 0, key, 2, self.task.points, 0), key.reduce(self.task.points))

    def test_expire_and_invalid(self):
        s = self.site
        s.issue(self.t)
        with self.assertRaises(ValueError):
            s.demand(*self.args[:4], [-1]*len(self.task.points), 0)
        self.assertEqual(s.meter["accepted"], 0)
        self.time = self.t.until
        with self.assertRaises(PermissionError):
            s.demand(*self.args)
