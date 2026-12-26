from fractions import Fraction as F
from itertools import permutations,product
from unittest import TestCase
from ..direct_flight_obscured.tree import alternatives
from ..direct_flight_obscured.matrix import play,dot
from .integer import Matrix
from .tree import make,response
from .solve import solve,replay,size,packet,decode
from .run import strict,budget


def exhaustive(paid,code):
    returns = []
    # -1 is idle, 0 unpaired and 12/15 are unequal paired savings.
    for law in alternatives(4):
        net = count = mass = 0
        for order in permutations((-1,0,12,15)):
            for coin in product((0,1),repeat=6):
                state = index = 0
                mass += 1
                for y,persistent in zip(order,law,strict=True):
                    if y<0:
                        continue
                    opened = coin[index] and y>0
                    index += 2
                    if not opened:
                        if paid:
                            state = state*4+4
                        continue
                    action = 0
                    if (code>>state)&1:
                        success = persistent or coin[index-1]
                        net += y*success-11
                        count += 1
                        action = 1+success
                    state = (4 if paid else 3)*state+1+action
        returns.append((F(5*sum(law),8)-F(net,mass),F(net,mass),F(count,mass)))
    return tuple(zip(*returns,strict=True))


class TestUniform(TestCase):
    def test_all_orders(self):
        q = (4,3,2,27)
        for paid in (False,True):
            fitted = solve(q,paid)
            self.assertEqual(fitted["upper"],fitted["lower"])
            for code in (0,1,6,11,21,(1<<size(3,paid))-1):
                self.assertEqual(replay(q,paid,code),exhaustive(paid,code))
            if paid:
                self.assertLess(fitted["upper"],solve(q,False)["lower"])

    def test_all_policies(self):
        q = (3,2,2,28)
        for paid in (False,True):
            rows = [replay(q,paid,b)[0] for b in range(1<<size(2,paid))]
            sol = solve(q,paid)
            self.assertEqual(sol["upper"],play(rows)[0])
            self.assertEqual(sol["lower"],min(dot(r,sol["prior"]) for r in rows))
            for j in range(6):
                prior = tuple(F(i==j) for i in range(6))
                row,code = response(q,paid,make(q,paid),prior)
                self.assertEqual(row,replay(q,paid,code)[0])
                self.assertEqual(row[j],min(r[j] for r in rows))

    def test_polytope(self):
        lp = Matrix(4,3)
        rows = []
        for item in ((1,2,4,3),(0,4,1,3),(2,1,3,3),(1,2,4,3),(5,6,4,0),(2,0,5,1)):
            rows.append(tuple(F(x,3) for x in item))
            self.assertEqual(play(rows)[0],lp.offer(rows[-1])[0])

    def test_tiny(self):
        for paid in (True,False):
            self.assertEqual(solve((1,0,0,0),paid)["upper"],0)
            self.assertEqual(solve((1,1,1,12),paid)["lower"],F(5,12))
            tiny = packet(1,paid,1,1)
            self.assertEqual(decode(1,paid,1,tiny),(1,b"\x01"))
            for bad in (tiny[:-1],tiny+b"x",tiny[:-1]+b"\x03"):
                with self.assertRaises(ValueError):
                    decode(1,paid,1,bad)
            self.assertEqual(replay((3,2,2,28),paid,1)[2][-1],F(1,2) if paid else F(3,4))

    def test_cost(self):
        self.assertIsNone(strict(4,F(2),2))
        self.assertEqual(strict(4,F(3),1),3)
        self.assertEqual(strict(4,F(7,3),1),4)
        q = (1,1,1,15)
        costs = budget(q,False,solve(q,False),3,F(3))
        self.assertEqual((costs["cold_bank"],costs["changing"],costs["uses"]["bundled"]),(10,0,4))
