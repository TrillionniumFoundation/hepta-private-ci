"""Exact small-set checks and frozen private aggregate readback."""
from fractions import Fraction as F
from itertools import combinations,product
import json
import unittest

from . import group_bounds as group
from .aggregate import HERE,digest


def brute_ratio(rows,k):
    ratios = set()
    missing = False
    for sample in combinations(rows,len(rows)-k):
        a,b = map(sum,zip(*sample))
        if b:
            ratios.add(F(a,b))
        else:
            missing = True
    return dict(zero_denominator_possible=missing,
                defined=[str(min(ratios)),str(max(ratios))] if ratios else None)


class Bounds(unittest.TestCase):
    def test_fractional_extrema(self):
        terms = [(a,b) for b in range(3) for a in range(b+1)]
        for rows in product(terms,repeat=4):
            for k in range(len(rows)):
                self.assertEqual(group.ratios(rows,k),brute_ratio(rows,k))

    def test_sign_envelopes(self):
        n = 4
        for c in range(n+1):
            for w in range(n-c+1):
                metrics = dict(positive=[],negative=[],zero=[])
                for where in product(range(n),repeat=c+w):
                    net = [0]*n
                    for j,d in enumerate(where):
                        net[d] += 1 if j<c else -4
                    metrics["positive"].append(sum(z>0 for z in net))
                    metrics["negative"].append(sum(z<0 for z in net))
                    metrics["zero"].append(net.count(0))
                actual = {k:[min(v),max(v)] for k,v in metrics.items()}
                self.assertEqual(actual,group.coarse(n,c,w))

    def test_signed_ranges(self):
        for values in product((-4,0,1,3),repeat=5):
            report = group.sensitivity(values,range(5))
            first = None
            for k in range(5):
                scores = list(map(sum,combinations(values,5-k)))
                self.assertEqual(report["after_deletion"][str(k)],[min(scores),max(scores)])
                if first is None and min(scores)<=0:
                    first = k
            self.assertEqual(report["first_nonpositive"],first)

    def test_joint_witness_and_lower_bound(self):
        possibilities = ((0,0,0,0),(1,0,0,2),(1,1,0,1),(1,1,1,12),(1,1,1,1),(3,2,2,7))
        for rows in product(possibilities,repeat=4):
            first = None
            for count in range(4):
                for sample in combinations(rows,4-count):
                    p,c,m,a = map(sum,zip(*sample))
                    if p and a and 5*c>=4*p and 10*m>=a:
                        first = count
                        break
                if first is not None:
                    break
            metric = group.minimum_for_point(rows)
            if metric["impossible"]:
                self.assertIsNone(first)
            if metric["exact"] is not None:
                self.assertEqual(metric["exact"],first)
            if first is not None:
                self.assertLessEqual(metric["necessary"],first)

    def test_marginal_optima_need_not_coincide(self):
        # The best precision and recall require different kept groups.
        rows = ((1,1,1,16),(2,1,1,1))
        high = group.ratios([(r[1],r[0]) for r in rows],1)["defined"][1]
        recall = group.ratios([(r[2],r[3]) for r in rows],1)["defined"][1]
        self.assertEqual((high,recall),("1","1"))
        self.assertIsNone(group.minimum_for_point(rows)["exact"])

    def test_invalid_inputs(self):
        self.assertRaises(ValueError,group.coarse,2,2,1)
        self.assertRaises(ValueError,group.sensitivity,(1,0),(2,))
        self.assertRaises(ValueError,group.ratios,[(1,0)],0)
        self.assertRaises(ValueError,group.net,((1,1,2,2),))
        self.assertRaises(ValueError,group.net,((1,False,0,2),))


class Aggregate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = HERE/"groups.json"
        cls.report = json.loads(path.read_bytes())
        cls.checksum = digest(path)
        cls.baseline = json.loads((HERE.parent/"screen.json").read_bytes())

    def test_record(self):
        d = self.report
        self.assertEqual(self.checksum,"4f0afb651f9972b579be117fbd0d8288121af9aa2920818a7eb51b4e4ecb14ad")
        for file,pin in d["pins"].items():
            self.assertEqual(digest(HERE/file),pin)
        self.assertEqual(d["original_passed"],self.baseline["passed"])
        self.assertTrue(d["identical_frozen_summary"])
        self.assertEqual(d["independent_new_groups"],0)
        for flag in ("authority","execution","reward"):
            self.assertIs(d[flag],False)
        for field in ("actual_cost","actual_effect","actual_net"):
            self.assertIsNone(d[field])

    def test_offers_and_directions(self):
        n = self.baseline["parts"]["assess"]["dialogues"]
        for name,d in self.report["policies"].items():
            b = self.baseline["policies"][name]["assessment"]
            proxy = d["proxy"]
            self.assertEqual(d["offers"],b["proposals"])
            self.assertEqual(d["matched_nonempty"],b["nonempty"])
            self.assertEqual(d["actual_nonempty"],b["actual_nonempty"])
            self.assertEqual(proxy["total"],b["net"])
            self.assertEqual(sum(proxy[k] for k in ("positive","negative","zero")),n)
            self.assertEqual(proxy["after_deletion"]["0"],[b["net"]]*2)
            for key,(l,h) in d["coarse_sign_limits"].items():
                self.assertTrue(l<=proxy[key]<=h)
            prec = d["precision"]["0"]["defined"]
            if b["proposals"]:
                self.assertEqual(prec,[str(F(b["correct"],b["proposals"]))]*2)
            else:
                self.assertIsNone(prec)
            recall = d["recall"]["0"]["defined"]
            self.assertEqual(recall,[str(F(b["nonempty"],b["actual_nonempty"]))]*2)

    def test_pair(self):
        policies = self.report["policies"]
        pair = self.report["paired_product_minus_linear"]
        self.assertEqual(pair["total"],policies["products"]["proxy"]["total"]-
                         policies["linear"]["proxy"]["total"])
        self.assertEqual(pair["positive"]+pair["negative"]+pair["zero"],policies["products"]["dialogues"])
