"""Reject structural faults before admission, including mixed-fault precedence."""
import unittest

from ordered import Rejected, evaluate, ZERO, Q
from panel import CONTEXT, identity, tag


class Spy:
    def __init__(self):
        self.calls = 0

    def evaluate(self, rows, t, lo, hi):
        self.calls += 1
        return (rows, t, lo, hi)


class TestOrder(unittest.TestCase):
    def setUp(self):
        self.e = Spy()
        self.path = ([(0, Q), (1, 0)], 1, -1, 1)
        self.ids = identity(2)

    def refuse(self, code, path=None, ctx=None):
        with self.assertRaises(Rejected) as err:
            evaluate(self.e, path or self.path, ctx or CONTEXT, self.ids)
        self.assertEqual(err.exception.code, code)
        self.assertEqual(self.e.calls, 0)

    def test_interleaved(self):
        self.ids[1] = (0, ZERO, ZERO)
        self.path[0][0] = (0, -1)
        self.refuse(2)
        self.path[0][0] = (2, Q)
        self.refuse(1)
        self.path[0][0] = (1, Q)
        self.refuse(8)

    def test_duplicate(self):
        self.ids[1] = (2, tag(1), tag(4))
        self.path[0][1] = (4, -2)
        self.refuse(9)
        self.ids[1] = (2, tag(1), ZERO)
        self.refuse(7)
        self.ids[1] = (2, tag(2), tag(4))
        self.refuse(2)

    def test_outer(self):
        bad = [ZERO]*5
        self.refuse(3, ([], 10, 0, 0), bad)
        self.refuse(1, (self.path[0], 10, 0, 0), bad)
        self.refuse(7, ctx=bad)

    def test_wire_shape(self):
        for arg in ([tag(1)]*4, [tag(1)]*6, [bytes(33)]*5, [bytearray(32)]*5):
            with self.assertRaises(TypeError):
                evaluate(self.e, self.path, arg, self.ids)
        for ids in (self.ids[1:], self.ids + [self.ids[0]],
                    [(True, tag(1), tag(1)), self.ids[1]],
                    [(2**64, tag(1), tag(1)), self.ids[1]]):
            with self.assertRaises(TypeError):
                evaluate(self.e, self.path, CONTEXT, ids)
        self.assertEqual(self.e.calls, 0)

    def test_no_hidden_reindex(self):
        self.ids.reverse()
        self.refuse(8)
        self.ids.reverse()
        self.assertEqual(evaluate(self.e, self.path, CONTEXT, self.ids), self.path)
        self.assertEqual(self.e.calls, 1)


if __name__ == '__main__':
    unittest.main()
