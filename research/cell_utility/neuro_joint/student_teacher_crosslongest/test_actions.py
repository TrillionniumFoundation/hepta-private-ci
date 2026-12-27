import unittest
from . import actions as a


class Router(unittest.TestCase):
    def test_fallback(self):
        result,depth = a.decide([3,3,2,0,0,0],True)
        self.assertEqual(depth,3)
        self.assertEqual(result[:6],(False,True,False,False,True,True))
        result,depth = a.decide([1,3,4,0,0,0],False)
        self.assertEqual(result[:6],(True,True,True,False,False,False))
        self.assertEqual(result[6:],(False,True,True,False,False,False))

    def test_missing(self):
        result,depth = a.decide([0]*6,True)
        self.assertEqual(depth,0)
        self.assertEqual(sum(result),1)
        self.assertTrue(result[5])

    def test_deeper_negative(self):
        r,n = a.decide([1,1,1,1,1,1],True)
        self.assertFalse(r[0])
        self.assertEqual(n,6)
