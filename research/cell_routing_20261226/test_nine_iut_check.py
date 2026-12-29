from fractions import Fraction as F
from pathlib import Path
import unittest

import nine_iut as ref
import nine_iut_check as alt
from test_nine_iut import rows


def record(m,n,p):
    return dict(mean=str(m),calls=str(n),
                payoff=[[str(x),str(y)] for x,y in p],
                joint=[[str(x),int(n),str(y)] for x,y in p])


class CheckReverse(unittest.TestCase):
    def test_hinges_empirical_and_joint(self):
        for cohort in alt.H:
            r = ref.Panel((cohort,"independent"))
            b = alt.Reverse(cohort,"independent")
            for i in range(9):
                group = {s:rows(s,i) for s in b.names}
                if i==8:
                    for s in group:
                        y = F(-alt.DOMAIN[s],800)
                        group[s] = {k:(y,F(7),((y,F(1)),)) for k in alt.WEIGHTS}
                r.add([ref.Data(s,group[s]) for s in r.splits])
                b.add({s:alt.point(s,{n:record(*p) for n,p in g.items()}) for s,g in group.items()})
            self.assertEqual(list(r.mom.items()),list(b.hinge_sums())[::-1])
            self.assertEqual(r.report(),b.report())

    def test_mass_rejected(self):
        a = {n:record(*p) for n,p in rows("iid",0).items()}
        a["e6"]["joint"][0][2] = "0"
        with self.assertRaises(ValueError):
            alt.point("iid",a)

    def test_sparse_tail(self):
        x = {F(0):94,F(2):3,F(5):2}
        self.assertEqual(alt.tail(x,100),(F(16,5),F(19,5)))

    def test_receipt(self):
        alt.publication(Path(__file__).resolve().parent)
        self.assertEqual(len(alt.indices()),18)
        self.assertEqual({v//16 for v in alt.indices()},set(range(16)))

    def test_tie(self):
        a = {n:record(F(0),F(1),[(F(0),F(1))]) for n in alt.WEIGHTS}
        r = alt.Reverse("iid","learned")
        r.add({"iid":alt.point("iid",a)})
        self.assertEqual(r.report()["above"],[False]*3)
