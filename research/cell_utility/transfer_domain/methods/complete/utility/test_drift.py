"""Local endpoint checks with synthetic values and the aggregate receipt only."""
from fractions import Fraction as F
from itertools import combinations, product
import json
from types import SimpleNamespace
import unittest

from .aggregate import HERE,digest
from . import drift_bounds as study


def points(n,r,mode):
    if mode=="concentrated":
        for i in range(n):
            yield [1-r+int(i==j)*r*n for j in range(n)]
    else:
        for mid in (range(n) if n%2 else (None,)):
            for high in combinations((i for i in range(n) if i!=mid),n//2):
                yield [1 if j==mid else 1+r if j in high else 1-r for j in range(n)]


class Checks(unittest.TestCase):
    def test_independent_endpoint_certificates(self):
        for n in (2,3,4):
            for terms in product(((0,0),(0,2),(1,1)),repeat=n):
                for mode in study.MODES:
                    for r in (F(1),F(1,2)):
                        vals,ratios = [],[]
                        dead = False
                        for weight in points(n,r,mode):
                            a,b = (sum(v*w for v,w in zip(column,weight)) for column in zip(*terms))
                            vals.append(a)
                            if b:
                                ratios.append(a/b)
                            else:
                                dead = True
                        item = SimpleNamespace(zero_possible=dead,
                                defined=(min(ratios),max(ratios)) if ratios else None)
                        study.verify_ratio(terms,mode,r,item)
                        self.assertEqual(study.direct([a for a,b in terms],mode,r),(min(vals),max(vals)))

    def test_zero_mass_does_not_certify_a_ratio(self):
        pairs = [(1,1),(0,0),(0,0)]
        wrong = SimpleNamespace(zero_possible=True,defined=(F(0),F(1)))
        for mode in study.MODES:
            self.assertRaises(ValueError,study.verify_ratio,pairs,mode,F(1),wrong)


def covers(w,r):
    if w["end"] is None:
        return False
    return r<F(w["end"]) or (w["included"] and r==F(w["end"]))


class Receipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads((HERE/"drift.json").read_bytes())

    def test_bound_inputs_and_no_action(self):
        receipt = self.raw
        self.assertEqual(receipt["generic_engine"],study.ENGINE)
        self.assertTrue(receipt["frozen_aggregates_reproduced"])
        for path,expected in receipt["pins"].items():
            self.assertEqual(digest(HERE/path),expected,path)
        self.assertEqual(receipt["new_independent_groups"],0)
        for key in ("execution","statistical_authority","reward"):
            self.assertIs(receipt[key],False)
        for key in ("benefit","cost","net_benefit"):
            self.assertIsNone(receipt[key])

    def check_signed(self,item,total):
        self.assertEqual(item["total"],total)
        self.assertEqual(sum(item[k] for k in ("negative","zero","positive")),977)
        for r in study.GRID:
            spans = []
            for mode in study.MODES:
                w = item[mode]
                lo,hi = map(F,w["limits"][str(r)])
                spans.append((lo,hi))
                self.assertLessEqual(lo,total)
                self.assertLessEqual(total,hi)
                self.assertEqual(covers(w["strict_positive"],r),lo>0)
                self.assertEqual(covers(w["strict_negative"],r),hi<0)
            self.assertLessEqual(spans[1][0],spans[0][0])
            self.assertLessEqual(spans[0][1],spans[1][1])
            self.assertEqual(sum(spans[0]),2*total)
            self.assertEqual(spans[1],tuple((1-r)*total+r*977*item[k] for k in ("least","greatest")))

    def test_all_arms_against_old_summaries(self):
        for stage in ("screen","expand","repair"):
            saved = json.loads((HERE.parent/(stage+".json")).read_bytes())["policies"]
            arms = self.raw["policies"][stage]
            self.assertEqual(set(arms),set(saved))
            for name,arm in arms.items():
                old = saved[name]["assessment"]
                self.assertEqual(arm["groups"],977)
                self.check_signed(arm["net"],old["net"])
                for r in study.GRID:
                    ok = dict.fromkeys(study.MODES,True)
                    for measure,num,den,cut in (("precision","correct","proposals",F(4,5)),
                                                ("recall","nonempty","actual_nonempty",F(1,10))):
                        base = F(old[num],old[den]) if old[den] else None
                        spans = []
                        for mode in study.MODES:
                            observation = arm[mode]["ratios"][str(r)][measure]
                            val = observation["bounds"]
                            if base is None:
                                self.assertIsNone(val)
                                self.assertTrue(observation["possible_undefined"])
                            else:
                                lo,hi = map(F,val)
                                spans.append((lo,hi))
                                self.assertTrue(0<=lo<=base<=hi<=1)
                                if not r:
                                    self.assertEqual(lo,hi)
                            passes = not observation["possible_undefined"] and F(val[0])>=cut
                            self.assertEqual(passes,covers(arm[mode][measure+"_at_least"],r))
                            ok[mode] &= passes
                        if spans:
                            self.assertLessEqual(spans[1][0],spans[0][0])
                            self.assertLessEqual(spans[0][1],spans[1][1])
                    for mode in study.MODES:
                        self.assertEqual(ok[mode],covers(arm[mode]["point_both"],r))
                        if not r:
                            self.assertEqual(old["point"],ok[mode])

    def test_common_paired_signs(self):
        for name,total in (("repair_minus_screen",44),("expand_minus_screen",-45),
                           ("repair_minus_expand",89)):
            self.check_signed(self.raw["paired"][name],total)
