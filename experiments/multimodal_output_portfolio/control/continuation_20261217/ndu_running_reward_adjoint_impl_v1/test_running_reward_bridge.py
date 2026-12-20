"""Fixed 8 accepted, 5 rejected and 2 probe graph requests; ROOT execution only."""
from dataclasses import fields
from fractions import Fraction
from math import isfinite, isinf, isnan
import unittest

import running_reward_bridge as reward


ACCEPTED_IDS = [
    "M0_zero_rate", "MP_positive_rate", "MN_negative_rate", "I_exact_cubic_root",
    "D_shared_alias_and_unused_rate", "H0_zero_duration",
    "B0_lower_domain_boundary", "B1_upper_domain_boundary",
]
REJECTED_IDS = [
    "R_low_rhs", "R_high_rhs", "R_nan_rate", "R_infinite_rate", "R_rate_row_count",
]
RESULT_FIELDS = [
    "value", "terminal_gradient", "edge_weight_gradient",
    "reward_rate_gradient", "max_implicit_residual",
]


def scalar(token):
    if isinstance(token, dict):
        if token == {"nonfinite_token": "NaN"}:
            return float("nan")
        if token == {"nonfinite_token": "+Infinity"}:
            return float("inf")
        raise ValueError("unsupported nonfinite fixture token")
    return float(Fraction(token))


def safe_number(value):
    if type(value) is float and not isfinite(value):
        return {"nonfinite_token": "NaN" if isnan(value) else "+Infinity" if value > 0 else "-Infinity"}
    return value


def observe(result):
    return {
        "value": safe_number(result.value),
        "terminal_gradient": [safe_number(value) for value in result.terminal_gradient],
        "edge_weight_gradient": [safe_number(value) for value in result.edge_weight_gradient],
        "reward_rate_gradient": [safe_number(value) for value in result.reward_rate_gradient],
        "max_implicit_residual": safe_number(result.max_implicit_residual),
    }


def fixture(case, rates_override=None, theta=None):
    branches = tuple(
        reward.BranchSpec(
            branch["name"], tuple(branch["children"]),
            reward.core.Profile(
                alpha=scalar(branch["profile"]["alpha"]),
                beta=scalar(branch["profile"]["beta"]),
                cubic=scalar(branch["profile"]["eta"]),
                dt=scalar(branch["profile"]["h"]),
            ),
        )
        for branch in case["branches"]
    )
    spec = reward.GraphSpec(tuple(item[0] for item in case["terminals"]), branches, case["root"])
    terminal_tokens = [item[1] for item in case["terminals"]]
    weight_tokens = [value for branch in case["branches"] for value in branch["weights"]]
    rate_tokens = case["reward_rates"] if rates_override is None else rates_override
    if theta is None:
        return spec, tuple(map(scalar, terminal_tokens)), tuple(map(scalar, weight_tokens)), tuple(map(scalar, rate_tokens))
    shared = case["shared_parameter_fixture"]
    if shared["dimension"] != 1 or not shared["outputs_are_affine_in_theta"]:
        raise ValueError("fixed one-parameter affine fixture required")
    theta = Fraction(theta)

    def shifted(tokens, rows):
        if len(tokens) != len(rows) or any(len(row) != 1 for row in rows):
            raise ValueError("fixed fixture Jacobian shape")
        return tuple(float(Fraction(token) + theta * Fraction(row[0])) for token, row in zip(tokens, rows))

    return (
        spec,
        shifted(terminal_tokens, shared["terminal_jacobian"]),
        shifted(weight_tokens, shared["edge_weight_jacobian"]),
        shifted(rate_tokens, shared["reward_rate_jacobian"]),
    )


class FixedState:
    def __init__(self, menu):
        self.menu = menu
        self.graph_requests = 0
        self.graph_returns = 0
        self.graph_errors = 0
        self.expected_rejections = 0
        self.shared_contractions = 0
        self.primary_passes = 0
        self.probe_returns = 0
        self.events = []
        self.case_records = []
        self.shared_baseline = None
        self.central_difference = None
        self.max_analytic_error = 0.0
        self.max_residual = 0.0

    def evaluate(self, identifier, arguments):
        self.graph_requests += 1
        event = {"id": identifier, "request_index": self.graph_requests}
        self.events.append(event)
        try:
            result = reward.evaluate_with_reward_rates(*arguments)
        except Exception as error:
            self.graph_errors += 1
            event.update({"outcome": "raised", "exception_type": type(error).__name__, "message": str(error)})
            raise
        self.graph_returns += 1
        event.update({"outcome": "returned", "result": observe(result)})
        return result


class FixedCase(unittest.TestCase):
    def __init__(self, identifier, state):
        super().__init__("runTest")
        self.identifier = identifier
        self.state = state

    def id(self):
        return "fixed_running_reward." + self.identifier

    def shortDescription(self):
        return self.identifier

    def close(self, observed, expected, tolerance):
        self.assertTrue(isfinite(observed), "nonfinite observed scalar")
        error = abs(observed - expected)
        self.state.max_analytic_error = max(self.state.max_analytic_error, error)
        self.assertLessEqual(error, tolerance)
        return error


class AcceptedCase(FixedCase):
    def __init__(self, case, state):
        super().__init__(case["id"], state)
        self.case = case

    def runTest(self):
        case, state = self.case, self.state
        record = {"id": self.identifier, "kind": "accepted_primary", "status": "STARTED"}
        state.case_records.append(record)
        tolerance = float(Fraction(state.menu["future_numerical_tolerances"]["analytic_value_and_gradient_absolute"]))
        try:
            arguments = fixture(case)
            result = state.evaluate(self.identifier, arguments)
            record["result"] = observe(result)
            self.assertEqual([field.name for field in fields(result)], RESULT_FIELDS)
            self.assertFalse(hasattr(result, "profile_gradient"))
            expected = case["expected_from_analytic_derivation"]
            errors = {"value": self.close(result.value, scalar(expected["value"]), tolerance)}
            for name in ["terminal_gradient", "edge_weight_gradient", "reward_rate_gradient"]:
                observed, targets = getattr(result, name), expected[name]
                self.assertEqual(len(observed), len(targets))
                errors[name] = [
                    self.close(value, scalar(target), tolerance)
                    for value, target in zip(observed, targets)
                ]
            self.assertTrue(isfinite(result.max_implicit_residual))
            self.assertGreaterEqual(result.max_implicit_residual, 0.0)
            state.max_residual = max(state.max_residual, result.max_implicit_residual)
            self.assertLessEqual(result.max_implicit_residual, tolerance)
            record["absolute_errors"] = errors
            identities = {}
            if "rhs" in expected or "inverse_slope" in expected:
                profile = arguments[0].branches[0].profile
                a, b = 1 + profile.dt * profile.beta, profile.dt * profile.cubic
                if "rhs" in expected:
                    reconstructed = a * result.value + b * result.value ** 3
                    self.close(reconstructed, scalar(expected["rhs"]), tolerance)
                    identities["F_of_returned_value"] = reconstructed
                if "inverse_slope" in expected:
                    reconstructed = a + 3 * b * result.value ** 2
                    self.close(reconstructed, scalar(expected["inverse_slope"]), tolerance)
                    identities["slope_at_returned_value"] = reconstructed
            if "child_value" in expected:
                # This fixture-specific inverse relation uses the returned root;
                # it is not an extra graph evaluation or a claimed internal trace.
                inferred = 3 * (result.value + 1 / 32) - 1
                self.close(inferred, scalar(expected["child_value"]), tolerance)
                identities["child_value_inferred_from_root_equation"] = inferred
            if identities:
                record["fixture_identity_reconstructions_not_internal_trace"] = identities
            if "shared_parameter_fixture" in case:
                shared = case["shared_parameter_fixture"]
                matrices = [
                    tuple(tuple(map(scalar, row)) for row in shared[name])
                    for name in ["terminal_jacobian", "edge_weight_jacobian", "reward_rate_jacobian"]
                ]
                state.shared_contractions += 1
                gradient = reward.contract_shared_parameters_with_reward_rates(result, *matrices)
                self.assertEqual(len(gradient), 1)
                self.close(gradient[0], scalar(expected["shared_parameter_gradient"][0]), tolerance)
                state.shared_baseline = gradient[0]
                record["shared_parameter_gradient"] = list(gradient)
                self.assertEqual(result.edge_weight_gradient[-1], 0.0)
                self.assertEqual(result.reward_rate_gradient[-1], 0.0)
                self.assertNotEqual(matrices[2][-1][0], 0.0)
                record["unreachable_nonzero_rate_Jacobian_times_exact_zero_cotangent"] = True
            if self.identifier == "H0_zero_duration":
                self.assertEqual(result.reward_rate_gradient, (0.0,))
            if self.identifier == "B0_lower_domain_boundary":
                self.assertEqual(result.value, 0.0)
            if self.identifier == "B1_upper_domain_boundary":
                self.assertEqual(result.value, 1.0)
            state.primary_passes += 1
            record["status"] = "PASS"
        except Exception as error:
            record.update({"status": "FAILED", "exception_type": type(error).__name__, "message": str(error)})
            raise


class RejectedCase(FixedCase):
    def __init__(self, case, bases, state):
        super().__init__(case["id"], state)
        self.case, self.bases = case, bases

    def runTest(self):
        case, state = self.case, self.state
        record = {"id": self.identifier, "kind": "rejected_primary", "status": "STARTED"}
        state.case_records.append(record)
        self.assertEqual(case["expected_error"], "ValueError")
        arguments = fixture(self.bases[case["base_case"]], rates_override=case["replace_reward_rates"])
        if self.identifier == "R_nan_rate":
            self.assertTrue(isnan(arguments[3][0]))
            record["actual_NaN_rate_constructed"] = True
        if self.identifier == "R_infinite_rate":
            self.assertTrue(isinf(arguments[3][0]) and arguments[3][0] > 0)
            record["actual_positive_infinity_rate_constructed"] = True
        try:
            result = state.evaluate(self.identifier, arguments)
        except ValueError as error:
            state.expected_rejections += 1
            record.update({"status": "REJECTED_AS_EXPECTED", "exception_type": type(error).__name__, "message": str(error)})
            return
        except Exception as error:
            record.update({"status": "UNEXPECTED_EXCEPTION", "exception_type": type(error).__name__, "message": str(error)})
            raise
        record.update({"status": "UNEXPECTED_RETURN", "result": observe(result)})
        self.fail("domain/shape/nonfinite fixture was not rejected")


class ProbePair(FixedCase):
    def __init__(self, base, state):
        super().__init__("P_fixed_shared_theta_pair", state)
        self.base = base

    def runTest(self):
        state, base = self.state, self.base
        offsets = base["shared_parameter_fixture"]["central_difference_probe_offsets"]
        self.assertEqual(offsets, ["-1/65536", "1/65536"])
        tolerance = float(Fraction(state.menu["future_numerical_tolerances"]["analytic_value_and_gradient_absolute"]))
        fd_tolerance = float(Fraction(state.menu["future_numerical_tolerances"]["shared_parameter_central_difference_absolute"]))
        values, errors = [], []
        record = {"id": self.identifier, "kind": "two_fixed_probe_graph_requests", "status": "STARTED", "probes": []}
        state.case_records.append(record)
        for offset in offsets:
            theta = Fraction(offset)
            probe = {"theta": offset, "status": "STARTED"}
            record["probes"].append(probe)
            try:
                result = state.evaluate(self.identifier + ":" + offset, fixture(base, theta=theta))
                state.probe_returns += 1
                exact_value = (
                    ((2 + theta / 4) * (Fraction(5, 8) + 3 * theta / 64) + 2) / (6 + theta / 4)
                    - Fraction(1, 32) + theta / 64
                )
                self.close(result.value, float(exact_value), tolerance)
                values.append(result.value)
                probe.update({"status": "RETURNED_AND_MATCHED", "result": observe(result), "analytic_forward_value": str(exact_value.numerator) + "/" + str(exact_value.denominator)})
            except Exception as error:
                errors.append(str(error))
                probe.update({"status": "FAILED", "exception_type": type(error).__name__, "message": str(error)})
        if errors:
            record["status"] = "FAILED"
            self.fail("fixed probe failure(s): " + " | ".join(errors))
        self.assertEqual(len(values), 2)
        denominator = float(Fraction(offsets[1]) - Fraction(offsets[0]))
        derivative = (values[1] - values[0]) / denominator
        target = scalar(base["expected_from_analytic_derivation"]["shared_parameter_gradient"][0])
        state.central_difference = derivative
        record.update({
            "status": "COMPARISON_PENDING", "central_difference": safe_number(derivative),
            "analytic_gradient": target, "same_theta_three_Jacobian_gradient": state.shared_baseline,
            "absolute_error_to_analytic": safe_number(abs(derivative - target)),
            "absolute_error_to_contraction": None if state.shared_baseline is None else safe_number(abs(derivative - state.shared_baseline)),
        })
        self.assertTrue(isfinite(derivative))
        self.assertLessEqual(abs(derivative - target), fd_tolerance)
        self.assertIsNotNone(state.shared_baseline, "primary shared contraction did not complete")
        self.assertLessEqual(abs(derivative - state.shared_baseline), fd_tolerance)
        record["status"] = "PASS"


def build_suite(menu):
    if menu["schema"] != "ndu_running_reward_adjoint_design_v1_fixed_menu":
        raise ValueError("original design menu schema required")
    if [case["id"] for case in menu["accepted_cases"]] != ACCEPTED_IDS:
        raise ValueError("fixed accepted family changed")
    if [case["id"] for case in menu["rejected_cases"]] != REJECTED_IDS:
        raise ValueError("fixed rejected family changed")
    if menu["fixed_request_counts"] != {
        "accepted_primary": 8, "rejected_primary": 5,
        "central_difference_probe_graph_requests": 2, "total_graph_requests": 15,
        "training_steps": 0, "profile_learning": 0, "new_Torch_calls": 0,
        "new_models": 0, "random_calls": 0,
    }:
        raise ValueError("fixed request menu changed")
    if menu["future_numerical_tolerances"] != {
        "analytic_value_and_gradient_absolute": "1/500000000000",
        "shared_parameter_central_difference_absolute": "1/50000000",
        "finite_gate_and_shape_failures": "exact rejection",
        "boundary_clipping_allowed": False,
    }:
        raise ValueError("fixed numerical tolerances changed")
    state = FixedState(menu)
    bases = {case["id"]: case for case in menu["accepted_cases"]}
    suite = unittest.TestSuite()
    for case in menu["accepted_cases"]:
        suite.addTest(AcceptedCase(case, state))
    for case in menu["rejected_cases"]:
        suite.addTest(RejectedCase(case, bases, state))
    suite.addTest(ProbePair(bases["D_shared_alias_and_unused_rate"], state))
    return suite, state
