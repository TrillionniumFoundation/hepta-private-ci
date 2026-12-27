import unittest
from random import Random
from fractions import Fraction as F
from exact import Bucket,Table,Curve,ZERO,unit,F,S
from optimize import robust,naive,game

def dist(d):
    return Bucket().put(d,[F(1),F(0),F(0),F(0),F(0)]).law()

def constant(k):
    return dist({F(k):F(1)})

def objective(d):
    check=sum(k*v for k,v in d.items())-F(1,100)
    tail=F(1,20)
    for k,v in sorted(d.items()):
        m=min(tail,v)
        check+=5*k*m
        tail-=m
    return check

def counterexample():
    zero=constant(0)
    return Table([[zero,zero],[constant(F(1,64)),dist({F(-1):F(1,4),F(1):F(3,4)})]])

class Tests(unittest.TestCase):
    def test_negative_inside(self):
        t=counterexample()
        f=t.pure(1)
        g=t.pure(0)
        self.assertEqual((f(0)-g(0),f(1)-g(1)),(F(5,256),F(1,4)))
        self.assertEqual(f.worst(g),(-F(11,80),F(1,5)))
        self.assertEqual(f.knots,(0,F(1,5),1))

    def test_mixture(self):
        z,a=constant(0),constant(1)
        t=Table([[z,a],[a,z]])
        beta,cert=robust(t,ZERO)
        self.assertEqual(beta,(F(1,2),F(1,2)))
        self.assertEqual(t.curve(beta).worst(ZERO)[0],F(49,100))
        self.assertTrue(cert['tol_met'])
        self.assertEqual(naive(t,ZERO)[1],[615000000000,615000000000])

    def test_nonzero_gap(self):
        t=Table([[constant(x),constant(y)] for x,y in ((3,-2),(-1,3))])
        w,cert=robust(t,ZERO,limit=0)
        self.assertFalse(cert['tol_met'])
        self.assertGreater(cert['gap_pico'],120000000000)
        w,cert=robust(t,ZERO)
        self.assertTrue(cert['tol_met'])
        self.assertGreater(cert['nodes'],1)
        self.assertLessEqual(cert['bracket'][0],F(241,900)*S)
        self.assertGreaterEqual(cert['bracket'][1],F(241,900)*S)

    def test_exact_upper(self):
        # No assumption that the LP proposal is exact.
        a=[[F(2,3),F(0)],[F(0),F(1,7)]]
        w,y,upper,lower=game(a)
        self.assertLessEqual(lower,F(2,17))
        self.assertGreaterEqual(upper,F(2,17))
        self.assertLess(upper-lower,F(1,10**9))

    def test_upper_hull_and_knots(self):
        rng=Random(118)
        for _ in range(150):
            lines=[(rng.randrange(-8,9),rng.randrange(-16,17)) for k in range(12)]
            f=Curve(lines)
            for q in range(21):
                p=F(q,20)
                self.assertEqual(f(p),max(x*p+y for x,y in lines))
            g=Curve([(3,2),(-3,4)])
            self.assertEqual(f.worst(g)[0],min(f(p)-g(p) for p in f.knots+g.knots))

    def test_exact_raw_tail(self):
        rng=Random(53311)
        for _ in range(8):
            ds=[]
            for i in range(3):
                laws=[]
                for j in range(2):
                    d0={F(k,8):rng.randrange(1,80) for k in range(-8,9)}
                    laws.append({k:F(v,sum(d0.values())) for k,v in d0.items()})
                ds.append(laws)
            t=Table([[dist(d) for d in row] for row in ds])
            for w in [unit(1,3),(F(1,3),F(1,6),F(1,2))]:
                c=t.curve(w)
                for p in [F(i,10) for i in range(11)]+list(c.knots):
                    raw={k:sum(v*((1-p)*d[0][k]+p*d[1][k]) for d,v in zip(ds,w))
                         for k in ds[0][0]}
                    truth=objective(raw)
                    self.assertLessEqual(c(p),truth)
                    self.assertGreaterEqual(c(p)+t.error,truth)

    def test_refuse(self):
        with self.assertRaises(ValueError):
            constant(F(1,3))
        with self.assertRaises(ValueError):
            dist({F(1):F(1,3)})
        t=counterexample()
        with self.assertRaises(ValueError):
            t.curve((F(-1),F(2)))
        with self.assertRaises(ValueError):
            t.pure(0)(F(11,10))
if __name__=='__main__':
    unittest.main()
