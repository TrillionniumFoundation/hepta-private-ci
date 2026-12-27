from unittest import TestCase
from fractions import Fraction as F
from ..direct_cancel_wealth18.weights import lattice
from .rows import (Q,CAPS,PILOTS,Z,Posterior,Reader,add,TAGS,quantize)
from .replay import packed,unpacked,panel
from .score import price,compute,PRIMARY_ID,READ,UNIT,BYTE
from .pilot import sender,position


class Test(TestCase):
    def test_exact(self):
        for counts in (Z,(0,2000000,0),(1024,8,3)):
            for cap in CAPS:
                r = Posterior(counts,cap)
                original = r.predict()
                r.receive(Z)
                self.assertEqual(original,r.predict())
                states = [F(a,r.n) for a in r.pseudo]
                n = r.alpha
                for d in ((1,0,0),(0,2,1),(0,0,25000)):
                    m = sum(d)
                    grad = [-x/p for x,p in zip(d,states)]
                    bias = sum(v*z for v,z in zip(grad,states))
                    new = [p-p*(g-bias)/(n+m) for p,g in zip(states,grad)]
                    r.receive(d)
                    self.assertEqual(new,[F(v,r.b) for v in r.a])
                    self.assertEqual(r.predict()[0],lattice(tuple(new)))
                    states,n = new,n+m
        with self.assertRaises(ValueError):
            Posterior((-1,2,0),8)

    def test_gradient(self):
        p = Posterior(Z,8)
        p.receive((1,0,0))
        x,y = p.predict()
        self.assertEqual(x[0],Q//2)
        self.assertLess(y[0],x[0])
        self.assertEqual(quantize((1,1,1)),(87382,87381,87381))

    def test_batches(self):
        a,b = Posterior(Z,32),Posterior(Z,32)
        d,e = (3,0,0),(0,8,1)
        a.receive(d)
        a.receive(e)
        b.receive(add(d,e))
        self.assertEqual(a.predict()[0],b.predict()[0])
        self.assertNotEqual(a.predict()[1],b.predict()[1])

    def test_remote(self):
        tab = {k:Z for k in ("1","2","3")}
        r = Reader({p:tab for p in PILOTS})
        first = r.forecast("1")
        r.observe("1",0)
        other = dict(tab)
        other["1"] = (0,5,2)
        previous = r.forecast("1")
        r.synchronize(other)
        post = r.forecast("1")
        self.assertNotEqual(first,previous)
        self.assertEqual(previous[:6],post[:6])
        self.assertNotEqual(previous[6:12],post[6:12])
        r.synchronize(other)
        self.assertEqual(post,r.forecast("1"))
        self.assertEqual(unpacked(packed(post)),post)
        self.assertEqual(r.inspect(),(27,81))
        with self.assertRaises(ValueError):
            r.synchronize(tab)

    def test_terminal(self):
        class Tool:
            def get_flight_status(self,a,d):
                return "available"
        tab = {k:Z for k in ("1","2","3")}
        priors = [{p:tab for p in PILOTS} for i in range(8)]
        rows = [[(str(i),"2024-05-20") for i in range(8)]]+[[] for c in range(7)]
        receipt,cases,timing = panel(Tool(),rows,priors,"fixed")
        self.assertEqual((receipt["network"]["wire"],receipt["calls"]["queries"]),(644,8))
        stats = compute([item[1:] for item in cases])
        fees = price(stats,[receipt])
        self.assertEqual(fees["bytes"][PRIMARY_ID],368+644)
        self.assertEqual(fees["paid"][PRIMARY_ID],0)
        self.assertEqual(fees["free_calendar"],-fees["total_cost"][PRIMARY_ID])
        self.assertEqual(READ*10,BYTE*100000)
        self.assertEqual(READ*10,UNIT)

    def test_order(self):
        xs = [("two","2024-05-14"),("one","2024-05-12"),("two","2024-05-13")]
        self.assertEqual(sorted(xs,key=position),sorted(xs[::-1],key=position))
        self.assertIn(sender(xs[0][0]),range(8))
