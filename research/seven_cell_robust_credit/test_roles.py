from itertools import product
import os
from pathlib import Path
import unittest

from bridge import select_orders
from circuit import Circuit, MAX, OFFSET


def word(n, w, l, d):
    return n+(w << 16)+(l << 32)+(d << 48)


class NativeRoles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ops = Circuit(Path(os.environ["ROLE_LIBRARIES"])).ops

    def test_perception(self):
        perceive = self.ops["perceive"]
        for v, e, r, m in product(range(1, 8), range(2), [0, 1, 4161600], [1, 4161600]):
            self.assertEqual(perceive(v, e, r, m), 4*v+2*e+int(r > m))
        for args in ((0, 1, 0, 0), (8, 1, 0, 0), (1, 2, 0, 0), (1, 0, 4161601, 0)):
            self.assertEqual(perceive(*args), MAX)

    def test_memory_and_signed_effect(self):
        remember, predict = self.ops["remember"], self.ops["predict"]
        for n in [0, 3, 4095]:
            for w in range(min(n, 4)+1):
                for l in range(min(n-w, 4)+1):
                    for d in {w+l, n}:
                        for x, y, t in product(range(3), repeat=3):
                            state = remember(word(n, w, l, d), x, y, t)
                            win, lose = w+int(x != y == t), l+int(y != x == t)
                            self.assertEqual(state, word(n+1, win, lose, d+(x != y)))
                            self.assertEqual(predict(OFFSET, state, 1), OFFSET+16*(win-lose)-(n+1))
                            self.assertEqual(predict(OFFSET, state, 0), OFFSET)
        for state in [word(1, 2, 0, 1), word(4097, 0, 0, 0), word(2, 0, 1, 3), MAX]:
            self.assertEqual(remember(state, 0, 0, 0), MAX)
            self.assertEqual(predict(OFFSET, state, 1), MAX)
        self.assertEqual(remember(4096, 0, 0, 0), MAX)
        self.assertEqual(remember(0, 0, 64, 0), MAX)
        self.assertEqual(predict(0, 1, 1), MAX)
        self.assertEqual(predict(2*OFFSET, word(1, 1, 0, 1), 1), MAX)
        self.assertEqual(predict(0, 0, 2), MAX)

    def test_threshold_and_no_update(self):
        for i, j, a, b in product(range(8), range(8), [0, OFFSET, 2*OFFSET], [0, OFFSET, 2*OFFSET]):
            self.assertEqual(self.ops["control"](i, a, j, b), j if (b, -j) > (a, -i) else i)
            self.assertEqual(self.ops["verify"](1 << i, a, 1 << j, b), 1 << (j if b > a else i))
        self.assertEqual(self.ops["control"](7, 1, 8, 2), MAX)
        self.assertEqual(self.ops["verify"](2**32-1, 0, 2**32, 1), MAX)
        for name in ("control", "verify", "predict", "perceive", "remember"):
            f = self.ops[name]
            for j in range(len(f.argtypes)):
                args = [1]*len(f.argtypes)
                args[j] = MAX
                self.assertEqual(f(*args), MAX)


    def test_serving_uses_reopened_actions_and_rejects_incomplete_inputs(self):
        api = Circuit(Path(os.environ["ROLE_LIBRARIES"]))
        reqs = [["k", 0, 0, 3, [0, 1], [4, 5]] for _ in range(256)]
        rows = [dict(task=j, groups=[[4, 1], [5, 0]], reads=1, rows=2) for j in range(256)]
        previous = select_orders(api, reqs, rows)
        rows[17]["groups"] = [[4, 0], [5, 1]]
        current = select_orders(api, reqs, rows)
        self.assertEqual([j for j in range(len(current)) if current[j] != previous[j]], [17])
        self.assertEqual((previous[17][-1], current[17][-1]), ([0], [1]))
        for bad in ([[4, 1]], [[4, 0], [5, 1], [5, 1]], [[4, 1], [5, 1]], [[4, 1], [5, 2]]):
            rows[17]["groups"] = bad
            with self.assertRaises(ValueError):
                select_orders(api, reqs, rows)
