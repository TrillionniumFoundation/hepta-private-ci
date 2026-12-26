from unittest import TestCase
from . import law as a


class Tests(TestCase):
    def test_refine(self):
        base=a.Q(65,64)
        for x,y in ((1,3),(3,1),(65,64),(1,1),(64,65),(12,15)):
            j,l,u,z,m=a.refinement(x,y,64)
            self.assertEqual(l+u,x)
            self.assertEqual(l*z+u*z*base,y)
            self.assertEqual(z,base**j)
            self.assertIn(m,(j,j+1))
            if y in (64,65) or y==x:
                self.assertEqual(u,0)

    def test_shift(self):
        counts=[[1,2,2,3],[2,1,3,2]]
        with a.compiled() as (fn,_):
            for flag in (False,True):
                kernels,_=a.kernels(counts,64,flag)
                for dx,coeff in kernels:
                    row=a.np.zeros(129,dtype=a.np.uint64)
                    row[64]=a.S
                    for _ in range(6):
                        out=[0]*len(row)
                        for i,y in enumerate(row.tolist()):
                            for d,w in zip(dx.tolist(),coeff.tolist(),strict=True):
                                if 0<=i+d<len(out):
                                    out[i+d]+=w*y
                        fn((dx,coeff),row)
                        self.assertEqual(row.tolist(),[x//a.S for x in out])

    def test_equal(self):
        x=a.np.array([0,a.S,0],dtype=a.np.uint64)
        self.assertTrue(a.evidence((x,x),64,1,True)["success"])
        self.assertFalse(a.evidence((x,x),64,1,False)["success"])
