"""Independent latent-path enumeration and integer-shadow qualification.

These are functional/numeric checks, not a new scientific evaluation split.
The scalar evaluator below deliberately does not use kernel transitions.
"""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import time
import unittest

import numpy as np

from belief_kernel import (Q, COST_Q24, action_views, error_step, moment_step,
                           moment_step_q24, quantize_probability,
                           risk_error_bound, risk_scores, risk_scores_q24)


def scalar_transition(state, event, payload):
    first_valid, first, last_valid, last = state
    if event == 0:
        return state
    if event == 2:
        return False, 0, False, 0
    return True, first if first_valid else payload, True, payload


def enumerate_paths(probabilities, payloads):
    outcomes = []
    for events in product(range(3), repeat=len(payloads)):
        probability, state = F(1), (False, 0, False, 0)
        for t, event in enumerate(events):
            probability *= F(int(probabilities[t, event]), Q)
            state = scalar_transition(state, event, int(payloads[t]))
        if probability:
            outcomes.append((probability, state))
    assert sum(weight for weight, _ in outcomes) == 1
    return outcomes


def independent_moments(outcomes):
    answer = [[F(0) for _ in range(3)] for _ in range(2)]
    for weight, state in outcomes:
        for slot in range(2):
            valid, code = state[2 * slot:2 * slot + 2]
            zero_filled = F(code, 2048) if valid else F(0)
            answer[slot][0] += weight * int(valid)
            answer[slot][1] += weight * zero_filled
            answer[slot][2] += weight * zero_filled ** 2
    return answer


def independent_risk(outcomes, own, payload, action):
    result = scalar_transition(own, action, payload)
    loss = F(0)
    for weight, target in outcomes:
        path_loss = F(0)
        for slot in range(2):
            y, a = result[2 * slot:2 * slot + 2]
            valid, code = target[2 * slot:2 * slot + 2]
            path_loss += F((int(y) * a - int(valid) * code) ** 2, 2048 ** 2)
            path_loss += int(y != valid)
        loss += weight * path_loss / 10
    calls = (2, 4 + int(not own[0]), 4)[action]
    return loss + F(COST_Q24 * calls, Q * 5)


class BeliefKernelChecks(unittest.TestCase):
    def test_independent_exact_path_enumeration(self):
        rng = np.random.default_rng(970021)
        for case in range(12):
            probabilities = quantize_probability(rng.dirichlet([.5, .5, .5], size=6))
            payloads = rng.integers(-2048, 2049, size=6)
            if case == 0:
                probabilities = np.eye(3, dtype=np.int64)[[0, 1, 1, 2, 1, 0]] * Q
                payloads = np.array([0, 2048, -2048, 0, 0, -2048])
            exact_float = np.zeros((1, 2, 3))
            integer = np.zeros((1, 2, 3), dtype=np.int64)
            bound = np.zeros_like(exact_float)
            own = (False, 0, False, 0)
            for t in range(6):
                p, x = probabilities[t:t + 1], payloads[t:t + 1]
                exact_float = moment_step(exact_float, p / Q, x)
                integer = moment_step_q24(integer, p, x)
                bound = error_step(bound, p, x)
                outcomes = enumerate_paths(probabilities[:t + 1], payloads[:t + 1])
                oracle = independent_moments(outcomes)
                oracle_float = np.array([[float(v) for v in slot] for slot in oracle])
                np.testing.assert_allclose(exact_float[0], oracle_float, rtol=0, atol=8e-15)
                for slot, component in product(range(2), range(3)):
                    error = abs(F(int(integer[0, slot, component]), Q) - oracle[slot][component])
                    self.assertLessEqual(float(error), bound[0, slot, component])
                values = np.array([[own[1], own[3]]], dtype=np.int64)
                flags = np.array([[own[0], own[2]]], dtype=np.bool_)
                risks = risk_scores(exact_float, values, flags, x)[0]
                qrisks = risk_scores_q24(integer, values, flags, x)[0]
                rbound = risk_error_bound(bound)[0]
                for action in range(3):
                    oracle_risk = independent_risk(outcomes, own, int(x[0]), action)
                    self.assertAlmostEqual(risks[action], float(oracle_risk), places=14)
                    self.assertLessEqual(abs(float(F(int(qrisks[action]), Q) - oracle_risk)), rbound)
                action = int(np.argmin(risks))
                self.assertEqual(action, min(range(3), key=lambda a: independent_risk(outcomes, own, int(x[0]), a)))
                own = scalar_transition(own, action, int(x[0]))

    def test_integer_rejects_out_of_domain_without_clipping(self):
        m, p = np.zeros((1, 2, 3), dtype=np.int64), np.array([[Q, 0, 0]])
        for bad in (np.array([2049]), np.array([-2049]),
                    np.array([2 ** 64 - 1], dtype=np.uint64),
                    np.array([-2 ** 63], dtype=np.int64), np.array([.5])):
            with self.assertRaises(ValueError):
                moment_step_q24(m, p, bad)
        for bad in (-2 ** 63, 2 * Q + 1):
            state = m.copy()
            state[0, 0, 1] = bad
            with self.assertRaises(ValueError):
                moment_step_q24(state, p, np.array([0]))

    def test_exact_endpoints_and_valid_zero(self):
        m = np.zeros((1, 2, 3), dtype=np.int64)
        for code in (-2048, 0, 2048):
            actual = moment_step_q24(m, np.array([[0, Q, 0]]), np.array([code]))
            expected = np.array([Q, code * 8192, code * code * 4])
            np.testing.assert_array_equal(actual[0, 0], expected)
            np.testing.assert_array_equal(actual[0, 1], expected)
        reset = moment_step_q24(actual, np.array([[0, 0, Q]]), np.array([2048]))
        np.testing.assert_array_equal(reset, m)

    def test_conditional_independence_is_necessary(self):
        # Old slot is empty with probability 1/2 and contains +1 otherwise.
        # WRITE occurs iff empty, payload=-1. Event and old state are dependent.
        actual_joint = [(F(1, 2), (True, -2048, True, -2048)),
                        (F(1, 2), (True, 2048, True, 2048))]
        marginal_prior = np.full((1, 2, 3), .5)
        factorized = moment_step(marginal_prior, np.array([[.5, .5, 0.]]), np.array([-2048]))
        exact_joint = independent_moments(actual_joint)
        self.assertEqual(exact_joint[0][0], 1)
        self.assertEqual(exact_joint[0][1], 0)
        self.assertEqual(factorized[0, 0, 0], .75)
        self.assertEqual(factorized[0, 0, 1], .25)

    def test_prefix_causality(self):
        rng = np.random.default_rng(970022)
        p = quantize_probability(rng.dirichlet([2., 1., .2], size=20))
        x = rng.integers(-2048, 2049, size=20)
        altered_p, altered_x = p.copy(), x.copy()
        altered_p[10:] = np.array([0, 0, Q])
        altered_x[10:] *= -1
        def run(probabilities, payloads):
            moment = np.zeros((1, 2, 3), dtype=np.int64)
            values, flags = np.zeros((1, 2), dtype=np.int64), np.zeros((1, 2), dtype=bool)
            trace = []
            for probability, payload in zip(probabilities, payloads):
                moment = moment_step_q24(moment, probability[None], np.array([payload]))
                action = int(risk_scores_q24(moment, values, flags, np.array([payload]))[0].argmin())
                candidates, valid, _ = action_views(values, flags, np.array([payload]))
                values, flags = candidates[:, action], valid[:, action]
                trace.append((action, moment.copy(), values.copy(), flags.copy()))
            return trace
        left, right = run(p, x), run(altered_p, altered_x)
        for a, b in zip(left[:10], right[:10]):
            for field_a, field_b in zip(a, b):
                np.testing.assert_array_equal(field_a, field_b)


def long_numeric_qualification():
    rng = np.random.default_rng(970023)
    batch, horizon = 32, 512
    floating = np.zeros((batch, 2, 3))
    integer = np.zeros((batch, 2, 3), dtype=np.int64)
    bound = np.zeros_like(floating)
    values, flags = np.zeros((batch, 2), dtype=np.int64), np.zeros((batch, 2), dtype=bool)
    max_moment_error = max_risk_error = max_bound = 0.
    decisions_different = ambiguous_decisions = certified_gap_decisions = 0
    projected_calls = 0
    for t in range(horizon):
        p = quantize_probability(rng.dirichlet([3., 1., .2], size=batch))
        # Include no-reset retention and exact edges for numerical stress.
        p[0] = [Q, 0, 0] if t else [0, Q, 0]
        p[1] = [Q - 1, 1, 0]
        x = rng.integers(-2048, 2049, size=batch)
        x[:3] = [-2048, 2048, 0]
        floating = moment_step(floating, p / Q, x)
        integer = moment_step_q24(integer, p, x)
        bound = error_step(bound, p, x)
        moment_error = np.abs(floating - integer / Q)
        assert np.all(moment_error <= bound), (t, "moment bound violation")
        fr = risk_scores(floating, values, flags, x)
        qr = risk_scores_q24(integer, values, flags, x) / Q
        rb = risk_error_bound(bound)
        assert np.all(np.abs(fr - qr) <= rb[:, None]), (t, "risk bound violation")
        qchoice, fchoice = qr.argmin(axis=1), fr.argmin(axis=1)
        sorted_q = np.sort(qr, axis=1)
        separated = sorted_q[:, 1] - sorted_q[:, 0] > 2 * rb
        assert np.all(qchoice[separated] == fchoice[separated])
        certified_gap_decisions += int(separated.sum())
        ambiguous_decisions += int((~separated).sum())
        decisions_different += int((qchoice != fchoice).sum())
        candidates, valid, calls = action_views(values, flags, x)
        values, flags = candidates[np.arange(batch), qchoice], valid[np.arange(batch), qchoice]
        projected_calls += int(calls[np.arange(batch), qchoice].sum())
        max_moment_error = max(max_moment_error, float(moment_error.max()))
        max_risk_error = max(max_risk_error, float(np.abs(fr - qr).max()))
        max_bound = max(max_bound, float(rb.max()))
    return {"qualification_seed": 970023, "sequences": batch, "horizon": horizon,
            "decisions": batch * horizon, "max_moment_abs_error": max_moment_error,
            "max_risk_abs_error": max_risk_error, "max_risk_abs_bound": max_bound,
            "gap_proven_decisions": certified_gap_decisions,
            "numerically_ambiguous_decisions": ambiguous_decisions,
            "integer_float_choice_differences": decisions_different,
            "projected_mem_calls": projected_calls, "actual_native_calls": 0,
            "scientific_evaluation": False}


if __name__ == "__main__":
    start, cpu_start = time.perf_counter(), time.process_time()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(BeliefKernelChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    qualification = long_numeric_qualification() if result.wasSuccessful() else None
    report = {"schema": "hepta-state-risk-qualification-v1", "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors),
              "numeric_qualification": qualification,
              "wall_seconds": time.perf_counter() - start,
              "cpu_seconds": time.process_time() - cpu_start}
    Path("qualification_result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
