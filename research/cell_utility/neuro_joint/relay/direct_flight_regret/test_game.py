from itertools import product
from fractions import Fraction as F
from unittest import TestCase
from .game import solve,saddle,mix,dot,partition,scenarios,UNIT
from .wire import frame,receive,agreed,announce,confirm


class Proof(TestCase):
    def test_saddle(self):
        loss = [(0,2),(1,0)]
        prior,q,v = saddle(loss)
        self.assertEqual(v,F(2,3))
        self.assertEqual(max(mix(loss,q)),v)
        self.assertEqual(min(dot(prior,x) for x in loss),v)

    def test_brute(self):
        # One initial decision, then skip, previously failed or previously accepted.
        deployments = [((1,3,2,15),(2,6,2,27)),((1,3,2,9),(2,6,2,24))]
        worlds = [w for tape in deployments for w in scenarios(tape,12)]
        for clock in (True,False):
            opt,prior,v,support,*_ = solve(partition(worlds,clock))
            gains = []
            for a,b,c,d in product((0,1),repeat=4):
                score = [0]*4
                for rows,z,m in worlds:
                    action = (d if z[0] else c) if a else b
                    increment = a*(z[0]*rows[0][3]-11)+action*(z[1]*rows[1][3]-11)
                    for i,weight in enumerate(m):
                        score[i] += increment*weight
                gains.append(score)
            self.assertEqual(tuple(map(max,zip(*gains))),opt)
            self.assertEqual(dot(prior,opt)-max(dot(prior,x) for x in gains),v)
            for w,r,g in support:
                self.assertIn(list(g),gains)
                self.assertEqual(receive(frame(r,clock,1),clock,1)[0],r)

    def test_reload(self):
        route = ((6,),(6,17))
        raw = frame(route,True,20)
        decoded,echo = receive(raw,True,20)
        self.assertEqual(decoded,route)
        confirm(20,echo)
        for j in range(len(raw)):
            with self.assertRaises(ValueError):
                receive(raw[:j],True,20)
        for wrong in (19,21,65536,0):
            with self.assertRaises(ValueError):
                receive(raw,True,wrong)
        with self.assertRaises(ValueError):
            receive(raw,False,20)
        for broken in (((6,),(6,11)),((6,),(6,12)),((6,17),),((6,),(6,))):
            with self.assertRaises(ValueError):
                frame(broken,True,1)
        for miss in (b"",b"\x14",b"\x00\x13"):
            with self.assertRaises(ValueError):
                confirm(20,miss)

    def test_choose(self):
        for n in range(1,5):
            for i in range(n):
                raw = announce(i,n)
                self.assertEqual(agreed(raw,raw,n),i)
                if n>1:
                    with self.assertRaises(ValueError):
                        agreed(raw,b"",n)
        with self.assertRaises(ValueError):
            agreed(b"\x03",b"\x03",3)
