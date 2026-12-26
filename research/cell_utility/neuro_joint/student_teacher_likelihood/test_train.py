from fractions import Fraction as Q
from unittest import TestCase

from . import train as t


class Candidate(TestCase):
    def test_ground_truth(self):
        rows=[[11,2],[11,2],[2,11],[11,2]]
        result,cost,actions,model,low,top=t.trial(rows,16)
        self.assertFalse(result["admitted"])
        self.assertGreater(result["lower"],0)
        self.assertEqual(result["table"],t.metadata(model))
        self.assertLessEqual(low,top)
        same=t.trial([rows[0]]*4,16)
        self.assertTrue(same[0]["admitted"])
        self.assertLessEqual(same[4],0)

    def test_tight_conversion(self):
        for x in (Q(0),Q(1),Q(-1),Q(1,7),Q(2,3),Q(-4,3)):
            self.assertLessEqual(t.lo(x),x*t.GRID)
            self.assertGreaterEqual(t.hi(x),x*t.GRID)
            self.assertLessEqual(t.hi(x)-t.lo(x),1)
