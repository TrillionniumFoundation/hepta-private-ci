from fractions import Fraction as Q
from itertools import product
from math import factorial
import unittest

from nine_iut import (ARMS, Data, Panel, EPS, K, LOW, RATE, LIMIT, LAWS, SPLITS, KEYS,
                      panels, update, finish, lower_log, floor, ceil)
from nine_route import Surface, direct, crosscheck, DEN


def lottery(s, j, i):
    # Probe both sides of quantization boundaries including negative losses.
    top = LIMIT[s]
    losses = (Q(LOW+j), Q(946)+(i-2)*EPS, Q(top)-EPS*j)
    w = (Q(j+1,13), Q(1,3), Q(2,3)-Q(j+1,13))
    atoms = tuple((-x/RATE,y) for x,y in zip(losses,w,strict=True))
    return sum(x*y for x,y in atoms),Q(6-j),atoms


def rows(s, i):
    return {name:lottery(s,j,i) for j,name in enumerate(ARMS)}


def certain(gain,n):
    return Q(gain),Q(n),((Q(gain),Q(1)),)


class Tests(unittest.TestCase):
    def test_exact_quadratic_tail(self):
        for key in (KEYS[0],KEYS[2],KEYS[4]):
            p = Panel(key)
            blocks = [[Data(s,rows(s,i)) for s in p.splits] for i in range(5)]
            for block in blocks:
                p.add(block)
            count = 0
            for k,a,b in p.mom.items():
                self.assertEqual(k,LOW+count)
                count += 1
                def raw(r):
                    v = sum(w*max(0,z-k) for z,w in r.positive.items())
                    return k*K + 20*v + r.offset(p.eta)
                t = [sum(raw(r) for r in block) for block in blocks]
                self.assertEqual((a,b),(sum(t),sum(x*x for x in t)))
                self.assertLessEqual(max(map(abs,t)),p.bound(k))
            self.assertEqual(count,max(p.limits)-LOW+1)
            self.assertEqual(p.report()["pairs"],5)

    def test_direction_of_coarsening(self):
        for split,i in product(SPLITS,range(6)):
            pts = rows(split,i)
            r = Data(split,pts)
            p = Panel((split,LAWS[0]))
            def hinge(name,t):
                return sum(w*max(0,-RATE*u-t) for u,w in pts[name][2])
            for k in [LOW,-1,0,896,941,946,947,LIMIT[split]]:
                z = sum(w*max(0,x-k) for x,w in r.positive.items())
                self.assertLessEqual(Q(z,K),hinge("e6",k-EPS))
                q = sum(hinge(a,p.eta+EPS)*v for a,v in zip(ARMS[1:],(5,11)))/DEN
                self.assertLessEqual(p.eta+EPS+20*q,-Q(r.offset(p.eta),K)-EPS)

    def test_reconstruct_empirical(self):
        s = panels()
        for i in range(5):
            update(s,{u:{law:rows(u,i) for law in LAWS} for u in SPLITS})
        for key,p in s.items():
            values = {a:[rows(u,i)[a] for i in range(5) for u in p.splits] for a in ARMS}
            v = Surface(values)
            crosscheck(v.point(ARMS[1],ARMS[2],11),direct(values[ARMS[1]],values[ARMS[2]],11))
            gains = v.gain(ARMS[1],ARMS[2],11)
            for (l,h),(x,y) in zip(p.empirical.report(),gains,strict=True):
                self.assertLessEqual(l,Q(y)*10**18)
                self.assertGreaterEqual(h,Q(x)*10**18)
                self.assertLessEqual(h-l,2)

    def test_joint_null_and_alternatives(self):
        for gain,n,want in [(0,7,False),(1,7,False),(0,1,False),(1,1,True)]:
            arm = certain(gain,n)
            r = {ARMS[0]:certain(0,7),ARMS[1]:arm,ARMS[2]:arm}
            state = panels()
            pair = {s:{law:r for law in LAWS} for s in SPLITS}
            if want:
                # A fixed high candidate threshold is intentionally conservative.
                # Place the parent strictly above the fixed threshold as well.
                r[ARMS[0]] = certain(Q(-3,2),7)
            for i in range(1024 if want else 20):
                update(state,pair)
            self.assertEqual(finish(state)["joint"],want)
        out = {u:{l:{a:certain(Q(-3,2),7) if a==ARMS[0] else certain(1,1)
                  for a in ARMS} for l in LAWS} for u in SPLITS}
        out["ood"]["independent"][ARMS[0]] = certain(1,1)
        state = panels()
        for i in range(600):
            update(state,out)
        self.assertFalse(finish(state)["joint"])

    def test_integer_and_log_edges(self):
        self.assertEqual((floor(Q(-1,3)),ceil(Q(-1,3))),(-1,0))
        self.assertGreater(sum(Q(10,9)**k/factorial(k) for k in range(6)),3)
        self.assertGreater(sum(Q(5)**k/factorial(k) for k in range(8)),100)
        self.assertEqual(lower_log(-12,144,12),-Q(10,9))
        self.assertEqual(lower_log(12,144,12),Q(2,9))

    def test_reject_incomplete(self):
        with self.assertRaises(ValueError):
            Data("iid",{})
        with self.assertRaises(ValueError):
            Data("iid",{name:certain(-2,1) for name in ARMS})
        with self.assertRaises(ValueError):
            Panel(KEYS[4]).add([Data("iid",rows("iid",0))])


if __name__=="__main__":
    unittest.main()
