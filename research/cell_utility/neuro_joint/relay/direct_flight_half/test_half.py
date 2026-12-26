from itertools import product
from unittest import TestCase
from ..direct_flight_synergy.links import Request
from ..direct_flight_witness.price import Cell
from .codec import prefix,transfer,decode,unpack,pack,MARKER,SUPPORT
from .front import offers,relax
from .root import Router

Q = Request(36,0,0,1,120)
A = (0,3,60,300,1,35,80)
B = (3,1,3000,5600,1,60,90)
D = (0,1,60,180,1,100,150)
EDGES = {0:(0,1)}


def cells():
    return [Cell({(0,1):0}) for _ in range(8)]


def sync(c,service,t=1):
    service.sync(t,c,EDGES,[offers(k,EDGES) for k in c],False)


class Trial(TestCase):
    def test_payload(self):
        first = (0,0,0,1,0,1)
        last = (383,1,19,86398,65534,65535)
        for t in (first,last):
            self.assertEqual(unpack(pack(t)),t)
        for t in ((384,0,1,1,0,2),(0,1,1,2700,0,2),(0,0,1,83699,0,2),
                  (0,0,1,1,0,65536),(0,0,1,1,1,1)):
            with self.assertRaises(ValueError):
                pack(t)
        for a in ([],[first],[last,first]):
            for n in (0,1,2,3,4,384):
                prices = {k:65535-k for k in range(n)}
                _,_,size,_ = transfer(1,a,prices)
                self.assertEqual(size,(3+8*len(a)) if a else 0)
        raw = prefix([first,last])+SUPPORT.encode(1,0)
        for packet in (raw[:-1],raw+b" ",bytes([MARKER,128,0])+raw[19:],
                       raw[:11]+pack(first)+raw[19:]):
            with self.assertRaises(ValueError):
                decode(1,packet)
        with self.assertRaises(ValueError):
            decode(12,raw)

    def test_singleton_bound(self):
        # Brute force for the one-way projection on a reduced integer domain.
        def value(r,x):
            side,u,t,p,h = r
            a,b,c,d = x
            return p+d if side==a and u==b and (t>=c if side else t<=c) and p+d<h else -1
        meta = tuple(product(range(2),range(2),range(3)))
        rows = [(*k,p,h) for k in meta for h in range(1,6) for p in range(h)]
        tests = [(*k,p) for k in meta for p in range(5)]
        self.assertEqual(len({tuple(value(row,x) for x in tests) for row in rows}),len(rows))
        self.assertEqual((128*2*18*83698*(65535*65536//2)-1).bit_length(),60)

    def test_bounds(self):
        c = cells()
        c[1].add([A])
        c[2].add([B])
        def gap():
            return relax(Q,c[4],[(k.legs,k.direct) for k in c])
        self.assertEqual(gap(),(0,0,0))
        c[1].add([(*D[:-2],36,100)])
        self.assertEqual(gap(),(0,1,0))
        c[6].add([D])
        self.assertEqual(gap(),(0,1,1))
        c[2].add([D])
        self.assertEqual(gap(),(1,1,1))

    def test_root(self):
        c = cells()
        c[1].add([A,D])
        c[0].add([B])
        a,b = Router("one"),Router("equal")
        sync(c,a)
        sync(c,b)
        self.assertEqual(a.public,{0:95})
        self.assertFalse(b.public)
        self.assertEqual(a.sale(Q,1,Q.price),3)
        self.assertEqual(a.finish()["rewards"],[4000,4000]+[0]*6)
        self.assertEqual(a.counts["controls"],36)
        a.reset()
        self.assertFalse(a.public)
        self.assertFalse(a.cache)

    def test_ties(self):
        c = cells()
        for i in (1,2):
            c[i].add([A,D])
        c[3].add([B,D])
        a = Router("all")
        sync(c,a)
        self.assertEqual(a.owners,{0:10})
        self.assertEqual(a.counts["duplicates"],1)
        c[1].add([(*D[:-2],101,101)])
        c[0].add([A,B,D])
        sync(c,a,2)
        self.assertEqual(a.owners,{0:10})
        self.assertEqual(a.counts["updates"],1)
        self.assertEqual(a.sale(Q,1,Q.price),10)
        self.assertEqual(a.finish()["rewards"],[0,4000,0,4000]+[0]*4)
