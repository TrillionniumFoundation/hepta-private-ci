from unittest import TestCase
from . import native as n


class Frame(TestCase):
    def test_offsets(self):
        row = tuple(range(n.ARMS))
        data = n.packet([row,row])
        self.assertEqual(n.ROW.unpack(data[8:512]),row)
        self.assertEqual(n.HEAD.unpack(data[:8]),(b"CFS1",2))
        self.assertEqual(n.winner(row),125)
        self.assertEqual(n.winner([3]*n.ARMS),0)
        self.assertLess(48*n.MAX,n.Q)
