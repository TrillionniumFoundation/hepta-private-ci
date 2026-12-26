from fractions import Fraction as Q
from unittest import TestCase
from . import report as p


class Prices(TestCase):
    def test_signed(self):
        G=p.G
        x=dict(before=[G,2*G],after=[3*G,4*G])
        price={"bad":-1,"good":2}
        self.assertEqual(p.lower(price,"bad","good",x),Q(4,64))
        self.assertEqual(p.lower(price,"good","bad",x),Q(-2,64))
        self.assertEqual(p.limits(x["after"],x["before"],Q(1,2)),-3*G//4)
        self.assertIsNone(p.limits(x["after"],[0,0],Q(1,2)))

    def test_fields(self):
        stats={k:[0,0] for k in p.FIELDS}
        stats.update(sent=[2*p.G]*2,active=[p.G]*2,after=[p.G]*2)
        detail=dict(added=stats,conditional=stats,eligible=[p.G]*2)
        raw={p.I:Q(-3),p.H:Q(4)}
        proof=dict(support_only=raw,profile=raw,lower=raw)
        row=p.entry(32,p.I,p.H,detail,proof,dict(tree="1",extra_choice="2"))
        data=dict(zip(p.COLUMNS,row,strict=True))
        self.assertEqual(data["lower"],p.G//16)
        self.assertEqual(data["cpu_high"],p.G//16)
        self.assertEqual(data["second_limit"],p.G)
        self.assertEqual(data["payload_high"],p.ceil(Q(290,64*48)))
        self.assertIsNone(data["bad_required"])

    def test_copy(self):
        case=p.counterexample()
        self.assertGreater(Q(case["fresh"]),0)
        self.assertLess(Q(case["all_copied"]),0)
