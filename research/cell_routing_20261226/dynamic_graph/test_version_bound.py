"""Only exact integer and fractional algebra. No model or floating-point dependency."""
from fractions import Fraction as F
import itertools
import unittest

from version_bound import Label, compose, Tape, examples


class TestBound(unittest.TestCase):
    def test_scalar_attainment(self):
        rows=0
        choices=[F(i,4) for i in range(5)]
        for x,y,z in itertools.product(choices,repeat=3):
            if x+y+z>1:
                continue
            for m,r in itertools.product(range(5),repeat=2):
                noise=r*(1-x-y-z)
                line=Tape(r)
                i=line.root()
                j=line.add([],r)
                a,b=F(m),F(r)
                for _ in range(4):
                    u=line.add([(i,x),(i,z),(j,y)],noise)
                    d=noise+(x+z)*a+y*b
                    label=line.get(u)
                    self.assertEqual(label.bound(m),d)
                    self.assertEqual(label.disturbance,(1-label.mass)*r)
                    self.assertLessEqual(d,r+label.mass*max(m-r,0))
                    i,j,a,b=j,u,b,d
                    rows+=1
        self.assertEqual(rows,3500)

    def test_copy_growth(self):
        self.assertEqual(examples()["invalidated"],241)
        line=Tape()
        v=line.root()
        w=v
        for count in range(12):
            v=line.add([(line.copy(v),1),(line.copy(v),1)])
            w=line.add([(w,1)],F(1,32))
            self.assertEqual(line.get(v).mass,2**(1+count))
            self.assertEqual(line.get(w).disturbance,F(count+1,32))

    def test_invalidate(self):
        line=Tape(2)
        a,b=line.root(),line.root()
        old=line.add([(b,1),(a,0)])
        child=line.copy(old)
        spare=line.copy(b)
        late=line.add([(spare,F(1,2)),(child,F(1,2))])
        self.assertEqual(line.retire(a),{a,old,child,late})
        self.assertEqual(line.get(spare).bound(4),4)
        for v in (a,old,child,late):
            with self.assertRaises(ValueError):
                line.copy(v)
        self.assertEqual(line.retire(b),{b,spare})

    def test_validation(self):
        line=Tape(7)
        root=line.root()
        for w in (-1,1.,False,F(-1,32),2):
            with self.assertRaises(ValueError):
                line.add([(root,w)])
        for v in (1,True,-1,F(0)):
            with self.assertRaises(ValueError):
                line.copy(v)
        with self.assertRaises(ValueError):
            line.add([(root,1)],F(1,10000))
        with self.assertRaises(ValueError):
            compose([(1,Label(F(-1),F(0)))])
        self.assertEqual(len(line.values),1)
        self.assertEqual(line.children,[set()])


if __name__=="__main__":
    unittest.main()
