from unittest import TestCase
from . import check as c


class Inverse(TestCase):
    def test_ends(self):
        z=c.ladder()
        for i in [0,1,4096,8312,11000,c.R]:
            self.assertTrue(z[i]-1<c.S*c.Q(256,257)**i<=z[i])
        self.assertLess(z[c.R],2)
        self.assertTrue(all(x>=y for x,y in zip(z,z[1:])))

    def test_symmetry(self):
        # Direct orientation in the first row, inverted in the second.
        x=c.np.array([[c.S-1,0,0,0,1,0,0,0],[1,0,0,0,c.S-1,0,0,0]],c.np.uint64)
        y=c.np.array([[c.S,0,0,0],[0,0,0,0]],c.np.uint64)
        z=c.ladder()
        with c.program() as (join,_):
            hist=join(z,x,y)
        (p,q),book=c.project(hist,z)
        self.assertEqual(book["discarded"],2)
        self.assertEqual(sum(p.values()),sum(q.values()))
        self.assertTrue(all(q.get(-k)==v for k,v in p.items()))

    def test_equal(self):
        x=c.np.array([[c.S,0,0,0,c.S,0,0,0]],c.np.uint64)
        y=c.np.array([[c.S,0,0,0]],c.np.uint64)
        z=c.ladder()
        with c.program() as (join,_):
            hist=join(z,x,y)
        laws,_=c.project(hist,z)
        self.assertEqual(laws,[{0:1},{0:1}])

    def test_unbalanced(self):
        x=c.np.array([[c.S,0,0,0,0,c.S,0,0]],c.np.uint64)
        y=c.np.array([[c.S,0,0,0]],c.np.uint64)
        z=c.ladder()
        with c.program() as (join,_):
            hist=join(z,x,y)
        # Add the matching orientation. Marginals still total one.
        hist[1,0]=hist[0,0]
        (p,q),book=c.project(hist,z)
        self.assertEqual(book["outside"],[c.S,c.S])
        self.assertEqual(book["remainder"],[0,0])
        self.assertEqual(p,q)
        self.assertFalse(p)
