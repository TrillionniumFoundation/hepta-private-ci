"""Validate the archived aggregate against the originally published intervals."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import unittest

from nine_marginal import ARMS,PAIRS,tail,flags,verify


BASE = Path(__file__).resolve().parent
SUMMARY = BASE.parent/"wsp_continuation_20261226_29b5/nine_readout/NINE_RESULT_SUMMARY.public.json"


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = SUMMARY.read_bytes()
        if sha256(raw).hexdigest()!="e36c5b7c145af98c3fc700fd5fe940856f2d8275f0112aff72f13ecec0671b9c":
            raise ValueError("original report")
        cls.original = json.loads(raw)
        raw = (BASE/"nine_marginal.json").read_bytes()
        if sha256(raw).hexdigest()!="49b1549fb846de7caf4c423770d7e0d5bdd6f270521c74a59b0e0d84b2e5998f":
            raise ValueError("new report")
        cls.current = json.loads(raw)
        cls.panel = {(p["cohort"],p["law"]):p for p in cls.current["panels"]}

    def overlaps(self,integer,text):
        a,b = [Q(x,10**18) for x in integer]
        c,d = map(Q,text)
        self.assertLessEqual(max(a,c),min(b,d))
        self.assertLessEqual(b-a,Q(2,10**18))

    def test_all_published_pairs(self):
        n = 0
        for field in ("empirical_baseline_comparisons","empirical_selected_pair_comparisons"):
            for old in self.original[field]:
                v = self.panel[old["cohort"],old["law"]]
                j = PAIRS.index((old["candidate"],old["parent"]))
                new = v["trials"][j]
                for k,x in zip(("mean","risk","calls","J"),new["gains"],strict=True):
                    self.overlaps(x,old["improvement_intervals"][k])
                self.assertEqual(bool(new["positive"][3]),old["empirical_joint_pass"])
                n += 1
        self.assertEqual(n,78)

    def test_pooled_arms(self):
        self.assertEqual(len(self.original["all_pooled_arms"]),18)
        for old in self.original["all_pooled_arms"]:
            new = self.panel["pooled",old["law"]]["estimates"][old["label"]]
            for k,x in zip(("mean","risk","calls"),new,strict=True):
                self.overlaps(x,old[k])

    def test_trial_counts(self):
        self.assertEqual(len(self.panel),6)
        matrix = []
        for panel in self.panel.values():
            self.assertEqual(set(panel["estimates"]),set(ARMS))
            self.assertEqual(tuple(tuple(t["pair"]) for t in panel["trials"]),PAIRS)
            for t in panel["trials"]:
                n = 1024 if panel["cohort"]=="pooled" else 512
                self.assertEqual(list(map(sum,t["worlds"])),[n,n])
                self.assertEqual(t["unresolved"],[0]*4)
                yes,unknown = flags(t["gains"])
                self.assertFalse(any(unknown))
                self.assertEqual(yes+[yes[0] and yes[1]],t["positive"])
            matrix.append([t["positive"] for t in panel["trials"]])
        self.assertEqual(self.current["total"],[sum(t[k] for batch in matrix for t in batch)
                                                for k in range(4)])
        self.assertEqual(self.current["all_six"],
                         [sum(all(row[j][i] for row in matrix) for j in range(36)) for i in range(4)])
        self.assertEqual(self.current["all_six"],[1,10,0,1])
        self.assertEqual(self.current["total"],[31,98,25,31])

    def test_pooled_tail_vs_averaging(self):
        # Worst 5% has equal contributions in mass from the bad and zero atoms.
        case = [(None,None,((Q(-2),Q(1,20)),(Q(0),Q(19,20)))),
                (None,None,((Q(0),Q(1)),))]
        low,high = tail(case)
        self.assertLessEqual(low,1)
        self.assertGreaterEqual(high,1)
        self.assertLess(high-low,Q(1,10**25))
        # At 10% conditional probability, pooled risk is 2 and the
        # average of the two conditional tail means is still only 1.
        case[0] = (None,None,((Q(-2),Q(1,10)),(Q(0),Q(9,10))))
        low,high = tail(case)
        self.assertLessEqual(low,2)
        self.assertGreaterEqual(high,2)
        self.assertGreater(low,1)

    def test_point_mass_and_rejection(self):
        r = dict(payoff=[["1","1"]],mean="1",calls="1",joint=[["1",1,"1"]])
        v = verify(r)
        self.assertEqual(tail([v]),(-1,-1))
        for change in (dict(joint=[["1",1,"1/3"]]),dict(joint=[["1",1,"1/2"]]*2),
                       dict(payoff=[["0","1"]]),dict(mean="0"),dict(calls="2"),
                       dict(joint=[["1",True,"1"]])):
            with self.assertRaises(ValueError):
                verify({**r,**change})


if __name__=="__main__":
    unittest.main()
