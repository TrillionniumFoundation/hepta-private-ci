from itertools import combinations,product
from unittest import TestCase
from ..context.boundary import Clause
from ..scope.registry import MARK,Request
from .routing import FIRST,FULL,encode,decode,Directory,resolve,request,serve
from .population import counts,profile,enrolled


def bank(name):
    return Clause([Request(0,name+" ran","{} ran",name,"run",4,3)],{(MARK,"ran"):{"run"}})


class DirectoryTests(TestCase):
    def test_counts(self):
        for levels in product(range(3),repeat=5):
            hits = {i:(t,32*i) for i,t in enumerate(levels) if t}
            for w in range(1,6):
                actual = [0]*4
                for peers in combinations(range(1,5),w-1):
                    seen = {i:v for i,v in hits.items() if i==0 or i in peers}
                    k,n = enrolled(seen)
                    actual[0 if k==0 else 1 if k>=0 else 2 if n==0 else 3] += 1
                self.assertEqual(tuple(actual),counts(5,w,profile(hits,0,0)))
        with self.assertRaises(ValueError):
            counts(3,4,(1,True,1,0))

    def test_rotation(self):
        scope = {0:1,1:1,2:1}
        g = [bank("May"),bank("Red Lane"),bank("Red")]
        for mode in (FIRST,FULL):
            packets = [encode(mode,i,1,x) for i,x in enumerate(g)]
            d = Directory(mode,reversed(packets))
            self.assertEqual(d.peers(0,"Red Lane ran",scope),{1,2})
            self.assertEqual(d.peers(0,"Red ran",scope),{1,2} if mode==FIRST else {2})
            self.assertEqual(d.peers(0,"Red Lane ran",{0:1,2:1}),{2})
            self.assertEqual(d.peers(0,"Red Lane ran",{0:1}),set())
            with self.assertRaises(ValueError):
                d.peers(0,"not present",{0:1,1:2})
            updated = Directory(mode,[packets[0],encode(mode,1,2,bank("Stark")),packets[2]])
            self.assertEqual(updated.peers(0,"Red Lane ran",{0:1,1:2,2:1}),{2})
            for bad in (packets[0][:-1],packets[0]+b"z",b""):
                with self.assertRaises(ValueError):
                    decode(bad)
            with self.assertRaises(ValueError):
                Directory(mode,packets+packets)

    def test_accounts(self):
        local = {1:(2,bank("May")),2:(2,bank("May"))}
        q = [request(9,0,i,2,b"May ran") for i in local]
        a,b = [serve(k,local) for k in q]
        snapshot = {1:2,2:2}
        self.assertEqual(enrolled(resolve(9,0,snapshot,[b,a,b])),(-1,2))
        self.assertEqual(enrolled(resolve(9,0,{1:2},[a,a])),(32,1))
        changed = serve(request(9,0,1,2,b"June ran"),local)
        for invalid in ([a],[a,b,changed],[a[:-1],b]):
            with self.assertRaises(ValueError):
                resolve(9,0,snapshot,invalid)
        for snapshot in ({2:2},{1:2,2:1}):
            with self.assertRaises(ValueError):
                resolve(9,0,snapshot,[a,b])
        with self.assertRaises(ValueError):
            serve(request(9,0,2,1,b"May ran"),local)
