from fractions import Fraction as F
from itertools import combinations
from random import Random
from unittest import TestCase
from .envelope import solve,clip,sweep


def points(vals):
    ordered = sorted(vals)
    return ordered+[(a+b)/2 for a,b in zip(ordered,ordered[1:])]+[ordered[0]-1,ordered[-1]+1]


def score(e,x,t):
    for y,lines in e:
        z = [m*x+n-(t if j else 0) for j,(m,n) in enumerate(lines)]
        if z.index(max(z))!=y:
            return False
    return True


def brute(episodes):
    lines = sorted({v for e in episodes for y,row in e for v in row})
    xs = {F(0),F(1)}|{F(b-n,m-a) for (a,b),(m,n) in combinations(lines,2) if a!=m}
    best = [0,0,0]
    possible = set()
    for x in points(xs):
        if x<0:
            continue
        for t in points({m*x+n for m,n in lines}):
            winners = {i for i,e in enumerate(episodes) if score(e,x,t)}
            possible.update(winners)
            for j,take in enumerate((True,x==1,t==0)):
                if take:
                    best[j] = max(best[j],len(winners))
    return [*best,len(possible)]


class Geometry(TestCase):
    def test_endpoints(self):
        iv = clip([(2,-1,False),(-4,2,False)])
        self.assertEqual(iv,(F(1,2),False,F(1,2),False))
        self.assertIsNone(clip([(2,-1,True),(-4,2,False)]))
        self.assertEqual(sweep([iv,iv,clip([(-2,1,True)])]),(2,F(1,2)))
        self.assertEqual(sweep([clip([(0,0,True)]),clip([(1,-4,True)])]),(1,F(5)))

    def test_arrangement(self):
        rand = Random(927)
        for _ in range(36):
            pair = lambda:(rand.randint(-2,2),rand.randint(-2,2))
            episodes = [[(rand.randrange(3),[(0,0),pair(),pair()]) for j in range(rand.randint(1,3))]
                        for i in range(4)]
            r = solve(episodes)
            vals = []
            for key in ("both","threshold","scale"):
                c,x,t = r[key]
                self.assertEqual(c,sum(score(e,x,t) for e in episodes))
                vals.append(c)
            self.assertEqual(vals+[r["individual"]],brute(episodes))

    def test_corner(self):
        e = [[(1,[(0,0),(0,-20),(1,-20)] )],[(0,[(0,0),(-1,0),(0,-20)])]]
        self.assertEqual(solve(e)["individual"],2)
        self.assertEqual(solve(e)["both"][0],1)
