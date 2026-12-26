from random import Random
from unittest import TestCase
from . import core as c


class TestProof(TestCase):
    def test_wire(self):
        rng=Random(301)
        for p in c.LEVELS:
            half=1<<(p-1)
            q=tuple(rng.randint(-c.LIMIT,c.LIMIT) for _ in range(c.N))
            f=(-half,half,*[rng.randrange(1-half,half) for _ in range(c.N-2)])
            wire=c.encode(q,f,p)
            self.assertEqual(len(wire),c.size(p))
            n,x,y=c.decode(wire)
            self.assertEqual(n,p)
            self.assertEqual(x,tuple(v+c.LIMIT for v in q))
            self.assertEqual(y,(0,0,*[v+half for v in f[2:]]))
            if c.N*p%8:
                with self.assertRaises(ArithmeticError):
                    c.decode(wire[:-1]+bytes((wire[-1]|128,)))

    def test_boundary(self):
        h=[[4*int(i==j) for j in range(c.N)] for i in range(c.N)]
        b=[0]*c.N
        payload=c.context(h,b)
        def code(x,y):
            q=[0]*(c.N-1)+[x]
            f=[0]*(c.N-1)+[y]
            gap,norm=c.proof(h,b,q,f,12)
            status=c.status(c.local(payload,c.encode(q,f,12)))
            self.assertEqual(gap>0 and norm<4*gap**2,status==0)
            return status
        self.assertEqual(code(0,0),0)
        self.assertEqual(code(0,1023),0)
        self.assertEqual(code(0,1024),104)
        self.assertEqual(code(0,-1024),104)
        self.assertEqual(code(0,2048),102)
        self.assertEqual(code(1,-2047),104)
        self.assertEqual(code(-c.LIMIT,0),103)

    def test_general(self):
        h=[[5*int(i==j) for j in range(c.N)] for i in range(c.N)]
        b=[1]*c.N
        q=[round(c.Q/5)]*c.N
        for p in c.LEVELS:
            f=c.generate(h,b,q,p)
            self.assertEqual(c.status(c.local(c.context(h,b),c.encode(q,f,p))),0)
