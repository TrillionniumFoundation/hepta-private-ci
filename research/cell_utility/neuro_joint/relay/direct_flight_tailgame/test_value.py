from fractions import Fraction as F
from itertools import product
from unittest import TestCase
from ..direct_flight_obscured.matrix import play,dot
from ..direct_flight_uniform.tree import make
from ..direct_flight_uniform.solve import mix
from ..direct_flight_jointfloor.game import WEIGHTS
from .solver import OFFSET,cost,best,solve,pair
from .feedback import blind_equivalent,diagnostics


def branches():
    for choices in product((0,1),repeat=6):
        drop = 2+sum(z<<i for z,i in zip(choices[:2],(5,6),strict=True))
        take = 13+sum(z<<i for z,i in zip(choices[2:],(8,9,11,12),strict=True))
        yield drop,take


class TestValue(TestCase):
    def test_exhaustive(self):
        profiles = ((5,3,3,39,75),(6,4,3,44,99))
        options = list(branches())
        rows = [cost(profiles,b) for b in options]
        result = solve(profiles,True)
        self.assertEqual(OFFSET-play(rows)[0],result["lower"])
        self.assertEqual(result["lower"],result["upper"])
        trees = [make(q[:4],False) for q in profiles]
        for prices_ in (result["law"],(F(1,len(rows[0])),)*len(rows[0])):
            oracle = best(profiles,trees,prices_)
            self.assertIn(oracle,options)
            self.assertEqual(min(dot(r,prices_) for r in rows),dot(cost(profiles,oracle),prices_))

    def test_reply_independence(self):
        q = (5,3,3,41,75)
        for codes in branches():
            chance,policies,weights = blind_equivalent(codes,WEIGHTS,3)
            a = mix(q[:4],False,codes,WEIGHTS)
            b = mix(q[:4],False,policies,weights)
            row = diagnostics(q,a,b,chance)
            self.assertEqual(a[2][0],row["synthetic_attempts"])
            self.assertEqual(a[1][0],row["synthetic_net"][0])
            self.assertEqual(row["more"]+row["fewer"]+row["equal"],10)

    def test_vertices(self):
        profiles = ((7,5,4,55,123),(8,4,3,44,109))
        blind = solve(profiles,False)
        adaptive = solve(profiles,True)
        vertices = [cost(profiles,pair(i,4)) for i in range(4)]
        self.assertEqual(OFFSET-play(vertices)[0],blind["lower"])
        self.assertGreaterEqual(adaptive["lower"],blind["lower"])
        self.assertEqual(blind["lower"],blind["upper"])

    def test_no_opportunity(self):
        q = (3,0,0,0,0)
        codes = pair(1,3)
        prob,policies,weights = blind_equivalent(codes,WEIGHTS,3)
        a = mix(q[:4],False,codes,WEIGHTS)
        b = mix(q[:4],False,policies,weights)
        self.assertEqual(diagnostics(q,a,b,prob)["real_joint"],0)
