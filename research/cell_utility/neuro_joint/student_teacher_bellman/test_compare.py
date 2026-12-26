from unittest import TestCase
from . import compare as c


class Overlap(TestCase):
    def test_thresholds(self):
        self.assertEqual(c.intersection(([235,225],[236,224]),([236,225],[236,225])),([236,225],[236,225]))
        self.assertEqual(c.intersection(([235,237],[236,236]),([236,237],[236,237])),([236,237],[236,237]))

    def test_widths(self):
        x=[0,0,1,2,3,4,5,5,5]
        y=[1,17,34,50,64,80,83]
        a=dict(state=c.np.asarray(x,dtype=c.np.uint64),info=dict(terms=1,radius=4,edge=1))
        b=([c.np.asarray(y,dtype=c.np.uint64)],dict(terms=1,cut=3,center=2,edge=1,floor=1))
        self.assertEqual(c.check_all([a],[b],1),(5,2))
