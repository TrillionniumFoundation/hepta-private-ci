from decimal import Decimal as D,localcontext
from unittest import TestCase

from . import mixture as m

np = m.np


class Lower(TestCase):
    def test_recurrence(self):
        arr = m.lookup()
        with localcontext() as ctx:
            ctx.prec = 56
            for index in range(-m.LIMIT,m.LIMIT+1,11):
                y = (D(index)/m.GRID).exp()
                z = D(int(arr[index+m.LIMIT]))/m.FACTOR
                self.assertLessEqual(z,y)
                if z<m.WEIGHT:
                    self.assertLess(y-z,D("0.00001"))
        self.assertEqual(int(arr[m.LIMIT]),m.FACTOR)

    def test_anchor(self):
        check = m.table_audit()
        cutoff = check["above_anchor_units"]
        scores = np.full((m.P,m.N-m.B,m.K),-m.UNIT*40,dtype=np.int64)
        scores[:,2,m.ANCHOR] = m.THRESHOLD+cutoff-1
        scores[:,3,m.ANCHOR] = m.THRESHOLD+cutoff
        weights = np.zeros((m.P,m.K),dtype=np.int64)
        weights[:,m.ANCHOR] = weights[:,0] = m.HALF
        stops,_ = m.decisions(m.tabulate(scores),weights)
        self.assertTrue((stops==m.B+4).all())
        weights[0,0] += 1
        self.assertRaises(ArithmeticError,m.decisions,m.tabulate(scores),weights)

    def test_no_sharing(self):
        rng = np.random.default_rng(21)
        indices = rng.choice(5,size=(m.P,m.N),p=[.5,.25,.125,.0625,.0625])
        fixed = np.full_like(indices,m.ANCHOR)
        expected,levels = m.r.decisions(indices,fixed)
        scores = m.reference_tape(indices)
        self.assertTrue(np.array_equal(scores[:,:,m.ANCHOR],levels[:,m.B:]))
        weights = np.zeros((m.P,m.K),dtype=np.int64)
        weights[:,m.ANCHOR] = m.WEIGHT
        got,_ = m.decisions(m.tabulate(scores),weights)
        self.assertTrue(np.array_equal(got,expected))

    def test_finite_values(self):
        trial = np.array([-2**52,-2**38,m.THRESHOLD-1,m.THRESHOLD,2**40],dtype=np.int64)
        vals = m.tabulate(trial)
        self.assertEqual(vals[0],0)
        self.assertEqual(vals[-1],m.WEIGHT*m.FACTOR)
        self.assertTrue(vals[2]<m.FACTOR==vals[3])
