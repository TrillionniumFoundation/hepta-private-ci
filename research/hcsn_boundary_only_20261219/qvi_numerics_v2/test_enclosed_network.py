"""Independent MP root checks, exact rational rounding controls and refusals."""

import copy
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import tarfile
import unittest

import mpmath as mp
import numpy as np

import enclosed_network as network


ARCHIVE_SHA256 = "7cc1f552a726dcd7b54e9a94addc8b70b231605f56668a6c987d8275386e88e9"
RAW_SHA256 = "692a02120bf0f803b43a26f891d3bd440a3645745257404953ba26469ae44722"


def archived_cases():
    path = Path(__file__).resolve().parents[1] / "constrained_edit_v2/evidence/development_originals_v2.tar.gz"
    if hashlib.sha256(path.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise RuntimeError("Frozen edit archive identity changed")
    with tarfile.open(path, "r:gz") as bundle:
        raw = bundle.extractfile("run_002/RAW_CASES.json").read()
    if hashlib.sha256(raw).hexdigest() != RAW_SHA256:
        raise RuntimeError("Frozen edit observation identity changed")
    return json.loads(raw)["cases"]


def mp_fixed_point(request):
    """Independent 90-digit nonlinear inverse-equation solve; no Decimal use."""
    with mp.workdps(90):
        physical = [{k: mp.mpf(v) for k, v in p.items()} for p in request["physics"]]
        inputs, beta = [mp.mpf(x) for x in request["inputs"]], [mp.mpf(x) for x in request["bias"]]
        weights = [[mp.mpf(x) for x in row] for row in request["weights"]]
        initial = tuple(mp.mpf(x) for x in request["candidate"])

        def inverse(p, b):
            mu, sigma, rho = p["drift"], p["diffusion"], p["discount"]
            lam = (mu + mp.sqrt(mu * mu + 2 * sigma * sigma * rho)) / (sigma * sigma)
            q, epsilon = mp.exp(-rho * p["refractory"]), -mp.expm1(-rho * p["refractory"])
            y = max(mp.mpf(0), lam * (p["reset_level"] - b))
            return (b + mu / rho + 1 / lam + rho * p["event_cost"] / (p["reward_slope"] * epsilon)
                    - q * (mp.expm1(-y) + y) / (lam * epsilon))

        def equations(*values):
            return tuple(inverse(p, values[i]) - inputs[i] - beta[i]
                         - sum(w * x for w, x in zip(weights[i], values))
                         for i, p in enumerate(physical))

        solution = mp.findroot(equations, initial, tol=mp.mpf("1e-75"), maxsteps=40)
        if len(physical) == 1:
            solution = [solution[0]] if isinstance(solution, mp.matrix) else [solution]
        residual = max(abs(x) for x in equations(*solution))
        error = max(abs(x - y) for x, y in zip(initial, solution))
        return {"solution": [mp.nstr(x, 82) for x in solution],
                "inverse_equation_residual": mp.nstr(residual, 82),
                "actual_candidate_error": mp.nstr(error, 82), "decimal_digits": 90}


class NetworkEnclosureTests(unittest.TestCase):
    evidence = {}

    @classmethod
    def tearDownClass(cls):
        target = os.environ.get("HCSN_NETWORK_ENCLOSURE_EVIDENCE")
        if target:
            with Path(target).open("x") as stream:
                json.dump(cls.evidence, stream, indent=2, allow_nan=False)
                stream.write("\n")

    def test_real_edit_predictions_enclose_independent_nonlinear_oracles(self):
        records = []
        for label in ("old_budget_counterexample_closed", "dependent_retention_rows"):
            row = archived_cases()[label]
            request, edited = row["request"], row["result"]
            for phase in ("before", "after"):
                result = network.validate(request["physics"], request["new_input"],
                    request["weights"] if phase == "before" else edited["candidate_weights"],
                    request["bias"], edited[phase + "_new_prediction"])
                self.assertTrue(result["accepted"])
                oracle = mp_fixed_point(result["request"])
                self.assertLessEqual(Decimal(oracle["actual_candidate_error"]),
                                     Decimal(result["best_enclosure"]["fixed_point_error_upper"]))
                self.assertLess(Decimal(oracle["inverse_equation_residual"]), Decimal("1e-70"))
                records.append({"case": label, "phase": phase, "validation": result, "oracle": oracle})
        self.evidence["mp_oracles"] = records

    def test_exact_center_endpoints_never_take_a_binary64_detour(self):
        physical = archived_cases()["old_budget_counterexample_closed"]["request"]["physics"][0]
        result = network.validate([physical], [0.], [[.1]], [0.], [.2], absolute_tolerance=2.)
        self.assertTrue(result["accepted"])
        attempt = result["best_enclosure"]
        low, high = map(Fraction, attempt["center_intervals"][0])
        exact = Fraction.from_float(.1) * Fraction.from_float(.2)
        self.assertLessEqual(low, exact)
        self.assertGreaterEqual(high, exact)
        endpoints = attempt["scalar_endpoints"][0]
        self.assertEqual([row["exact_decimal_center"] for row in endpoints], attempt["center_intervals"][0])
        self.assertTrue(all(Fraction(row["exact_decimal_center"]) !=
                            Fraction.from_float(float(row["exact_decimal_center"])) for row in endpoints))
        self.evidence["nonbinary_center_endpoints"] = result

    def test_affine_cancellation_and_contraction_sum_are_outward(self):
        physical = archived_cases()["old_budget_counterexample_closed"]["request"]["physics"][0]
        cancellation = network.validate([physical], [1e16], [[-.25]], [1.], [4e16], absolute_tolerance=1e18)
        self.assertTrue(cancellation["accepted"])
        self.assertTrue(all(Decimal(x) == 1 for x in cancellation["best_enclosure"]["center_intervals"][0]))
        self.assertEqual((1e16 + 1.) - .25 * 4e16, 0.)
        rows = []
        for weights, expected in (([.8, .2], False), ([.7, .3], True)):
            result = network.validate([physical, physical], [0., 0.], [weights, [0., 0.]],
                                      [0., 0.], [0., 0.], precisions=(64,), max_iterations=1)
            interval = result["attempts"][0]["contraction_interval"]
            exact = sum((Fraction.from_float(x) for x in weights), Fraction(0))
            self.assertLessEqual(Fraction(interval[0]), exact)
            self.assertGreaterEqual(Fraction(interval[1]), exact)
            self.assertEqual(result["contraction_proved"], expected)
            self.assertFalse(result["accepted"])
            rows.append(result)
        self.evidence["cancellation_and_row_sum_controls"] = {"cancellation": cancellation, "rows": rows}

    def test_perturbed_candidate_does_not_pass_and_inputs_stay_identical(self):
        case = archived_cases()["dependent_retention_rows"]
        request, edited = case["request"], case["result"]
        candidate = list(edited["after_new_prediction"])
        candidate[0] += 1e-4
        payload = {"physics": request["physics"], "inputs": request["new_input"],
                   "weights": edited["candidate_weights"], "bias": request["bias"], "candidate": candidate}
        before = json.dumps(payload, sort_keys=True)
        result = network.validate(**payload)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["status"], "not_proved")
        self.assertTrue(result["contraction_proved"])
        self.assertIsNotNone(result["best_enclosure"])
        self.assertEqual(before, json.dumps(payload, sort_keys=True))
        self.evidence["perturbed_candidate"] = result

    def test_scalar_budget_failure_is_explicit_and_not_a_no_solution_claim(self):
        case = archived_cases()["dependent_retention_rows"]
        request, edited = case["request"], case["result"]
        result = network.validate(request["physics"], request["new_input"], edited["candidate_weights"],
                                  request["bias"], edited["after_new_prediction"], max_iterations=1)
        self.assertFalse(result["accepted"])
        self.assertEqual(result["status"], "not_proved")
        self.assertTrue(result["contraction_proved"])
        self.assertEqual(result["counts"]["scalar_enclosure_calls_not_completed"], 3)
        self.evidence["scalar_budget_unavailable"] = result

    def test_invalid_shapes_values_physics_and_resource_limits(self):
        case = archived_cases()["old_budget_counterexample_closed"]
        request, edited = case["request"], case["result"]
        base = {"physics": request["physics"], "inputs": request["new_input"],
                "weights": edited["candidate_weights"], "bias": request["bias"],
                "candidate": edited["after_new_prediction"]}
        bad_physics = copy.deepcopy(base["physics"])
        bad_physics[0]["event_cost"] = 0.
        rows = []
        for label, changes in (("shape", {"inputs": [0.]}), ("nan", {"candidate": [float("nan"), 0., 0.]}),
                               ("cost", {"physics": bad_physics}), ("precision", {"precisions": (64, 64)}),
                               ("tolerance", {"absolute_tolerance": 0.}), ("iterations", {"max_iterations": 0}),
                               ("nested_numpy_vector", {"inputs": np.zeros((3, 1))}),
                               ("numpy_boolean", {"candidate": [np.bool_(True), 0., 0.]}),
                               ("too_many_cells", {"physics": base["physics"] * 22})):
            with self.assertRaises(network.DomainError) as failure:
                network.validate(**{**base, **changes})
            rows.append({"label": label, "reason": str(failure.exception)})
        self.evidence["invalid_requests"] = rows


if __name__ == "__main__":
    unittest.main(verbosity=2)
