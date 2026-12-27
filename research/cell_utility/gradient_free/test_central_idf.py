import unittest

import numpy as np

from . import central_idf as ci, owner_wire as w, owner_study as owner, study_central_idf as study


class CentralIDFTests(unittest.TestCase):
    def setUp(self):
        y = np.arange(w.NCLASS)
        self.data = {0: (["unique row fragment"]+[f"phrase apple {i}" for i in y], np.r_[0, y]),
                     1: ([f"other transcript {i} longer" for i in y], y)}
        self.test = [f"phrase {i} apple" for i in y], y
        self.domains = y % 10

    def test_local_mapping_reindexing_and_withdrawals(self):
        root = None
        for condition in study.SCOPES:
            data = owner.revised(self.data, condition)
            state, release, report = study.proxy(data, condition, root)
            if not root:
                root = state
            reference = owner.reference(data, True, release[0], self.test)
            audit = study.verify(data, self.test, self.domains, release, reference["accuracy"])
            self.assertEqual(audit["direct_changed"], 0)
            self.assertEqual(audit["analytical"]["wrong"], 0)
            self.assertLessEqual(audit["analytical"]["covered"], audit["realized"]["covered"])
            self.assertGreater(report["traffic"]["replicas"], report["traffic"]["central"])
            if condition == "owner":
                self.assertNotIn("upload", report["traffic"]["messages"])
                self.assertNotIn(0, state.records)

    def test_duplicate_stale_wrong_map_and_incomplete(self):
        ledger = ci.Ledger(self.data)
        a, b = ci.messages(0, 0, *self.data[0])
        with self.assertRaises(ValueError):
            ledger.accept(2, a, b)
        d, e = ci.messages(0, 0, *self.data[1])
        with self.assertRaises(ValueError):
            ledger.accept(0, a, e)
        ledger.accept(0, a, b)
        with self.assertRaises(ValueError):
            ledger.accept(0, a, b)
        with self.assertRaises(ValueError):
            ledger.publish()
        ledger.accept(1, *ci.messages(1, 0, *self.data[1]))
        msg = w.pack("withdraw", 0, 0, w.unpack(b)[0]["space"], prior=w.c.digest(b), scope="row")
        new, _ = ledger.advance(msg)
        with self.assertRaises(ValueError):
            ledger.publish()
        with self.assertRaises(ValueError):
            ledger.advance(msg)
        with self.assertRaises(ValueError):
            new.accept(0, a, b)
        with self.assertRaises(ValueError):
            new.publish()

    def test_known_zero_error_and_impossible_radius(self):
        texts, y = self.data[1]
        space = w.Space.shared(len(y), w.df(texts))
        _, old, new, bound, actual = ci.direct_moments(texts, y, space)
        self.assertLess(actual.max(), 1e-12)
        self.assertEqual(bound.max(), 0.)
        a = np.eye(2)
        check = ci.certificate(a, a, np.zeros(2))
        self.assertEqual(check["covered"], 2)
        with self.assertRaises(ArithmeticError):
            ci.certificate(a, a[::-1], np.zeros(2))

    def test_reference_withdraws_exactly_once(self):
        _, initial, _ = study.reference_branch(self.data, "initial", self.test, None)
        size = initial["space"].rows
        for scope, drop in (("row", 1), ("owner", len(self.data[0][0]))):
            rows, after, _ = study.reference_branch(self.data, scope, self.test, initial)
            self.assertEqual(after["space"].rows, size-drop)
            self.assertEqual(len(owner.flatten(rows)[0]), size-drop)
