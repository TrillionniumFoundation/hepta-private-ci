from itertools import product
from unittest import TestCase
from . import replay as r


class Repeat(TestCase):
    def test_odd(self):
        for d,k in ((1,7),(3,3),(4,3),(7,16)):
            output=[]
            for a,b,t in r.batches(d,k):
                self.assertEqual(len(a),k)
                self.assertEqual(len(b),k)
                output.extend(zip(a[:t],b[:t],strict=True))
                if t<k:
                    self.assertTrue((a[t:]==d-1).all() and (b[t:]==d-1).all())
            self.assertEqual(output,list(product(range(d),repeat=2)))
