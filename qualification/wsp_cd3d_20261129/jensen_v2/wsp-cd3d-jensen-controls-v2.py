"""Pure exact arithmetic controls for Jensen bound V2. No actual input read."""
import hashlib
import importlib.util
import math
import sys
import types
import unittest
from fractions import Fraction
from pathlib import Path

SOURCE = Path("/home/qq/.local/share/hepta-research/wsp-cd3d-jensen-bounds-v2.py")
raw = SOURCE.read_bytes()
if len(raw) != 15890 or hashlib.sha256(raw).hexdigest() != "738c44ad00ce4f858192ccf40a90675394d2c07a11c3d99677376d2cdee4b799":
    raise RuntimeError("complete pinned algorithm source differs")
module = types.ModuleType("jensen_bounds_v2")
module.__file__ = str(SOURCE)
sys.modules[module.__name__] = module
exec(compile(raw, str(SOURCE), "exec"), module.__dict__)
m = module

def independent_exp_reference(x):
    # Independent exact rational alternating enclosure, a different reduction
    # (64) and orders (119,120); no floating transcendental reference.
    z = x / 64
    term = Fraction(1)
    total = Fraction(1)
    lower = None
    for n in range(1, 121):
        term *= z / n
        total += term if n % 2 == 0 else -term
        if n == 119:
            lower = total
    return lower**64, total**64

class BoundControls(unittest.TestCase):
    def test_exact_norm_ceiling_witnesses(self):
        for numerator,denominator in [(0,1),(1,1),(2,1),(7,9),(1,1<<400)]:
            with self.subTest(numerator=numerator,denominator=denominator):
                c=m.blank_counts()
                r=m.norm_upper(numerator,denominator,c)
                self.assertGreaterEqual(r*r*denominator,numerator*m.NQ*m.NQ)
                if r:
                    self.assertLess((r-1)**2*denominator,numerator*m.NQ*m.NQ)
                self.assertEqual(c["exact_norm_upper_calls"],1)

    def test_exp_against_independent_exact_rational_enclosure(self):
        for x in [Fraction(0),Fraction(1,3),Fraction(1),Fraction(12),Fraction(24),Fraction(32)]:
            with self.subTest(x=str(x)):
                c=m.blank_counts()
                lo,hi=m.exp_negative_interval(x.numerator,x.denominator,c)
                lower,upper=independent_exp_reference(x)
                self.assertLessEqual(Fraction(lo,m.Q),lower)
                self.assertLessEqual(lower,upper)
                self.assertLessEqual(upper,Fraction(hi,m.Q))
                self.assertEqual(c["taylor_interval_terms"],64)
                self.assertEqual(c["outward_interval_squarings"],5)
                self.assertEqual(c["exponential_intervals"],1)

    def test_duplicate_gallery_has_exact_one_over_class_count(self):
        r=m.bound_gallery([[1.0,0.0]]*3,m.blank_counts())
        for row in r["classes"]:
            self.assertEqual(int(row["lower_denominator_units"]),3*m.Q)
            self.assertEqual(row["probability_upper"]["numerator"],"1")
            self.assertEqual(row["probability_upper"]["denominator"],"3")
            self.assertFalse(row["strictly_tighter_than_pairs"])

    def test_cancelling_group_is_strictly_stronger_than_pairwise(self):
        r=m.bound_gallery([[0.0,0.0],[1.0,0.0],[-1.0,0.0]],m.blank_counts())
        row=r["classes"][0]
        self.assertEqual(int(row["lower_denominator_units"]),3*m.Q)
        self.assertGreater(int(row["lower_denominator_units"]),int(row["pair_lower_denominator_units"]))
        self.assertEqual(row["best_witness"]["prefix_size"],2)
        self.assertEqual(row["best_witness"]["classes"],[1,2])
        self.assertEqual(row["best_witness"]["mean_norm_squared_numerator"],"0")
        self.assertEqual(row["best_witness"]["remaining_pair_lower_units"],"0")

    def test_two_opposite_vectors_preserve_pair_bound(self):
        c=m.blank_counts()
        r=m.bound_gallery([[1.0,0.0],[-1.0,0.0]],c)
        lo,_=m.exp_negative_interval(24,1,m.blank_counts())
        for row in r["classes"]:
            self.assertEqual(int(row["lower_denominator_units"]),m.Q+lo)
            self.assertEqual(row["lower_denominator_units"],row["pair_lower_denominator_units"])
        self.assertEqual(c["pair_witnesses"],1)
        self.assertEqual(c["prefix_witnesses"],2)
        self.assertEqual(c["exact_norm_upper_calls"],3)
        self.assertEqual(c["exponential_intervals"],3)

    def test_binary64_display_never_rounds_below_exact_upper(self):
        for den in [m.Q+1,2*m.Q,3*m.Q,72*m.Q]:
            r=m.probability_upper(den)
            exact=Fraction(int(r["numerator"]),int(r["denominator"]))
            self.assertGreaterEqual(Fraction.from_float(r["binary64_display_rounded_up"]),exact)
            self.assertEqual(exact,Fraction(m.Q,den))

    def test_gallery_dyadics_are_exact_original_words(self):
        g=[[0.1,-0.0],[-0.25,1.0]]
        rows,e=m.dyadic_rows(g)
        for original,integer in zip(g,rows):
            for a,b in zip(original,integer):
                self.assertEqual(Fraction.from_float(a),Fraction(b,1<<e))

    def test_no_bound_weaker_and_all_prefixes_counted(self):
        c=m.blank_counts()
        r=m.bound_gallery([[0.0,0.0],[0.25,0.5],[-0.5,0.25],[0.75,-0.25]],c)
        self.assertTrue(r["summary"]["no_bound_weaker_than_pairwise"])
        self.assertTrue(r["summary"]["all_bounds_positive_and_at_most_one"])
        self.assertEqual(c["pair_witnesses"],6)
        self.assertEqual(c["prefix_witnesses"],12)
        self.assertEqual(c["class_bounds"],4)
        self.assertEqual(c["exponential_intervals"],18)
        self.assertEqual(c["taylor_interval_terms"],18*64)
        for key in ("basis_files_read","array_decodes","gallery_matrix_products","label_array_decodes","held_array_decodes","model_forwards","gradient_steps","model_fits","checkpoint_mutations"):
            self.assertEqual(c[key],0)

    def test_malformed_gallery_is_refused(self):
        cases=[[[float("nan")],[0.0]], [[3.0],[0.0]], [[0.0],[0.0,1.0]],
               [[0],[1]], [[2.0**-300],[0.0]]]
        for case in cases:
            with self.subTest(case=str(case)), self.assertRaises(ValueError):
                m.dyadic_rows(case)

    def test_exponential_profile_endpoints_and_refusals(self):
        c=m.blank_counts()
        self.assertEqual(m.exp_negative_interval(0,1,c),(m.Q,m.Q))
        for a,b in [(-1,1),(1,0),(33,1),(32*m.NQ+1,m.NQ)]:
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):
                m.exp_negative_interval(a,b,m.blank_counts())

if __name__=="__main__":
    unittest.main()
