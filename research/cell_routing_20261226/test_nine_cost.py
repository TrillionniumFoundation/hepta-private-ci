from fractions import Fraction as Q
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from nine_cost import flow
from nine_cost_check import read,unpack,run,ratio
from nine_isolate import schedule


def diamond():
    u = SimpleNamespace(root="a",states={k:{"tick":j} for k,j in zip("abcd",[0,1,1,2])},
        actions={("e6",k):v for k,v in zip("abcd",(1,2,3,4))},
        edge_cache={("l","a",1):[(Q(1,4),"b",3),(Q(3,4),"c",5)],
                    ("l","b",2):[(Q(1),"d",6)],("l","c",3):[(Q(1),"d",7)]})
    t = {("e6",k):[j]*4 for k,j in zip("abcd",[1,2,4,8])}
    return u,t


class Tests(TestCase):
    root = Path(__file__).resolve().parent

    def test_flow(self):
        u,v = diamond()
        self.assertEqual(flow(u,"e6","l",v,3),[3.0]+[12.5]*4)

    def test_stop(self):
        u,v = diamond()
        u.actions["e6","b"] = 0
        self.assertEqual(flow(u,"e6","l",v,Q(11,4)),[2.75]+[10.5]*4)

    def test_no_mass_loss(self):
        u,v = diamond()
        u.edge_cache["l","a",1].pop()
        with self.assertRaisesRegex(ValueError,"mass"):
            flow(u,"e6","l",v,3)

    def test_wrong_moment(self):
        u,v = diamond()
        with self.assertRaisesRegex(ValueError,"expectation"):
            flow(u,"e6","l",v,4)

    def test_coordinates(self):
        d,b,c = read(self.root)
        d["rows"][0]["totals"][1][2] = "e6"
        with self.assertRaisesRegex(ValueError,"coordinate"):
            unpack(d,b,c)

    def test_order(self):
        d,b,c = read(self.root)
        d["rows"][0]["reverse"] = True
        with self.assertRaisesRegex(ValueError,"order"):
            unpack(d,b,c)

    def test_coverage(self):
        d,b,c = read(self.root)
        d["rows"] = d["rows"][:-1]
        with self.assertRaises(ValueError):
            unpack(d,b,c)

    def test_jitter_must_not_change_calls(self):
        d,b,c = read(self.root)
        d["rows"][0]["totals"][2][3] -= 0.25
        with self.assertRaisesRegex(ValueError,"calls"):
            unpack(d,b,c)

    def test_cost(self):
        # Fewer calls do not guarantee less time.
        x = ratio([10]+[20]*4,[5]+[25]*4)
        self.assertEqual(x["break_even"],2)
        self.assertTrue(all(a["per_call"]==2.5 and a["total"]==1.25
                            for a in x["cost"].values()))

    def test_panel(self):
        x = run(self.root)
        self.assertEqual(x["pmfs_checked"],147456)
        self.assertEqual(x["forwards"],543846)
        self.assertEqual(x["panels"]["both"]["pooled"]["enumerated"]["totals"]["e6"][0],276108)

    def test_schedule(self):
        a,b = schedule(0),schedule(1)
        self.assertEqual(a,a[::-1])
        self.assertTrue(all(x!=y for x,y in zip(a,b,strict=True)))
        self.assertEqual(a,b[2:]+b[:2])
