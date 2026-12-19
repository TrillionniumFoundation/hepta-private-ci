"""Independent finite witnesses; stdlib only, no learned-system performance claim."""
import argparse
from decimal import Decimal, localcontext
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import sys
import time
import unittest

from risk_reference import Interval, ce, ce_value_gradient, clairvoyant_upper_bound, iid_ce_interval, offline_policy_gate
from tree_reference import Action, FiniteModel, Node

RECORDS = {}


def decimal_ce(values, eta, probabilities):
    with localcontext() as context:
        context.prec = 90
        xs = [Decimal(str(x)) for x in values]
        ps = [Decimal(str(p)) for p in probabilities]
        e = Decimal(str(eta))
        if not e:
            return float(sum(p*x for p, x in zip(ps, xs)))
        return float(-sum(p*(-e*x).exp() for p, x in zip(ps, xs)).ln()/e)


def fixture():
    leaf = lambda value: Node(0, 1.0, (value,), (1.0,), 1)
    nodes = {
        "root": Node(2, 1.0, (0.42,), (1.0,), 1, (
            Action("observe", 1, ("hot", "cold"), (0.5, 0.5)),
            Action("fixed_text", 2, ("good", "bad"), (0.5, 0.5)),
            Action("fixed_image", 2, ("bad", "good"), (0.5, 0.5)),
        )),
        "hot": Node(1, 1.0, (0.42,), (1.0,), 1, (
            Action("text", 1, ("good",), (1.0,)),
            Action("image", 1, ("bad",), (1.0,)),
        )),
        "cold": Node(1, 1.0, (0.42,), (1.0,), 1, (
            Action("text", 1, ("bad",), (1.0,)),
            Action("image", 1, ("good",), (1.0,)),
        )),
        "good": leaf(0.95), "bad": leaf(0.45),
    }
    return FiniteModel(nodes, 0.1)


class Witnesses(unittest.TestCase):
    def test_decimal_numerics(self):
        cases = [([0.0, 1.0], e, [0.5, 0.5]) for e in (0.0, 1e-12, 1.0, 1000.0)]
        cases += [([-7.0, 0.2, 10.0], 30.0, [0.1, 0.2, 0.7])]
        errors = []
        for xs, eta, ps in cases:
            expected, actual = decimal_ce(xs, eta, ps), ce(xs, eta, ps)
            errors.append(abs(actual-expected))
            self.assertAlmostEqual(actual, expected, delta=2e-14)
        self.assertEqual(ce([-1e100, 0.25], 1000.0, [0.0, 1.0]), 0.25)
        RECORDS["decimal_reference"] = {"cases": len(cases), "precision": 90, "max_error": max(errors)}

    def test_gradient_is_value_exposure(self):
        eta = math.log(3.0)
        gradient = ce_value_gradient([0.0, 1.0], eta)
        self.assertAlmostEqual(gradient[0], 0.75)
        self.assertAlmostEqual(gradient[1], 0.25)
        numerical = (ce([1e-6, 1.0], eta)-ce([-1e-6, 1.0], eta))/2e-6
        self.assertAlmostEqual(numerical, gradient[0], delta=1e-9)
        RECORDS["path_value_gradient"] = {"weights": gradient, "finite_difference": numerical,
                                           "parameter_gradient_without_chain_rule": False}

    def test_constant_eta_tower(self):
        groups, inside, outer = [[-0.2, 0.7], [1.2, 0.4]], [[0.2, 0.8], [0.6, 0.4]], [0.3, 0.7]
        nested = ce([ce(x, 1.7, p) for x, p in zip(groups, inside)], 1.7, outer)
        flat = decimal_ce(sum(groups, []), 1.7, [p*q for p, row in zip(outer, inside) for q in row])
        self.assertAlmostEqual(nested, flat, delta=1e-14)
        RECORDS["constant_eta_tower"] = {"nested": nested, "flattened": flat}

    def test_variable_eta_depends_on_resolution_time(self):
        late = ce([ce([0, 1], 2), ce([0, 1], 2)], 1)
        early = ce([ce([0, 0], 2), ce([1, 1], 2)], 1)
        self.assertGreater(early-late, 0.09)
        self.assertAlmostEqual(early, decimal_ce([0, 1], 1, [.5, .5]))
        self.assertAlmostEqual(late, decimal_ce([0, 1], 2, [.5, .5]))
        RECORDS["equal_terminal_law_different_resolution"] = {
            "early": early, "late": late, "same_terminal_bernoulli_law": True}

    def test_direct_varying_terminal_ce_reverses_choice(self):
        self.assertGreater(ce([0, 2], 0), .9)
        self.assertLess(ce([0, 2], 1), .9)
        RECORDS["changing_direct_terminal_criterion"] = {
            "root_mean_prefers_risky": ce([0, 2], 0),
            "later_eta1_risky_value": ce([0, 2], 1), "safe": .9,
            "nested_profile_instead_commits_to_future_safe_choice": .9}

    def test_conditional_mean_erases_risk(self):
        truth = ce([0, 1], 1)
        self.assertLess(truth, ce([.5, .5], 1))
        RECORDS["mean_is_not_conditional_distribution"] = {"risky_ce": truth, "mean_plugin": .5}

    def test_log_monte_carlo_bias_by_exact_enumeration(self):
        truth = ce([0, 1], 1)
        one, two = .5, .25+.5*truth
        self.assertGreater(one, two)
        self.assertGreater(two, truth)
        RECORDS["plugin_upward_bias"] = {
            "true_ce": truth, "expected_n1": one, "expected_n2": two, "n2_bias": two-truth}

    def test_exact_binomial_coverage(self):
        coverages = []
        for n, p, eta in itertools.product((8, 32), (.01, .1, .3, .5, .9, .99), (0.0, 2.0)):
            truth = decimal_ce([0, 1], eta, [1-p, p])
            covered = 0.0
            for successes in range(n+1):
                interval = iid_ce_interval([1.0]*successes+[0.0]*(n-successes), eta,
                                          lower=0, upper=1, family_error=.05)
                if interval.lower-1e-14 <= truth <= interval.upper+1e-14:
                    covered += math.comb(n, successes)*p**successes*(1-p)**(n-successes)
            self.assertGreaterEqual(covered+1e-12, .95)
            coverages.append(covered)
        RECORDS["finite_binomial_coverage"] = {
            "distributions": len(coverages), "minimum": min(coverages), "not_all_distributions_proof": True}

    def test_offline_promotion_and_retention(self):
        def interval(value, n):
            return iid_ce_interval([value]*n, 1, lower=0, upper=1,
                                   family_error=.01, family_size=2)
        strong = offline_policy_gate("baseline", {
            "baseline": interval(.4, 5000), "candidate": interval(.8, 5000)})
        weak = offline_policy_gate("baseline", {
            "baseline": interval(.4, 256), "candidate": interval(.401, 256)})
        self.assertTrue(strong["promoted"])
        self.assertFalse(weak["promoted"])
        RECORDS["offline_gate"] = {
            "strong": strong, "small_unproven_gain": weak, "online_fallback_cost_is_not_waived": True}

    def test_budgeted_dp_matches_policy_enumeration(self):
        model = fixture()
        optimal = model.solve("root", 3)
        best, enumerated = -math.inf, 0
        for root, hot, cold in itertools.product(
                ("STOP", "observe", "fixed_text", "fixed_image"),
                ("STOP", "text", "image"), ("STOP", "text", "image")):
            policy = {("root", 3): root, ("hot", 2): hot, ("cold", 2): cold,
                      ("good", 1): "STOP", ("bad", 1): "STOP"}
            best = max(best, model.solve("root", 3, policy)["value"])
            enumerated += 1
        self.assertAlmostEqual(optimal["value"], best)
        self.assertAlmostEqual(best, .65)
        self.assertEqual(model.maximum_path_cost("root", 3, optimal["policy"]), 3)
        self.assertEqual(optimal["policy"][("root", 3)], "observe")
        constrained = model.solve("root", 2)
        self.assertEqual(constrained["policy"][("root", 2)], "STOP")
        RECORDS["finite_budgeted_dp"] = {
            "policies_enumerated": enumerated, "best_value": best, "maximum_path_cost": 3,
            "budget2_value": constrained["value"],
            "fixed_text_value": optimal["qvalues"][("root", 3)]["fixed_text"]}

    def test_policy_improvement_needs_continuation(self):
        model = fixture()
        optimum = model.solve("root", 3)
        baseline = {pair: "STOP" for pair in optimum["values"]}
        values, roots = [], []
        for _ in range(3):
            result = model.solve("root", 3, baseline)
            values.append(result["value"])
            roots.append(baseline[("root", 3)])
            improved = {pair: max(q, key=q.get) for pair, q in result["qvalues"].items()}
            new = model.solve("root", 3, improved)
            for pair, old_value in result["values"].items():
                self.assertGreaterEqual(new["values"][pair]+1e-14, old_value)
            baseline = improved
        self.assertEqual(roots, ["STOP", "fixed_text", "observe"])
        self.assertAlmostEqual(values[-1], optimum["value"])
        RECORDS["policy_improvement"] = {"root_values": values, "root_actions": roots}

    def test_clairvoyance_is_only_an_upper_bound(self):
        high = clairvoyant_upper_bound([[.95, .45], [.45, .95]], 1, [.5, .5], .5)
        low = clairvoyant_upper_bound([[.95, .45], [.45, .95]], 1, [.5, .5], .01)
        self.assertTrue(high["cannot_beat_fixed"])
        self.assertFalse(low["cannot_beat_fixed"])
        RECORDS["clairvoyant_overhead_ceiling"] = {
            "expensive": high, "cheap": low, "positive_ceiling_does_not_prove_learnability": True}

    def test_invalid_information_model_contracts(self):
        with self.assertRaises(ValueError):
            ce([0, 1], 1, [1, 1])
        with self.assertRaises(ValueError):
            ce([0, 1], -1)
        with self.assertRaises(ValueError):
            iid_ce_interval([-.1, .5], 1, lower=0, upper=1, family_error=.05)
        with self.assertRaises(ValueError):
            FiniteModel({"loop": Node(1, 1, (0,), (1,), 0, (
                Action("again", 0, ("loop",), (1,)),))}, 0)
        with self.assertRaises(ValueError):
            fixture().solve("root", 0)
        with self.assertRaises(ValueError):
            fixture().solve("root", 3, {})
        with self.assertRaises(ValueError):
            offline_policy_gate("baseline", {"baseline": Interval(.5, .4, .6, 10, 1, 2.0)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    start = time.perf_counter()
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Witnesses))
    directory = Path(__file__).parent
    receipt = {
        "schema": "recursive-ndu-finite-witnesses-v1", "complete": result.wasSuccessful(),
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
        "python": platform.python_version(), "platform": platform.system(),
        "seconds": time.perf_counter()-start,
        "source_sha256": {p: hashlib.sha256((directory/p).read_bytes()).hexdigest()
                          for p in ("risk_reference.py", "tree_reference.py", "verify.py")},
        "records": RECORDS,
        "scope": "finite stdlib reference; not neural/GPU performance or formal machine proof"}
    Path(args.output).write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: receipt[k] for k in ("complete", "tests_run", "failures", "errors", "seconds")}))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())

