from fractions import Fraction as F
from pathlib import Path
import unittest

import nine_single as ref
import nine_single_check as alt
from test_nine_iut import rows
from test_nine_iut_check import record


class SingleCheck(unittest.TestCase):
    def test_moments_and_hinges(self):
        for key in ref.new():
            r = ref.SinglePanel(key)
            b = alt.Verify(*key)
            for i in range(12):
                group = {s:{n:v for n,v in rows(s,i).items() if n in alt.ACTORS}
                         for s in b.names}
                if i==9:
                    for s in group:
                        y = F(-alt.DOMAIN[s],800)
                        group[s] = {k:(y,F(7),((y,F(1)),)) for k in alt.ACTORS}
                r.add([ref.Sample(s,group[s]) for s in r.splits])
                b.add({s:alt.point(s,{n:record(*p) for n,p in g.items()}) for s,g in group.items()})
            self.assertEqual(list(r.mom.items()),list(b.hinge_sums())[::-1])
            self.assertEqual(r.summary(),b.report())

    def test_common_denominator(self):
        for b in (1,2,5,11,2**101):
            for k in range(-30,31):
                xs = [k*b//30,b,b//3,-b//2]
                m = [sum(x**j for x in xs) for j in (1,2,3,4)]
                self.assertEqual(alt.linear(m,b),ref.fourth(m,b))

    def test_actors_and_cost(self):
        p = {k:record(0,2,[(0,1)]) for k in alt.ACTORS}
        with self.assertRaises(ValueError):
            alt.point("ood",dict(p,other=p["e6"]))
        p["e6"]["calls"] = "1"
        with self.assertRaises(ValueError):
            alt.point("ood",p)

    def test_binding(self):
        base = Path(ref.__file__).resolve().parent
        f = Path(alt.__file__).resolve().with_name("nine_single_receipt.json")
        alt.publication(base,f)
        probe = alt.indices()
        self.assertTrue({0,511}.issubset(probe))
        self.assertEqual(set(range(16)),{i//32 for i in probe})
        self.assertEqual(len(probe),18)
