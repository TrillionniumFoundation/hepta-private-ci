"""Independent all-path qualification of the terminal-marginal adapter.

Uses no solver-private helper. Probability and logarithmic identities are exact
Fraction arithmetic. Decimal KL values are display diagnostics, not intervals.
"""
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import io
import json
import platform
import sys
import time
import unittest

from finite_cell_bridge import terminal_bridge, UnreachableTerminalSupport

FROZEN_CORE_GIT_SHA = "c0e341671dc2f1dcd5aae6c4b0cd122da6f814b7"
METRICS = {}


def weighted_rows(rows):
    return tuple(tuple(F(x, sum(row)) for x in row) for row in rows)


def fixture_three():
    return (
        ((F(1,2), F(1,3), F(1,6)), (F(0), F(3,4), F(1,4)),
         (F(1,5), F(0), F(4,5))),
        ((F(1,4), F(1,2), F(1,4)), (F(1,3), F(1,3), F(1,3)),
         (F(1,2), F(0), F(1,2))),
        ((F(2,3), F(1,6), F(1,6)), (F(1,5), F(3,5), F(1,5)),
         (F(1,4), F(1,4), F(1,2))),
    )


def fixture_dense(n, horizon):
    return tuple(weighted_rows([
        [1 + (i + 2*j + 3*t) % 5 for j in range(n)]
        for i in range(n)]) for t in range(horizon))


def path_law(kernels, initial, n):
    law = {}
    for rest in product(range(n), repeat=len(kernels)):
        path = (initial,) + rest
        mass = F(1)
        for t, kernel in enumerate(kernels):
            mass *= kernel[path[t]][path[t+1]]
        law[path] = mass
    return law


def terminal_mass(law, n):
    return tuple(sum((w for p, w in law.items() if p[-1] == j), F(0))
                 for j in range(n))


def marginal_mass(law, n, t):
    return tuple(sum((w for p, w in law.items() if p[t] == j), F(0))
                 for j in range(n))


def factor_integer(value):
    result = {}
    k = 2
    while k*k <= value:
        while value % k == 0:
            result[k] = result.get(k, 0) + 1
            value //= k
        k = 3 if k == 2 else k + 2
    if value > 1:
        result[value] = result.get(value, 0) + 1
    return result


def logarithmic_form(terms):
    """Exact coefficients of log(prime), using positive rational arguments."""
    coefficients = defaultdict(F)
    for weight, ratio in terms:
        if not weight:
            continue
        if ratio <= 0:
            raise ValueError("positive logarithmic argument required")
        for prime, exponent in factor_integer(ratio.numerator).items():
            coefficients[prime] += weight * exponent
        for prime, exponent in factor_integer(ratio.denominator).items():
            coefficients[prime] -= weight * exponent
    return {p: w for p, w in coefficients.items() if w}


def kl_terms(candidate, reference):
    terms = []
    for path, mass in candidate.items():
        if mass:
            if reference[path] <= 0:
                raise ValueError("positive mass outside reference support")
            terms.append((mass, mass/reference[path]))
    return tuple(terms)


def decimal_log_sum(terms):
    with localcontext() as ctx:
        ctx.prec = 90
        result = Decimal(0)
        for weight, ratio in terms:
            w = Decimal(weight.numerator) / Decimal(weight.denominator)
            r = Decimal(ratio.numerator) / Decimal(ratio.denominator)
            result += w*r.ln()
        return +result


def source_identity(path):
    raw = Path(path).read_bytes()
    return {
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob_sha": hashlib.sha1(
            b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
    }


class IndependentTerminalBridgeTests(unittest.TestCase):
    def check_paths(self, kernels, initial, target, label):
        n = len(target)
        answer = terminal_bridge(kernels, initial, target,
                                 coordinate_contract="finite-state/v1/"+label)
        reference = path_law(kernels, initial, n)
        controlled = path_law(answer.controlled_kernels, initial, n)
        endpoint = terminal_mass(reference, n)
        self.assertEqual(sum(reference.values()), 1)
        self.assertEqual(sum(controlled.values()), 1)
        self.assertEqual(terminal_mass(controlled, n), tuple(target))
        for path, mass in reference.items():
            expected = mass*target[path[-1]]/endpoint[path[-1]] if mass else F(0)
            self.assertEqual(controlled[path], expected)
        for t in range(len(kernels)+1):
            self.assertEqual(marginal_mass(controlled, n, t),
                             answer.controlled_marginals[t])
            self.assertEqual(marginal_mass(reference, n, t),
                             answer.reference_marginals[t])
        terminal_terms = tuple((mu, mu/r) for mu, r in zip(target, endpoint) if mu)
        self.assertEqual(logarithmic_form(kl_terms(controlled, reference)),
                         logarithmic_form(terminal_terms))
        self.assertEqual(logarithmic_form(answer.kl_terms),
                         logarithmic_form(terminal_terms))
        METRICS[label] = {
            "states": n, "horizon": len(kernels), "all_paths": len(reference),
            "reference_positive_paths": sum(w > 0 for w in reference.values()),
            "controlled_positive_paths": sum(w > 0 for w in controlled.values()),
            "reference_terminal": list(map(str, endpoint)),
            "target": list(map(str, target)),
            "kl_decimal_display": str(decimal_log_sum(terminal_terms)),
            "path_density_and_marginals_exact": True,
            "path_kl_equals_terminal_kl_exact_log_prime_coefficients": True,
        }
        return answer, reference, controlled

    def test_three_state_three_step_all_paths(self):
        self.check_paths(fixture_three(), 0, (F(1,2), F(1,3), F(1,6)),
                         "three_state_three_step")

    def test_four_state_four_step_all_paths_with_zero_target(self):
        self.check_paths(fixture_dense(4, 4), 2, (F(0), F(1,5), F(3,5), F(1,5)),
                         "four_state_four_step")

    def test_same_terminal_perturbation_has_strict_entropy_gap(self):
        answer, reference, optimum = self.check_paths(
            fixture_three(), 0, (F(1,2), F(1,3), F(1,6)), "perturbation_base")
        alternatives = sorted(p for p, w in optimum.items() if w and p[-1] == 0)
        left, right = alternatives[:2]
        epsilon = min(optimum[left], optimum[right])/3
        candidate = dict(optimum)
        candidate[left] += epsilon
        candidate[right] -= epsilon
        self.assertEqual(terminal_mass(candidate, 3), answer.target_distribution)
        self.assertTrue(all(w >= 0 for w in candidate.values()))
        gap_terms = (kl_terms(candidate, reference)
                     + tuple((-w, r) for w, r in kl_terms(optimum, reference)))
        exact_gap = logarithmic_form(gap_terms)
        relative = kl_terms(candidate, optimum)
        self.assertEqual(exact_gap, logarithmic_form(relative))
        total_variation = sum(abs(candidate[p]-optimum[p]) for p in candidate)/2
        self.assertEqual(total_variation, epsilon)
        self.assertGreater(total_variation, 0)
        gap = decimal_log_sum(relative)
        lower = 2*total_variation**2
        with localcontext() as ctx:
            ctx.prec = 90
            lower_decimal = Decimal(lower.numerator)/Decimal(lower.denominator)
        self.assertGreater(gap, lower_decimal)
        METRICS["same_terminal_perturbation"] = {
            "epsilon": str(epsilon), "total_variation": str(total_variation),
            "kl_gap_exact_log_prime_coefficients":
                {str(p): str(v) for p, v in exact_gap.items()},
            "kl_gap_decimal_display": str(gap),
            "strict_positive_theoretical_lower_bound": str(lower),
            "path_kl_gap_equals_relative_to_optimum_exact": True,
            "decimal_is_interval_bound": False,
        }

    def test_hard_goals_are_finite_reference_conditioning(self):
        for goal in range(3):
            target = tuple(F(j == goal) for j in range(3))
            answer, reference, controlled = self.check_paths(
                fixture_three(), 0, target, "hard_goal_"+str(goal))
            r = answer.reference_marginals[-1][goal]
            self.assertEqual(answer.kl_terms, ((F(1), 1/r),))
            self.assertTrue(Decimal(answer.as_dict()["kl_decimal_display"]).is_finite())
            self.assertGreaterEqual(decimal_log_sum(answer.kl_terms), 0)
            for path, mass in reference.items():
                self.assertEqual(controlled[path], mass/r if path[-1] == goal else 0)

    def test_zero_messages_off_support_rows_and_unreachable_terminal(self):
        kernels = (
            ((F(1,2), F(1,2), F(0), F(0)), (F(0), F(1), F(0), F(0)),
             (F(0), F(0), F(1), F(0)), (F(0), F(0), F(1,3), F(2,3))),
            ((F(1), F(0), F(0), F(0)), (F(0), F(1), F(0), F(0)),
             (F(1), F(0), F(0), F(0)), (F(0), F(0), F(0), F(1))),
        )
        answer, _, optimum = self.check_paths(
            kernels, 0, (F(1), F(0), F(0), F(0)), "zero_messages")
        report = answer.as_dict()
        zero_count = 0
        positive_message_unvisited = 0
        for t, kernel in enumerate(kernels):
            for i, row in enumerate(kernel):
                h = answer.backward_messages[t][i]
                q = answer.controlled_marginals[t][i]
                self.assertEqual(report["transition_rows_identified_by_path_law"][t][i],
                                 q > 0)
                if h == 0:
                    zero_count += 1
                    self.assertEqual(answer.controlled_kernels[t][i], row)
                    self.assertEqual(q, 0)
                if h > 0 and q == 0:
                    positive_message_unvisited += 1
        self.assertGreater(zero_count, 0)
        self.assertGreater(positive_message_unvisited, 0)
        self.assertFalse(report["complete_transition_kernel_unique"])
        self.assertEqual(report["terminal_cost_potential"][1]["status"],
                         "positive_infinity_cost")
        self.assertEqual(report["terminal_cost_potential"][2]["status"],
                         "unidentified_reference_impossible")
        altered = [[list(row) for row in kernel] for kernel in answer.controlled_kernels]
        self.assertEqual(answer.controlled_marginals[0][1], 0)
        altered[0][1] = [F(1), F(0), F(0), F(0)]
        self.assertNotEqual(tuple(altered[0][1]), answer.controlled_kernels[0][1])
        self.assertEqual(path_law(altered, 0, 4), optimum)
        with self.assertRaises(UnreachableTerminalSupport):
            terminal_bridge(kernels, 0, (0, 0, 1, 0), coordinate_contract="zero/v1")
        METRICS["zero_messages"]["zero_message_rows_retained"] = zero_count
        METRICS["zero_messages"]["positive_message_unvisited_rows"] = positive_message_unvisited
        METRICS["zero_messages"]["changed_unvisited_row_same_path_law"] = True

    def test_horizon_zero(self):
        answer = terminal_bridge((), 1, (0, 1, 0), coordinate_contract="horizon0/v1")
        self.assertEqual(answer.controlled_kernels, ())
        self.assertEqual(answer.controlled_marginals, ((F(0), F(1), F(0)),))
        self.assertEqual(answer.kl_terms, ((F(1), F(1)),))
        self.assertEqual(answer.as_dict()["kl_decimal_display"], "0")
        self.assertEqual(answer.backward_messages[0][1], 1)
        with self.assertRaises(UnreachableTerminalSupport):
            terminal_bridge((), 1, (1, 0, 0), coordinate_contract="horizon0/v1")

    def test_positive_common_gauge_by_future_path_enumeration(self):
        kernels = fixture_three()
        target = (F(1,2), F(1,3), F(1,6))
        answer = terminal_bridge(kernels, 0, target, coordinate_contract="gauge/v1")
        scale = F(13,7)
        h_terminal = tuple(scale*x for x in answer.terminal_likelihood_ratio)
        reconstructed = []
        for t in range(len(kernels)+1):
            row = []
            for initial in range(3):
                suffix = path_law(kernels[t:], initial, 3)
                row.append(sum((mass*h_terminal[path[-1]]
                                for path, mass in suffix.items()), F(0)))
            reconstructed.append(tuple(row))
            self.assertEqual(tuple(row), tuple(scale*x for x in answer.backward_messages[t]))
        for t, kernel in enumerate(kernels):
            for i, row in enumerate(kernel):
                h = reconstructed[t][i]
                if h:
                    transformed = tuple(p*reconstructed[t+1][j]/h
                                        for j, p in enumerate(row))
                    self.assertEqual(transformed, answer.controlled_kernels[t][i])
        self.assertEqual(reconstructed[0][0], scale)
        METRICS["positive_common_gauge"] = {"scale": str(scale),
                                          "all_messages_exactly_scaled": True,
                                          "all_defined_transition_rows_identical": True}

    def test_mixed_initial_counterexample_exact(self):
        kernel = ((F(9,10), F(1,10)), (F(1,5), F(4,5)))
        initial = (F(1,2), F(1,2))
        target = (F(1,2), F(1,2))
        reference_end = tuple(sum(initial[i]*kernel[i][j] for i in range(2))
                              for j in range(2))
        terminal_h = tuple(target[j]/reference_end[j] for j in range(2))
        initial_h = tuple(sum(kernel[i][j]*terminal_h[j] for j in range(2))
                          for i in range(2))
        tilted = tuple(tuple(kernel[i][j]*terminal_h[j]/initial_h[i] for j in range(2))
                       for i in range(2))
        kept_initial_end = tuple(sum(initial[i]*tilted[i][j] for i in range(2))
                                 for j in range(2))
        global_tilt_initial = tuple(initial[i]*initial_h[i] for i in range(2))
        self.assertEqual(reference_end, (F(11,20), F(9,20)))
        self.assertEqual(terminal_h, (F(10,11), F(10,9)))
        self.assertEqual(initial_h, (F(92,99), F(106,99)))
        self.assertEqual(kept_initial_end[0], F(5121,9752))
        self.assertNotEqual(kept_initial_end, target)
        self.assertEqual(global_tilt_initial, (F(46,99), F(53,99)))
        self.assertNotEqual(global_tilt_initial, initial)
        self.assertEqual(tuple(sum(global_tilt_initial[i]*tilted[i][j] for i in range(2))
                               for j in range(2)), target)
        with self.assertRaises(ValueError):
            terminal_bridge((kernel,), initial, target, coordinate_contract="mixed/v1")
        # Aggregate endpoint support alone does not establish two-marginal feasibility.
        identity = ((F(1), F(0)), (F(0), F(1)))
        self.assertTrue(all(x > 0 for x in initial))
        hard_target = (F(1), F(0))
        reachable_without_initial_change = tuple(
            sum(initial[i]*identity[i][j] for i in range(2)) for j in range(2))
        self.assertNotEqual(reachable_without_initial_change, hard_target)
        METRICS["mixed_initial_counterexample"] = {
            "reference_terminal": list(map(str, reference_end)),
            "terminal_likelihood": list(map(str, terminal_h)),
            "initial_backward_message": list(map(str, initial_h)),
            "fixed_initial_wrong_terminal": list(map(str, kept_initial_end)),
            "global_tilt_changed_initial": list(map(str, global_tilt_initial)),
            "API_rejects_mixed_initial_input": True,
        }

    def test_seven_row_owner_message_shards_reversed_order(self):
        n, horizon = 7, 3
        kernels = fixture_dense(n, horizon)
        target = tuple(F(j+1, 28) for j in range(n))
        answer = terminal_bridge(kernels, 4, target, coordinate_contract="seven-row-owner/v1")
        order = tuple(reversed(range(n)))
        messages = [None]*(horizon+1)
        messages[-1] = answer.terminal_likelihood_ratio
        for t in range(horizon-1, -1, -1):
            row_owner_results = {}
            for owner in order:
                row_owner_results[owner] = sum(
                    (kernels[t][owner][j]*messages[t+1][j] for j in range(n)), F(0))
            messages[t] = tuple(row_owner_results[i] for i in range(n))
        self.assertEqual(tuple(messages), answer.backward_messages)
        distribution = tuple(F(i == 4) for i in range(n))
        for t in range(horizon):
            gathered = [F(0)]*n
            for owner in order:
                h = messages[t][owner]
                row = tuple(kernels[t][owner][j]*messages[t+1][j]/h for j in range(n))
                for j in range(n):
                    gathered[j] += distribution[owner]*row[j]
            distribution = tuple(gathered)
            self.assertEqual(distribution, answer.controlled_marginals[t+1])
        self.assertEqual(distribution, target)
        METRICS["row_owner_shards"] = {
            "row_owners": n, "horizon": horizon, "owner_order": list(order),
            "backward_row_tasks": n*horizon,
            "backward_dot_product_terms": n*n*horizon,
            "forward_edge_contributions": n*n*horizon,
            "backward_and_forward_reassembly_exact": True,
            "single_process_algebra_only": True,
            "physical_decentralization_or_speedup_measured": False,
        }

    def test_input_snapshot_and_precision_scope(self):
        answer = terminal_bridge(fixture_three(), 0, (F(1,2), F(1,3), F(1,6)),
                                 coordinate_contract="exact-state-index/utf8/甲")
        report = answer.as_dict()
        encoded = json.dumps(report["input"], sort_keys=True,
                             separators=(",", ":"), ensure_ascii=False).encode()
        self.assertEqual(report["input_sha256"], hashlib.sha256(encoded).hexdigest())
        self.assertFalse(report["kl_decimal_is_interval_bound"])
        self.assertFalse(report["source_authentication_established"])
        self.assertFalse(report["native_hia_execution"])
        self.assertFalse(report["llm_quality_or_training_speedup_measured"])
        self.assertFalse(report["arbitrary_fixed_initial_distribution_supported"])
        self.assertTrue(report["all_probabilities_exact_Fraction"])

    def test_exact_input_and_dimension_rejections(self):
        good = (((F(1,2), F(1,2)), (F(1,3), F(2,3))),)
        cases = [
            (good, True, (1,0), "contract"),
            (good, F(0), (1,0), "contract"),
            (good, -1, (1,0), "contract"),
            (good, 2, (1,0), "contract"),
            (good, 0, (0.5,0.5), "contract"),
            (good, 0, (True,0), "contract"),
            (good, 0, (-1,2), "contract"),
            (good, 0, (F(1,3),F(1,3)), "contract"),
            (good, 0, (), "contract"),
            (good, 0, (1,0), ""),
            (good, 0, (1,0), "   "),
            ((((F(1,2),F(1,2)),),), 0, (1,0), "contract"),
            ((((1,), (1,)),), 0, (1,0), "contract"),
            ((((F(1,2),F(1,3)), (0,1)),), 0, (1,0), "contract"),
            ((((0.5,0.5), (0,1)),), 0, (1,0), "contract"),
        ]
        for index, (kernels, initial, target, contract) in enumerate(cases):
            with self.subTest(case=index):
                with self.assertRaises(ValueError):
                    terminal_bridge(kernels, initial, target,
                                    coordinate_contract=contract)
        METRICS["invalid_input_cases"] = len(cases)

def main():
    here = Path(__file__).resolve().parent
    receipt_path = here/"FINITE_CELL_INDEPENDENT_RECEIPT.attempt1.json"
    if receipt_path.exists():
        raise RuntimeError("refusing to overwrite the first qualification receipt")
    before = {
        name: source_identity(here/name)
        for name in ("finite_cell_bridge.py", Path(__file__).name)
    }
    if before["finite_cell_bridge.py"]["git_blob_sha"] != FROZEN_CORE_GIT_SHA:
        raise RuntimeError("core bytes differ from independently reviewed source")
    buffer = io.StringIO()
    started = time.perf_counter()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(IndependentTerminalBridgeTests)
    result = unittest.TextTestRunner(stream=buffer, verbosity=2).run(suite)
    elapsed = time.perf_counter()-started
    after = {name: source_identity(here/name) for name in before}
    receipt = {
        "schema": "hepta.finite-cell-terminal-adapter.independent-qualification.v1",
        "attempt": 1,
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "successful": result.wasSuccessful(),
        "elapsed_seconds": elapsed,
        "python_version": sys.version,
        "platform": platform.platform(),
        "stdlib_only": True,
        "source_before": before, "source_after": after,
        "sources_unchanged": before == after,
        "source_proposal_blob": "28e3f09ab2e72c9e230cef61dfe7b5578372ad65",
        "source_actual_git_blob": FROZEN_CORE_GIT_SHA,
        "core_modified_by_independent_reviewer": False,
        "probability_and_symbolic_log_identities_exact": True,
        "decimal_log_diagnostics_are_interval_bounds": False,
        "physical_decentralized_execution": False,
        "native_hia_execution": False,
        "llm_fit_or_task_gain_observed": False,
        "metrics": METRICS, "unittest_output": buffer.getvalue(),
        "failure_details": [{"test": str(t), "traceback": detail}
                            for t, detail in result.failures],
        "error_details": [{"test": str(t), "traceback": detail}
                          for t, detail in result.errors],
    }
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False)+"\n")
    (here/"SOURCE_FREEZE.json").write_text(
        json.dumps({"before": before, "after": after, "unchanged": before == after},
                   indent=2, ensure_ascii=False)+"\n")
    print(buffer.getvalue(), end="")
    print(json.dumps({
        "receipt": str(receipt_path), "tests_run": result.testsRun,
        "successful": result.wasSuccessful(), "failures": len(result.failures),
        "errors": len(result.errors), "elapsed_seconds": elapsed,
        "sources_unchanged": before == after,
    }, ensure_ascii=False))
    return 0 if result.wasSuccessful() and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
