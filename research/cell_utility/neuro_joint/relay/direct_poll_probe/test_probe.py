from fractions import Fraction as F
import unittest
from .evidence import evidence,sample_bound
from .logs import observe


class Test(unittest.TestCase):
    def test_duplicate(self):
        x = evidence([(0,1),(1,0),(0,2)],F(3,4))
        self.assertEqual(x["equal"],[1])
        self.assertEqual(x["ambiguity"]["mass"],1)
        self.assertEqual(x["repetitions"],[None,None])

    def test_overlap(self):
        x = evidence([(0,0,1),(0,1,1)],F(3,4))
        self.assertEqual(x["ambiguity"]["mass"],F(1,2))
        self.assertIsNone(x["ambiguity"]["mix"])
        self.assertEqual(x["repetitions"],[None,None])
        y = evidence([(0,1),(0,0),(1,1)],F(1,2))
        self.assertEqual(y["ambiguity"]["mix"],[F(1,2),F(1,2)])

    def test_exact(self):
        x = evidence([(0,0),(1,2),(0,1)],F(1,2))
        self.assertEqual(x["worst"],F(3,4))
        self.assertEqual(x["repetitions"],[11,17])
        self.assertEqual(sample_bound(F(1,2),F(1,4)),2)
        self.assertEqual(sample_bound(F(0),F(1,4)),1)

    def test_dependence(self):
        # Copy one draw N times. Marginals are still 3/4 but all-pass stays 3/4.
        n = sample_bound(F(3,4),F(1,20))
        self.assertEqual(sum(all([x]*n) for x in (0,1,1,1)),3)
        self.assertLess(F(3,4)**n,F(1,20))

    def test_no_future(self):
        traces = [[(("assign",0,2),[(0,0,0,0),(0,0,0,1)],b""),
                   (("bridge",1),[(0,2,1,1)],bytes([k])),
                   (("assign",1,2),[(0,3,1,1),(k,3,1,2)],None)] for k in range(2)]
        self.assertEqual(*[observe(t,limit=1,listen=True) for t in traces])
        self.assertNotEqual(*[observe(t,limit=2,listen=True)[0] for t in traces])
