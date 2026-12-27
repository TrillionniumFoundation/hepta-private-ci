"""Predictions read only the permitted part, never a stale report."""
import unittest
import numpy as np

from .actions import enrollment, infer, receivers


class Protected(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = receivers()
        cls.rows = np.ones((6, 4, 7), dtype=np.uint8)
        cls.rows[:, :, -1] = 0
        cls.rows[3, :, 0] = 2
        cls.demand = np.array([[2, 0, 0, 0, 0, 0], [0]*6], dtype=np.uint8)

    def test_permission_guard(self):
        for context, permitted in [((42, 1), True), ((62, 1), False)]:
            out, hit = infer(self.tables, context, {}, None, self.demand, permission=permitted)
            self.assertIsNone(hit)
            self.assertTrue((out == 2).all())

    def test_protected_toggle(self):
        visible = {j:self.rows[j] for j in range(1, 6)}
        x = self.rows[:, :, :6].copy()
        code1, costs, _ = enrollment(x, 2)
        x[0, 0, 0] = 2
        code2, _, _ = enrollment(x, 2)
        self.assertTrue((code1[1::2] == code2[1::2]).all())
        self.assertTrue((code1[0::2, 1] != code2[0::2, 1]).all())
        self.assertEqual(costs[0], 2)
        self.assertEqual(costs[-1], 0)
        a, _ = infer(self.tables, (62, 1), visible, code1, self.demand, permission=True)
        b, _ = infer(self.tables, (62, 1), visible, code2, self.demand, permission=True)
        self.assertTrue((a[:, 1] == 0).all() and (b[:, 1] == 0).all())
        self.assertTrue((a[0::2, 0] == 1).all() and (a[1::2, 0] == 2).all())
        self.assertTrue((b[:, 0] == 2).all())

    def test_confirmed_veto(self):
        visible = {j:self.rows[j].copy() for j in range(1, 6)}
        visible[3][0, -1] = 1
        code, _, _ = enrollment(self.rows[:, :, :6], 2)
        a, _ = infer(self.tables, (62, 1), visible, code, self.demand, permission=True)
        self.assertTrue((a == 0).all())
