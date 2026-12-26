import itertools
import unittest
from .isolate import distribution


class Counts(unittest.TestCase):
    def test_multiplicity(self):
        for values in [[0],[1,1,-1,0],[-2,3,3,4,-1]]:
            raw=[sum(row) for row in itertools.product(values,repeat=len(values))]
            self.assertEqual(distribution(values),
                dict(total=len(raw),negative=sum(x<0 for x in raw),equal=raw.count(0),
                     positive=sum(x>0 for x in raw),min=min(raw),max=max(raw)))
