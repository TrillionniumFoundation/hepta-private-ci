"""Author controls: exact tiny vectors and an all-pairs reference, no NPZ I/O."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kappa_domination as core

CALLS = []


def gram_of(vectors):
    return [[sum((x*y for x, y in zip(a, b)), F(0)) for b in vectors] for a in vectors]


def decode(record):
    return F(int(record["numerator_hex"], 16), int(record["denominator_hex"], 16))


def direct_minimum(lines, ell, left, right):
    all_lines = [(F(0), F(0))] + list(lines)
    points = {left, right}
    for i, (a, b) in enumerate(all_lines):
        for aa, bb in all_lines[i+1:]:
            if b != bb:
                crossing = (aa-a)/(b-bb)
                if left <= crossing <= right:
                    points.add(crossing)
    return min(max(a+b*u for a, b in all_lines)-ell[0]-ell[1]*u for u in points)


def value(vectors, w, columns, u, optimal):
    a0, a1, v = vectors
    a = [x+u*y for x, y in zip(a0, a1)]
    gvv = sum((x*x for x in v), F(0))
    q = sum((x*y for x, y in zip(a, v)), F(0))
    floor = [max([F(0)] + [x+y*u for x, y in lines]) for lines in columns]
    kappa = [max(h, -weight*q/gvv) if optimal and gvv else h
             for weight, h in zip(w, floor)]
    body = sum(((a[i]*w[j]+v[i]*kappa[j])**2
                for i in range(len(a)) for j in range(len(w))), F(0))
    c = sum((x*x for x in w), F(0))
    return body+c*(1/u-1)**2


class Controls(unittest.TestCase):
    def call(self, *args, **kwargs):
        trace = {}
        try:
            result = core.audit_domination(*args, trace=trace, **kwargs)
            CALLS.append({"test": self.id(), "trace": trace,
                          "dominated": result["all_energy_lines_dominated"],
                          "scope": result["scope"]})
            json.dumps(result, allow_nan=False)
            return result
        except BaseException:
            CALLS.append({"test": self.id(), "trace": trace})
            json.dumps(trace, allow_nan=False)
            raise

    def test_01_completion_of_square_and_nondyadic_line(self):
        vectors = [[F(-1), F(0)], [F(0), F(1)], [F(1), F(1)]]
        w, columns = [F(2), F(-1), F(0)], [[], [], []]
        result = self.call(gram_of(vectors), w, columns)
        self.assertEqual([tuple(map(decode, x)) for x in result["energy_lines_private"]],
                         [(F(1), F(-1)), (F(-1,2), F(1,2)), (F(0), F(0))])
        for u in (F(1,3), F(1,2), F(1)):
            a = [x+u*y for x, y in zip(vectors[0], vectors[1])]
            q, gvv = sum(x*y for x, y in zip(a, vectors[2])), F(2)
            for weight in w:
                ell = -weight*q/gvv
                optimum = max(F(0), ell)
                direct = lambda k: sum((x*weight+y*k)**2 for x, y in zip(a, vectors[2]))
                for k in (F(0), optimum, optimum+F(1,7), optimum+F(3)):
                    if k >= 0:
                        self.assertGreaterEqual(direct(k), direct(optimum))
        nondyadic = [[F(-1), F(0), F(0)], [F(0)]*3, [F(1)]*3]
        other = self.call(gram_of(nondyadic), [F(1)], [[]])
        self.assertEqual(decode(other["energy_lines_private"][0][0]), F(1,3))

    def test_02_interior_violation_missed_by_endpoint_only(self):
        g = gram_of([[F(-3,4)], [F(0)], [F(1)]])
        result = self.call(g, [F(1)], [[(F(0),F(1)),(F(1),F(-1))]])
        row = result["columns_private"][0]
        self.assertEqual(decode(row["minimum_slack"]), F(-1,4))
        self.assertEqual(decode(row["minimum_at"]), F(1,2))
        self.assertEqual(decode(row["positive_violation"]["strict_energy_improvement"]), F(1,16))
        self.assertFalse(result["all_energy_lines_dominated"])

    def test_03_boundary_negative_gets_strict_positive_witness(self):
        g = gram_of([[F(-1,5)], [F(0)], [F(1)]])
        result = self.call(g, [F(1)], [[(F(0),F(2))]])
        row = result["columns_private"][0]
        self.assertEqual(decode(row["minimum_at"]), F(0))
        witness = row["positive_violation"]
        u = decode(witness["u"])
        self.assertTrue(0 < u <= 1)
        self.assertLess(decode(witness["slack"]), F(0))
        self.assertEqual(decode(witness["floor"]), 2*u)

    def test_04_zero_v_and_invalid_psd_cross(self):
        g = gram_of([[F(2)], [F(3)], [F(0)]])
        result = self.call(g, [F(-1)], [[(F(5),F(-2))]])
        self.assertTrue(result["gvv_zero_energy_independent"])
        self.assertIsNone(result["all_energy_lines_dominated"])
        self.assertTrue(result["minimal_selector_is_joint_optimal_on_domain"])
        self.assertEqual(result["work"]["hulls_attempted"], 0)
        g[0][2] = g[2][0] = F(1)
        with self.assertRaises(ValueError):
            self.call(g, [F(1)], [[]])

    def test_05_old_selector_nonconvex_full_value_strongly_convex(self):
        vectors, w = [[F(-1)], [F(-4)], [F(1)]], [F(1)]
        columns = [[(F(-6), F(12))]]
        result = self.call(gram_of(vectors), w, columns)
        self.assertFalse(result["all_energy_lines_dominated"])
        self.assertEqual(tuple(map(decode,result["energy_lines_private"][0])), (F(1),F(4)))
        u = F(1,2)
        left_body_derivative = 2*(-1-4*u)*(-4)
        right_body_derivative = 2*(-7+8*u)*8
        head_derivative = 2*(u-1)/u**3
        self.assertEqual((left_body_derivative+head_derivative,
                          right_body_derivative+head_derivative), (F(16), F(-56)))
        for j in range(1, 8):
            point = F(j,8)
            self.assertEqual(value(vectors,w,columns,point,True), (1/point-1)**2)
        for x, y, theta in ((F(1,5),F(4,5),F(1,3)), (F(4,5),F(1),F(2,7))):
            mid = theta*x+(1-theta)*y
            rhs = theta*value(vectors,w,columns,x,True)+(1-theta)*value(vectors,w,columns,y,True)
            self.assertLessEqual(value(vectors,w,columns,mid,True), rhs-theta*(1-theta)*(x-y)**2)

    def test_06_pair_intersection_oracle(self):
        rng = random.Random(971240)
        for case in range(24):
            vectors = [[F(rng.randint(-4,4),rng.randint(1,4)) for _ in range(3)] for _ in range(3)]
            if not any(vectors[2]):
                vectors[2][0] = F(1)
            w = [F(rng.randint(-3,3),rng.randint(1,3)) for _ in range(4)]
            if not any(w):
                w[0] = F(1)
            columns = [[(F(rng.randint(-5,5),rng.randint(1,3)),
                         F(rng.randint(-4,4),rng.randint(1,3))) for _ in range(8)] for _ in w]
            left, right = (F(0),F(1)) if case%2 else (F(1,5),F(4,5))
            result = self.call(gram_of(vectors),w,columns,left,right)
            for row, lines, ell in zip(result["columns_private"],columns,result["energy_lines_private"]):
                self.assertEqual(decode(row["minimum_slack"]),
                                 direct_minimum(lines,tuple(map(decode,ell)),left,right))
                for point in (left,(left+right)/2,right):
                    if point:
                        self.assertLessEqual(value(vectors,w,columns,point,True),
                                             value(vectors,w,columns,point,False))

    def test_07_repeated_slopes_ties_and_zero_column(self):
        g = gram_of([[F(0)],[F(0)],[F(1)]])
        lines = [(F(0),F(1)),(F(-1),F(1)),(F(1),F(-1)),(F(1,2),F(0))]
        result = self.call(g,[F(1),F(0)],[lines,lines])
        self.assertTrue(result["all_energy_lines_dominated"])
        self.assertEqual([decode(x["minimum_slack"]) for x in result["columns_private"]], [F(1,2)]*2)
        self.assertEqual(result["work"]["interior_hull_breakpoints"],2)

    def test_08_singleton_and_scope(self):
        g = gram_of([[F(-1)],[F(0)],[F(1)]])
        result = self.call(g,[F(1)],[[(F(0),F(2))]],F(1),F(1))
        self.assertTrue(result["all_energy_lines_dominated"])
        self.assertFalse(result["scope"]["full_positive_domain_covered"])
        self.assertEqual(result["columns_private"][0]["critical_point_count"],1)
        with self.assertRaises(ValueError):
            self.call(g,[F(1)],[[]],F(0),F(0))

    def test_09_no_explicit_lines_and_43_line_cap(self):
        g = gram_of([[F(0)],[F(0)],[F(1)]])
        result = self.call(g,[F(1)],[[]])
        self.assertTrue(result["all_energy_lines_dominated"])
        result = self.call(g,[F(1)],[[(F(0),F(j)) for j in range(43)]])
        self.assertFalse(result["literal_append_fits_scalar_line_cap"])
        self.assertTrue(result["needed_append_fits_scalar_line_cap_on_domain"])
        g = gram_of([[F(-1)],[F(0)],[F(1)]])
        result = self.call(g,[F(1)],[[ (F(0),F(0)) ]*43])
        self.assertFalse(result["needed_append_fits_scalar_line_cap_on_domain"])
        with self.assertRaises(core.LimitError):
            self.call(g,[F(1)],[[ (F(0),F(0)) ]*44])

    def test_10_psd_requires_full_determinant(self):
        g = [[F(1) if i==j else F(-3,4) for j in range(3)] for i in range(3)]
        with self.assertRaises(ValueError):
            self.call(g,[F(1)],[[]])
        self.assertEqual(CALLS[-1]["trace"]["work"]["principal_minors_completed"],7)

    def test_11_invalid_domain_types_c_and_shapes(self):
        g = gram_of([[F(0)],[F(0)],[F(1)]])
        bad = [([1.0],[[]],{}), ([F(0)],[[]],{}),
               ([F(1)],[[]],{"c":F(2)}), ([F(1)],[[]],{"left":F(-1)}),
               ([F(1)],[[]],{"right":F(2)}), ([F(1)],[],{}),
               ([F(1)]*769,[[]]*769,{})]
        for w, columns, kwargs in bad:
            with self.assertRaises(ValueError):
                self.call(g,w,columns,**kwargs)
            self.assertEqual(CALLS[-1]["trace"]["status"],"failed")
        with self.assertRaises(ValueError):
            core.audit_domination(g,[F(1)],[[]],trace={"occupied":True})

    def test_12_input_bit_cap_and_late_partial_trace(self):
        g = gram_of([[F(0)],[F(0)],[F(1)]])
        with self.assertRaises(core.LimitError):
            self.call(g,[F(1<<8192)],[[]])
        tiny = F(1,1<<8190)
        g = [[F(1),F(0),F(-1,1<<4095)], [F(0)]*3,
             [F(-1,1<<4095),F(0),tiny]]
        with self.assertRaises(core.LimitError):
            self.call(g,[F(1<<4095)],[[]])
        trace = CALLS[-1]["trace"]
        self.assertEqual(trace["work"]["critical_points_completed"],2)
        self.assertGreater(trace["work"]["fraction_arithmetic_attempted"],
                           trace["work"]["fraction_arithmetic_completed"])
        self.assertEqual(trace["work"]["positive_witnesses_completed"],0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {"schema":"hepta.kappa-domination.author-controls.v1",
              "tests_run":result.testsRun,"failures":len(result.failures),
              "errors":len(result.errors),"passed":result.wasSuccessful(),
              "audit_calls":len(CALLS),"calls":CALLS,
              "actual_npz_loads":0,"actual_candidate_constructions":0,
              "optimizer_calls":0,"model_forwards":0}
    Path(args.out).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
