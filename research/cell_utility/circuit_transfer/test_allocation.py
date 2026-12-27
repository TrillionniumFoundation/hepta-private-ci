from itertools import combinations,product
from fractions import Fraction as Q
from pathlib import Path
import os
import json
import unittest
import allocation as a


def det(m):
    (u,v,w),(d,e,f),(g,h,i) = m
    return u*(e*i-f*h)-v*(d*i-g*f)+w*(d*h-e*g)


def intersect(b):
    # Independent 3D polyhedron enumeration via Cramer's rule.
    possible = []
    for ids in combinations(range(1,7),3):
        matrix = [[int(bool(k&bit)) for bit in a.BITS] for k in ids]
        t = det(matrix)
        if not t:
            continue
        x = []
        for col in range(3):
            new = [row.copy() for row in matrix]
            for row,k in zip(new,ids):
                row[col] = b[k]
            x.append(Q(det(new),t))
        if all(a.amount(x,c)>=b[c] for c in range(1,7)):
            possible.append(sum(x))
    return min(possible)


def outcomes(total):
    for i in range(total+1):
        for j in range(total-i+1):
            yield i,j,total-i-j


def discrete(b,limit):
    def value(x):
        return min([Q(1)]+[Q(a.amount(x,c),b[c]) for c in range(1,7) if b[c]])
    return max(map(value,outcomes(limit)))


def paths(n,left):
    if n==3 and left==0:
        return 1
    joins = (3-n)*paths(n+1,left) if n<3 else 0
    exits = n*paths(n-1,left-1) if n and left else 0
    return joins+exits


class Allocation(unittest.TestCase):
    def test_small_games(self):
        for vals in product(range(3),repeat=6):
            b = (0,*vals,0)
            need,_ = a.price(b)
            self.assertEqual(need,intersect(b))
            self.assertEqual(a.price(b,True)[0],a.ceil(need))
            for top in range(4):
                q,z,_ = a.cover(b,top,True)
                self.assertEqual(q,discrete(b,top))
                self.assertEqual(sum(z),top)

    def test_ledger(self):
        r = json.loads((a.ROOT/"allocation.json").read_bytes())["rows"]
        self.assertEqual(len(r),8)
        for key,row in r.items():
            v = row["v"]
            self.assertEqual(row,a.assess(v))
            b = list(map(lambda k:max(0,k),v))
            self.assertEqual(a.price(b)[0],intersect(b))
            for j,item in enumerate(row["levels"]):
                frac = Q(item["fraction"])
                self.assertEqual(item["integer_graph"][-1],paths(0,j))
                self.assertEqual(item["rational_graph"][-1],item["integer_graph"][-1])
                self.assertLessEqual(Q(item["whole_fraction"]),frac)
                if item["budget"]<=50:
                    self.assertEqual(Q(item["whole_fraction"]),discrete(b,item["budget"]))
        self.assertEqual(r["t/guarded"]["levels"][1]["fraction"],"7/20")
        self.assertEqual(r["t/guarded"]["levels"][1]["whole_fraction"],"1/3")

    def test_budget(self):
        v = [0,4,5,2,1,-2,6,8]
        limits = a.floors(v)
        st = (0,0,a.ZERO)
        _,x,_ = a.cover([max(0,n) for n in v],8)
        st = a.advance(st,1,True,x,limits)
        self.assertEqual(st,a.advance(st,1,True,x,limits))
        with self.assertRaises(ValueError):
            a.advance(st,1,False,x,limits)
        with self.assertRaises(ValueError):
            a.advance(st,3,True,x,limits)

    @unittest.skipUnless(os.getenv("CHAIN199"),"two anchored Chain records")
    def test_paired(self):
        self.assertEqual(a.results(Path(os.environ["CHAIN199"])),
                         json.loads((a.ROOT/"allocation.json").read_bytes()))
