import unittest

from . import bound as b


class Matrix(unittest.TestCase):
    def test_tradeoff(self):
        rows=([0,0],[3,0],[0,1])
        self.assertEqual(b.allowed(rows),(0,))
        self.assertEqual(b.envelope({1:rows}),[["0","3/4",3,-3],["3/4","1",0,1]])

    def test_flat(self):
        rows=([0,0],[3,3],[0,1])
        self.assertEqual(b.allowed(rows),(1,))
        self.assertEqual(b.envelope({1:rows}),[["0","1",3,-2]])

    def test_prior(self):
        rows=([1,0],[3,3],[0,100])
        self.assertEqual(b.allowed(rows),(0,))
        self.assertEqual(b.envelope({1:rows}),[["0","1",3,-3]])
