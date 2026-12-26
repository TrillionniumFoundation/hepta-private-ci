from unittest import TestCase
from . import marginals as m


class Codec(TestCase):
    def test_order(self):
        groups={k:([1,2,3],[3,2,1],[0,3,2]) for k in m.NAMES}
        self.assertEqual(m.ordering(groups),([2,1,0],[1,2,0]))

    def test_roundtrip(self):
        history=[i**5 for i in range(m.k.W)]
        peers=list(range(19600))
        groups={k:(history,history[::-1],peers) for k in m.NAMES}
        buffer=m.serialize(groups)
        self.assertEqual(m.unpack(buffer),groups)

    def test_sparsity(self):
        row=[0,1,3,13,41]
        integral=m.k.quantized(row,58)
        self.assertLessEqual(sum(integral),m.scale)
        self.assertGreaterEqual(sum(integral),m.scale-5)
