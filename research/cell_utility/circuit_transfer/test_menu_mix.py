from fractions import Fraction as F
from pathlib import Path
from copy import deepcopy
import json
import unittest
import os
import menu_mix as m


def cvar(losses):
    return min(t+20*sum(w*max(F(0),x-t) for x,w in losses) for t,_ in losses)


class Mix(unittest.TestCase):
    def test_routing(self):
        for count in range(257):
            self.assertEqual(sum(m.policy(i,count)=="B17" for i in range(256)),count)
        for x,y in [(-1,1),(256,1),(255,257),(1.0,128),(True,1),(2,-1)]:
            with self.assertRaises(ValueError):
                m.policy(x,y)

    def test_not_additive(self):
        a,b = [(0,F(1))],[(10,F(1))]
        mixed = [(0,F(1,2)),(10,F(1,2))]
        self.assertEqual(cvar(mixed),10)
        self.assertEqual((cvar(a)+cvar(b))/2,5)

    def test_common_eta(self):
        # Each has at least 95 percent mass at 1 and none below.
        for i in range(1,101):
            p = F(i,100)
            a = [(1,F(98,100)),(4,F(2,100))]
            b = [(1,F(97,100)),(7,F(3,100))]
            mixed = [(x,w*p) for x,w in a]+[(x,w*(1-p)) for x,w in b]
            self.assertEqual(cvar(mixed),p*cvar(a)+(1-p)*cvar(b))

    @unittest.skipUnless(os.getenv("WSP195"),"fixed upstream result")
    def test_pin(self):
        r = m.load(Path(os.environ["WSP195"]))
        out = m.audit(r)
        self.assertEqual(out,json.loads((m.HERE/"menu_mix.json").read_bytes()))
        self.assertTrue(out["fees"]["0"]["best"]["strict"])
        self.assertFalse(out["fees"]["1"]["best"]["strict"])
        for rate,item in out["fees"].items():
            fee = F(rate)
            j = item["best"]["count"]
            self.assertEqual(item["best"]["strict"],all(v>0 for v in m.safe_bound(r,F(j,256),fee)))
        c = out["fees"]["0"]["best"]["count"]
        cap = F(out["zero_fee_rule_limit"])
        self.assertEqual(min(m.safe_bound(r,F(c,256),cap)),0)
        self.assertGreater(min(m.safe_bound(r,F(c,256),cap-F(1,10**12))),0)
        bad = deepcopy(r)
        bad["B17"]["hinge"] += 1
        with self.assertRaises(ValueError):
            m.audit(bad)
