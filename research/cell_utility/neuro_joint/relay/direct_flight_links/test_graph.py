from fractions import Fraction
from unittest import TestCase
from ..direct_flight_hint.test_hint import A,B,D,cells,history,sync
from .graph import History,ring
from .relay import Directed


class Trial(TestCase):
    def test_arms(self):
        for i in range(8):
            active = {j for j in range(1,8) if j!=i}
            for t in range(12):
                self.assertEqual(set(ring(i,t)),active)
                self.assertEqual(len(ring(i,t)),len(active))
        self.assertEqual(ring(0,0),list(range(1,8)))
        self.assertEqual(ring(6,0),[7,1,2,3,4,5])

    def test_clock(self):
        h = History("learn2")
        self.assertEqual(h.recipients(0,7),[1,2])
        h.received(7,1,0)
        h.received(7,1,0)
        self.assertEqual(h.score(0,1),Fraction(1,2))
        self.assertEqual(h.recipients(0,8),[1,2])
        h.received(8,1,0)
        with self.assertRaises(ValueError):
            h.received(7,3,0)
        with self.assertRaises(ValueError):
            h.received(7,2,1)
        h.close()
        self.assertEqual(h.score(0,1),Fraction(3,4))
        self.assertEqual(h.score(0,2),Fraction(1,4))
        self.assertEqual(h.recipients(0,8),[1,3])
        for _ in range(11):
            h.close()
        self.assertEqual(h.summary()[:6],[3,6,2,4,1,1])
        self.assertEqual(h.summary()[6:9],[3,1,3])

    def test_remap(self):
        h = History("rotate2")
        self.assertEqual(h.recipients(0,0),[1,2])
        h.received(0,1,0)
        h.close()
        self.assertEqual(h.recipients(0,3),[7,2])

    def test_observed_only(self):
        for name in ("learn1","private","all","ring2","rolling4","rotate1"):
            c,m = cells(),history()
            c[1].add([A,D])
            c[2].add([B])
            r = Directed(name)
            sync(r,c,m)
            self.assertFalse(r.public)
            sync(r,c,m,14)
            self.assertEqual(r.public,{} if name=="private" else {0:95})
            r.history.close()
            self.assertEqual(sum(r.history.answers.values()),int(name!="private"))
            self.assertEqual(sum(r.history.attempts.values()),min(r.history.k,6))
            r.reset()
            self.assertFalse(r.public)
            self.assertEqual(sum(r.history.answers.values()),int(name!="private"))
