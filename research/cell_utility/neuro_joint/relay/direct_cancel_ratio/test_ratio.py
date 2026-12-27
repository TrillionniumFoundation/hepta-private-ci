from collections import Counter
from math import isqrt
from fractions import Fraction as F
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase
from .native import build,Trial
from .compare import greater,reference,resolve,FRAME,MAX


class Tests(TestCase):
    def test_walk(self):
        f = [0,1]
        for j in range(92):
            f.append(sum(f[-2:]))
        ok,steps = greater(f[91],f[92],f[92],f[93])
        self.assertTrue(ok and steps==91)
        self.assertFalse(greater(MAX,MAX,1,1)[0])
        self.assertFalse(greater(0,MAX,0,1)[0])
        gen = Random(2413)
        for i in range(2000):
            a,b,c,d = [gen.randint(1,MAX) for x in range(4)]
            self.assertEqual(greater(a,b,c,d)[0],a*d>c*b)

    def test_fallback(self):
        b = 2**32-1
        frame,expect,steps,direct = resolve((2,2,b,b//2,0,b-b//2,100,1,1,100))
        self.assertEqual(expect,(103,None))
        self.assertTrue(direct[0])
        b += 2
        self.assertIsNone(resolve((2,2,b,0,0,b,100,1,1,100))[0])

    def test_native(self):
        gen = Random(12513)
        with TemporaryDirectory() as d:
            fns,_,_ = build(Path(d))
            seen = Counter()
            def invoke(msg,room=16):
                expected,steps = reference(msg,room)
                seen[expected[0]] += 1
                for fn in fns.values():
                    Trial(msg,room).invoke(fn,expected)
                return expected,steps
            common = (2,2,4,1,0,3,8,1,1,8)
            msg = FRAME.pack(*common)
            self.assertEqual(invoke(msg)[0][0],1)
            self.assertEqual(invoke(FRAME.pack(1,2,2,1,0,1,2,1,1,2))[0][0],1)
            self.assertEqual(invoke(FRAME.pack(2,2,1346269,317811,0,1028458,933147,104005,104005,933147))[1],11)
            for i in range(40):
                invoke(msg[:i])
            invoke(msg+b"x")
            for room in (0,15,16,17,23,40):
                invoke(msg,room)
            for i,z in ((0,0),(0,9),(1,1),(1,4),(2,0),(3,5),(4,2),(5,1),(6,0),(7,2),(8,17),(9,9)):
                a = list(common)
                a[i] = z
                self.assertEqual(invoke(FRAME.pack(*a))[0][0],100)
            for r in (1,2,3,8):
                for k in (2,3):
                    for l in (1,100,32768,2**32-1):
                        limit = isqrt(MAX//(4*k*max(1,r-1)*l))
                        for b in (limit,limit+1):
                            state = (r,k,b,b//3,0,b-b//3,l,0,0,l)
                            status = invoke(FRAME.pack(*state))[0][0]
                            self.assertEqual(status==103,b>limit)
            for i in range(3200):
                r,k = gen.randint(1,8),gen.randint(2,3)
                b = gen.choice((1,65536,2**32-1,gen.randint(1,1000000)))
                l = gen.choice((1,100,2**32-1,gen.randint(1,10000)))
                u = gen.randint(0,b)
                n = 0 if k==2 else gen.randint(0,b-u)
                z = gen.randint(0,min(2*l,2**32-1))
                invoke(FRAME.pack(r,k,b,u,n,b-u-n,l,gen.randint(0,z),z,gen.randint(0,l)))
            self.assertEqual(set(seen),{0,1,100,102,103})
