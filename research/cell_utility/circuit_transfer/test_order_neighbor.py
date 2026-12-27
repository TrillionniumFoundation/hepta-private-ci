from itertools import product
import os
import unittest
import json
from pathlib import Path
import order_neighbor as p

R = json.loads(Path(__file__).with_name("order_neighbor.json").read_bytes())
ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]


def simulated(a,b):
    pair = []
    for baseline in (0,1):
        local = ("y",) if baseline else ("z",)
        v = dict(local=p.points(("y",),local,()))
        for k,x in enumerate((a,b)):
            offer = ("y",) if x==1 else ("z",) if x==-1 else ()
            v[k] = p.points(("y",),local,offer)
        pair.append(p.Example(False,False,v))
    return pair


class Neighbor(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(p.select((1,3),{1:0,3:-1}),"local")
        self.assertEqual(p.select((3,2),{3:2,2:2}),2)
        self.assertEqual(p.select((2,3),{3:2,2:1},{3}),2)
        self.assertEqual(p.select((2,),{2:-1},{2}),"local")
        self.assertEqual(p.select((),{}),"local")

    def test_rebuild(self):
        for values in product((-1,0,1),repeat=6):
            days = {i:((0,1),simulated(*values[2*i:2*i+2])) for i in range(3)}
            for j in (0,1,None):
                a = p.line(days,j)
                self.assertEqual(a,p.rebuild(days,j))
                self.assertEqual(a[0][0],"local")
                self.assertEqual(a[0][1],1 if j==0 else 0)
                self.assertEqual(a[1],p.line({i:days[i] for i in range(2)},j)[1])
                self.assertTrue(all(j not in row for row in a.values()))

    def test_hidden(self):
        days = {0:((0,1),simulated(0,1)),1:((0,1),simulated(-1,0)),
                2:((0,1),simulated(1,0))}
        old = p.line(days)
        self.assertEqual(old[2][1],"local")
        days[0] = ((0,1),simulated(0,-1))
        new = p.line(days)
        self.assertEqual([old[k][1] for k in days],[new[k][1] for k in days])
        self.assertNotEqual(old[1][0],new[1][0])

    def test_totals(self):
        self.assertFalse(R["live"])
        v = p.aggregate(R["folds"].values())
        self.assertEqual(v,R["totals"])
        self.assertEqual(v["summary"]["all"]["edge"],[756,121,106,68,9,11,125])
        self.assertEqual(v["summary"]["unseen"]["edge"],[213,3,0,0,0,0,0])
        self.assertEqual(v["worst"],[117,65])

    @unittest.skipUnless(all(ARGS),"public simulations")
    def test_raw(self):
        self.assertEqual(p.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
