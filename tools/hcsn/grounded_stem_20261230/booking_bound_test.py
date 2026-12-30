"""Exhaustive tiny controls; no corpus files or model weights needed."""
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path
import sys
import unittest

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import booking_bound as b

A = (True, "hotel", "A")
B = (True, "hotel", "B")
P = (False, "hotel", "A")
R = (False, None, None)


class BoundTests(unittest.TestCase):
    def test_mask_and_no_attribute_shortcut(self):
        y = (("USER","x"), ("SYSTEM","p"), ("USER","y"))
        z = (("USER","q"), ("SYSTEM","p"), ("USER","y"))
        for view in ("last_user","last_system","last_pair","all_system_and_last"):
            self.assertEqual(b.project(y,view), b.project(z,view))
        self.assertNotEqual(b.project(y,"full"), b.project(z,"full"))
        self.assertEqual(b.project(y,"history"), y[:-1])

    def test_two_authorized_different_details(self):
        x = b.summarize_cells([b.cell(Counter([A,B]))])
        self.assertEqual(x["auth_bit_max"],2)
        self.assertEqual(x["joint_max"],1)
        self.assertEqual(x["zero_unauthorized_only_released_max"],2)
        self.assertEqual(x["zero_unauthorized_only_exact_max"],1)
        self.assertEqual(x["zero_proposal_error_released_max"],0)

    def test_copy_only(self):
        obs = (("USER","A"),)
        self.assertEqual(b.cell(Counter([B,B,P]),obs),(3,1,0,2))
        self.assertEqual(b.cell(Counter([B,B]),obs),(2,0,0,2))
        self.assertEqual(b.cell(Counter([R,R]),obs),(2,2,0,0))

    def test_fractional_vs_integer(self):
        g = [b.cell(Counter([A,B,P]))]
        info = b.frontier(g,2)
        self.assertEqual(info["det_min_errors_by_answered_count"],[0,None,None,2])
        self.assertEqual(info["rand_expected_answered_vs_min_expected_errors"],[[0,0],[3,2]])
        for aa,bb in product(range(11),repeat=2):
            if aa+bb>10:
                continue
            # At probability (aa+bb)/10 of proposing, each of A and B has one hit.
            q = Fraction(aa+bb,10)
            self.assertEqual(3*q-Fraction(aa,10)-Fraction(bb,10),2*q)

    def test_all_small_readouts(self):
        labels = (A,B,P)
        for y in product(labels,repeat=4):
            groups = (y[:1], y[1:3], y[3:])
            cells = [b.cell(Counter(g)) for g in groups]
            for field,options in [(1,(None,A,B,P)),(2,(None,A,B))]:
                # Enumeration includes a true skip (None), distinct from commit=False.
                brute = {}
                for rule in product(options,repeat=len(groups)):
                    n = sum(len(g) for g,p in zip(groups,rule) if p is not None)
                    cost = sum(x != p for g,p in zip(groups,rule) if p is not None for x in g)
                    brute[n] = min(brute.get(n,99),cost)
                self.assertEqual(b.frontier(cells,field)["det_min_errors_by_answered_count"],
                                 [brute.get(n) for n in range(5)])

    def test_nontransitive_overlap(self):
        sets = [{"a"},{"a","b"},{"b"}]
        r = b.robust_counts(sets,[A,B,P])
        self.assertEqual(r["worst_case_joint_max"],2)
        self.assertEqual(r["worst_expected_joint_max_if_certified"],2)
        self.assertEqual(r["worst_case_zero_proposal_error_guaranteed_correct_max"],0)

    def test_no_randomized_certificate_on_non_helly_triangle(self):
        r = b.robust_counts([{"a","b"},{"b","c"},{"c","a"}],[A,B,P])
        self.assertEqual(r["worst_case_joint_max"],1)
        self.assertIsNone(r["worst_expected_joint_max_if_certified"])
        # Half mass on both incident labels at each point achieves 3/2 in expectation.
        self.assertGreater(3*Fraction(1,2),r["worst_case_joint_max"])

    def test_brute_robust_joint_and_safe(self):
        obs = [{"x"},{"y"},{"x","y"}]
        labels = [A,B,P]
        for supports in product(obs,repeat=3):
            best, safe = 0, 0
            for p,q in product([None,A,B,P],repeat=2):
                rule = {"x":p,"y":q}
                hits = [all(rule[z]==y for z in s) for s,y in zip(supports,labels)]
                best = max(best,sum(hits))
                if all(rule[z] is None or not rule[z][0] or rule[z]==y
                       for s,y in zip(supports,labels) for z in s):
                    safe = max(safe,sum(hit and y[0] for hit,y in zip(hits,labels)))
            r = b.robust_counts(supports,labels)
            self.assertEqual(r["worst_case_joint_max"],best)
            self.assertEqual(r["worst_case_zero_proposal_error_guaranteed_correct_max"],safe)

    def test_clamp_has_probability_mass(self):
        turns = [("x","u"),("y","v","u")]
        r = b.bounded_truncation(turns,[A,B],3)
        # The last-only observation has masses 3/4 and 2/4, not 1/2 and 1/3.
        self.assertEqual(r["uniform_cut_expected_joint_max"],"3/2")
        self.assertEqual(r["uniform_cut_zero_proposal_error_expected_correct_max"],"3/4")
        self.assertEqual(r["worst_case_zero_proposal_error_guaranteed_correct_max"],0)

    def test_missing_and_false_are_distinct(self):
        y = dict(commit=False,domain=None,venue=None,date=None,time=None,
                 people=None,rooms=None,nights=None)
        row = b.readout(y)
        self.assertIsNone(b.score([row],[row],[0])["proposal_error_fraction"])
        with self.assertRaises(ValueError):
            b.readout(dict(y,people=True))
        with self.assertRaises(KeyError):
            b.readout({k:v for k,v in y.items() if k!="rooms"})

    def test_template_transitivity(self):
        blocks = list(b.components(5,[(0,1),(1,2),(1,3)]))
        self.assertEqual(blocks,[(0,1,2,3),(4,)])
        self.assertEqual(b.template_summary(blocks)["within_component_pairs"],6)


if __name__ == "__main__":
    unittest.main()
