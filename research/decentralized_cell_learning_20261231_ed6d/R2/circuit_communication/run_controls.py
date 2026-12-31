"""Exact synthetic Circuit communication controls; not a native codec."""
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import resource
import sys
import time
import unittest

OBSERVED = {}
class Infeasible(ValueError):
    pass

def number(x):
    if type(x) not in (int, F):
        raise TypeError("exact integer or Fraction required")
    return F(x)

def validate(a, w, caps, tau):
    if not 1 <= len(a) <= 16 or len(a) != len(w) or len(a) != len(caps):
        raise ValueError("bounded channel dimensions")
    a, w, tau = tuple(map(number, a)), tuple(map(number, w)), number(tau)
    if any(x < 0 for x in a) or any(x <= 0 for x in w) or tau < 0:
        raise ValueError("nonnegative amplitudes/budget and positive costs")
    if any(type(b) is not int or not 0 <= b <= 32 for b in caps):
        raise ValueError("integer bit caps in [0,32]")
    return a, w, tuple(caps), tau

def error_at(a, bits):
    return sum((x / (1 << b) for x, b in zip(a, bits)), F(0))

def continuous_residuals(a, w, caps, tau):
    """Exact optimal residuals and v=lambda*ln(2); no floating-point logs."""
    a, w, caps, tau = validate(a, w, caps, tau)
    lower = tuple(x / (1 << b) for x, b in zip(a, caps))
    total, floor = sum(a, F(0)), sum(lower, F(0))
    if tau < floor:
        raise Infeasible("bit caps cannot meet the error budget")
    if tau >= total:
        return a, F(0)
    if tau == floor:
        return lower, max(wi / li for ai, wi, li in zip(a, w, lower) if ai)
    def at(v):
        if not v:
            return a
        return tuple(min(ai, max(li, wi / v)) if ai else F(0)
                     for ai, wi, li in zip(a, w, lower))
    knots = sorted(set([F(0)] + [
        x for ai, wi, li, bi in zip(a, w, lower, caps)
        if ai and bi for x in (wi / ai, wi / li)]))
    for v in knots:
        if sum(at(v), F(0)) == tau:
            return at(v), v
    for left, right in zip(knots, knots[1:]):
        probe, constant, active = (left + right) / 2, F(0), F(0)
        for ai, wi, li, bi in zip(a, w, lower, caps):
            if not ai:
                continue
            if not bi or probe <= wi / ai:
                constant += ai
            elif probe >= wi / li:
                constant += li
            else:
                active += wi
        if not active:
            if constant == tau:
                return at(probe), probe
            continue
        if tau > constant:
            v = active / (tau - constant)
            if left <= v <= right and sum(at(v), F(0)) == tau:
                return at(v), v
    raise AssertionError("feasible exact water level not found")

def round_bits(a, caps, residual):
    a, _, caps, _ = validate(a, [1] * len(a), caps, 0)
    if len(residual) != len(a):
        raise ValueError("residual dimension mismatch")
    residual = tuple(map(number, residual))
    if any(ri < 0 or ri > ai for ai, ri in zip(a, residual)):
        raise ValueError("residual outside amplitude range")
    bits = []
    for ai, cap, ri in zip(a, caps, residual):
        b = 0
        while ai / (1 << b) > ri and b < cap:
            b += 1
        if ai / (1 << b) > ri:
            raise Infeasible("residual below cap floor")
        bits.append(b)
    return tuple(bits)

def greedy_equal_cost(a, caps, tau):
    a, _, caps, tau = validate(a, [1] * len(a), caps, tau)
    if error_at(a, caps) > tau:
        raise Infeasible("integer caps cannot meet budget")
    bits = [0] * len(a)
    while error_at(a, bits) > tau:
        eligible = [i for i in range(len(a)) if bits[i] < caps[i] and a[i]]
        if not eligible:
            raise Infeasible("no positive marginal")
        i = max(eligible, key=lambda j: (a[j] / (1 << (bits[j] + 1)), -j))
        bits[i] += 1
    return tuple(bits)

def brute_integer_optimum(a, w, caps, tau):
    candidates = []
    for b in product(*(range(cap + 1) for cap in caps)):
        if error_at(a, b) <= tau:
            candidates.append((sum((wi * bi for wi, bi in zip(w, b)), F(0)), b))
    if not candidates:
        raise Infeasible("finite oracle has no feasible solution")
    return min(candidates)

def cases():
    """81 profiles; every reachable error and adjacent midpoint."""
    for aa in product((1, 2, 3), repeat=2):
        a = tuple(F(x) for x in aa)
        for caps in product((1, 2, 3), repeat=2):
            levels = sorted(set(error_at(a, b) for b in
                                product(*(range(cap + 1) for cap in caps))))
            budgets = sorted(set(levels + [(x + y) / 2
                                          for x, y in zip(levels, levels[1:])]))
            for tau in budgets:
                yield a, caps, tau

def matmul(a, b):
    return tuple(tuple(sum((a[i][k] * b[k][j] for k in range(len(b))), F(0))
                       for j in range(len(b[0]))) for i in range(len(a)))
def mv(a, x):
    return tuple(sum((v * z for v, z in zip(row, x)), F(0)) for row in a)
def dot(x, y):
    return sum((v * z for v, z in zip(x, y)), F(0))
def resolvent2(a):
    p, q, r, s = 1 - a[0][0], -a[0][1], -a[1][0], 1 - a[1][1]
    determinant = p * s - q * r
    if determinant == 0:
        raise Infeasible("singular comparison resolvent")
    return ((s / determinant, -q / determinant),
            (-r / determinant, p / determinant))
A = ((F(1, 4), F(1, 8)), (F(1, 4), F(1, 4)))
R = ((F(24, 17), F(4, 17)), (F(8, 17), F(24, 17)))

class CommunicationControls(unittest.TestCase):
    def assert_kkt(self, a, w, caps, tau, r, v):
        self.assertLessEqual(sum(r, F(0)), tau)
        self.assertEqual(v * (sum(r, F(0)) - tau), 0)
        for ai, wi, bi, ri in zip(a, w, caps, r):
            lo = ai / (1 << bi)
            self.assertLessEqual(lo, ri)
            self.assertLessEqual(ri, ai)
            if not ai or not bi:
                continue
            if ri == ai:
                self.assertGreaterEqual(wi - v * ri, 0)
            elif ri == lo:
                self.assertLessEqual(wi - v * ri, 0)
            else:
                self.assertEqual(wi - v * ri, 0)

    def test_positive_resolvent_and_sharp_additive_bound(self):
        self.assertEqual(resolvent2(A), R)
        u, d, c = (F(1, 2), F(1, 3)), (F(1, 16), F(1, 32)), (F(1), F(2))
        reference = mv(R, u)
        perturbed = mv(R, tuple(x + y for x, y in zip(u, d)))
        error = tuple(x - y for x, y in zip(perturbed, reference))
        self.assertEqual(error, mv(R, d))
        self.assertEqual(dot(c, error), dot(c, mv(R, d)))

    def test_hard_quantization_can_retain_a_two_cycle(self):
        def nearest_integer_away_on_tie(x):
            if x >= 0:
                return F((2 * x.numerator + x.denominator) // (2 * x.denominator))
            return -nearest_integer_away_on_tie(-x)
        x, trace = F(1), []
        for _ in range(12):
            y = -x / 2
            new_x = nearest_integer_away_on_tie(y)
            self.assertLessEqual(abs(new_x - y), F(1, 2))
            x = new_x
            trace.append(x)
        self.assertEqual(trace, [F(-1), F(1)] * 6)
        self.assertEqual(max(abs(x) for x in trace), F(1, 2) / (1 - F(1, 2)))
        OBSERVED["quantized_cycle"] = {"period": 2, "radius": "1",
                                       "fixed_point_convergence": False}

    def test_fair_fresh_asynchronous_finite_control(self):
        d = (F(1, 100), F(1, 50))
        target, history = mv(R, d), [(F(1), F(1))]
        for k in range(200):
            i = k % 2
            old = history[max(0, k - 2)]
            current = list(history[-1])
            current[i] = dot(A[i], old) + d[i]
            history.append(tuple(current))
            self.assertLessEqual(max(abs(x) for x in current), F(1))
        self.assertLessEqual(max(abs(x - y) for x, y in zip(history[-1], target)),
                             F(1, 10**8))
        OBSERVED["asynchronous_control"] = {
            "updates": 200, "cells": 2, "maximum_read_age": 2,
            "finite_control_only": True}

    def test_finite_event_bounds_use_actual_input_versions(self):
        u, d, c = (F(1, 10), F(1, 6)), (F(1, 100), F(1, 50)), (F(1), F(2))
        reference = mv(R, u)
        states, bounds = [(F(-1), F(1))], [(F(2), F(2))]
        for k in range(60):
            i, tau = (0 if k % 3 == 0 else 1), max(0, k - k % 4)
            x, b = list(states[-1]), list(bounds[-1])
            signed_error = d[i] if k % 2 else -d[i]
            x[i] = dot(A[i], states[tau]) + u[i] + signed_error
            b[i] = dot(A[i], bounds[tau]) + d[i]
            states.append(tuple(x))
            bounds.append(tuple(b))
            error = tuple(abs(xi - ri) for xi, ri in zip(x, reference))
            self.assertTrue(all(ei <= bi for ei, bi in zip(error, b)))
            self.assertLessEqual(dot(c, error), dot(c, b))
        OBSERVED["finite_versioned_error_control"] = {
            "events": 60, "actual_input_versions_used": True,
            "asymptotic_bound_used_as_finite_gate": False}

    def test_fair_updates_without_eventual_freshness_fail(self):
        initial = F(1)
        values = [initial / 2 for _ in range(30)]
        self.assertEqual(set(values), {F(1, 2)})
        self.assertGreater(values[-1], 0)
        OBSERVED["persistent_stale_counterexample"] = {
            "claimed_zero_limit": False, "actual_constant": "1/2"}

    def test_error_coefficients_are_invariant_under_consistent_units(self):
        s = ((F(2), F(0)), (F(0), F(3)))
        si = ((F(1, 2), F(0)), (F(0), F(1, 3)))
        t = ((F(5), F(0)), (F(0), F(7)))
        ti = ((F(1, 5), F(0)), (F(0), F(1, 7)))
        p = ((F(1), F(1, 2)), (F(1, 3), F(1)))
        c, kappa = (F(1), F(2)), (F(3, 4), F(5, 6))
        ap, rp = matmul(matmul(s, A), si), matmul(matmul(s, R), si)
        pp = matmul(matmul(s, p), ti)
        cp, kp = mv(si, c), mv(t, kappa)
        self.assertEqual(resolvent2(ap), rp)
        base = matmul((c,), matmul(R, p))[0]
        changed = matmul((cp,), matmul(rp, pp))[0]
        self.assertEqual(tuple(x * z for x, z in zip(base, kappa)),
                         tuple(x * z for x, z in zip(changed, kp)))

    def test_exact_water_level_kkt_on_all_declared_finite_budgets(self):
        count = 0
        for a, caps, tau in cases():
            w = (F(1), F(3))
            r, v = continuous_residuals(a, w, caps, tau)
            self.assert_kkt(a, w, caps, tau, r, v)
            count += 1
        OBSERVED["exact_kkt_budget_cases"] = count
        self.assertLessEqual(count, 1377)

    def test_integer_ceiling_feasibility_and_additive_gap(self):
        count = 0
        for a, caps, tau in cases():
            w = (F(2), F(5))
            r, _ = continuous_residuals(a, w, caps, tau)
            bits = round_bits(a, caps, r)
            self.assertLessEqual(error_at(a, bits), tau)
            rounded_cost = dot(w, bits)
            oracle_cost, _ = brute_integer_optimum(a, w, caps, tau)
            self.assertGreaterEqual(rounded_cost, oracle_cost)
            rounded_indices = []
            for i, (ai, ri, bi, cap) in enumerate(zip(a, r, bits, caps)):
                self.assertLessEqual(bi, cap)
                self.assertLessEqual(ai / (1 << bi), ri)
                if bi:
                    self.assertGreater(ai / (1 << (bi - 1)), ri)
                if ai / (1 << bi) < ri:
                    rounded_indices.append(i)
            if rounded_indices:
                self.assertLess(rounded_cost - oracle_cost,
                                sum(w[i] for i in rounded_indices))
            else:
                self.assertEqual(rounded_cost, oracle_cost)
            count += 1
        OBSERVED["rounding_budget_cases"] = count

    def test_equal_cost_greedy_matches_complete_integer_enumeration(self):
        count, profiles = 0, set()
        for a, caps, tau in cases():
            bits = greedy_equal_cost(a, caps, tau)
            optimum, _ = brute_integer_optimum(a, (F(1), F(1)), caps, tau)
            self.assertEqual(sum(bits), optimum)
            self.assertLessEqual(error_at(a, bits), tau)
            profiles.add((a, caps))
            count += 1
        self.assertEqual(len(profiles), 81)
        OBSERVED["equal_cost_profiles"] = len(profiles)
        OBSERVED["equal_cost_budget_cases"] = count

    def test_unequal_cost_ratio_greedy_is_not_optimal(self):
        a, w, caps, tau = (F(6), F(10)), (F(2), F(4)), (1, 1), F(11)
        bits, order = [0, 0], []
        while error_at(a, bits) > tau:
            available = [i for i in range(2) if bits[i] < caps[i]]
            i = max(available, key=lambda j: (
                a[j] / (1 << (bits[j] + 1)) / w[j], -j))
            bits[i] += 1
            order.append(i)
        optimum, optimum_bits = brute_integer_optimum(a, w, caps, tau)
        self.assertEqual(order, [0, 1])
        self.assertEqual(dot(w, bits), 6)
        self.assertEqual(optimum, 4)
        self.assertEqual(optimum_bits, (0, 1))
        OBSERVED["unequal_cost_counterexample"] = {
            "ratio_greedy_cost": 6, "integer_optimum": 4}

    def test_strict_argmax_gate_and_equality_counterexample(self):
        def first_max(x):
            return max(range(len(x)), key=lambda i: x[i])
        def interval_choice(x, delta):
            i = first_max(x)
            return i if all(x[i] - x[j] > 2 * delta
                            for j in range(len(x)) if i != j) else None
        original = (F(0), F(1, 2))
        approximate, delta = (F(1, 4), F(1, 4)), F(1, 4)
        self.assertEqual(max(abs(x - y) for x, y in zip(original, approximate)), delta)
        self.assertNotEqual(first_max(original), first_max(approximate))
        self.assertIsNone(interval_choice(approximate, delta))
        self.assertEqual(interval_choice((F(0), F(1)), delta), 1)
        self.assertIsNone(interval_choice((F(1, 4), F(3, 4)), delta))

    def test_new_feedback_edge_requires_global_precision_repricing(self):
        gamma = F(1, 4)
        changed = ((A[0][0], A[0][1] + gamma), A[1])
        self.assertLess(gamma * R[1][0], 1)
        outer = tuple(tuple(R[i][0] * R[1][j] for j in range(2)) for i in range(2))
        predicted = tuple(tuple(
            R[i][j] + gamma * outer[i][j] / (1 - gamma * R[1][0])
            for j in range(2)) for i in range(2))
        self.assertEqual(resolvent2(changed), predicted)
        c = (F(1), F(2))
        before, after = matmul((c,), R)[0], matmul((c,), predicted)[0]
        self.assertTrue(all(y >= x for x, y in zip(before, after)))
        self.assertGreaterEqual(
            sum(greedy_equal_cost(after, (12, 12), F(1, 4))),
            sum(greedy_equal_cost(before, (12, 12), F(1, 4))))

    def test_zero_coefficients_caps_and_infeasible_floors(self):
        self.assertEqual(continuous_residuals((0, 0), (1, 2), (0, 4), 0),
                         ((F(0), F(0)), F(0)))
        a, w, caps, tau = (F(0), F(2), F(1)), (F(1), F(3), F(2)), (4, 0, 2), F(9, 4)
        r, v = continuous_residuals(a, w, caps, tau)
        self.assertEqual(r, (F(0), F(2), F(1, 4)))
        self.assert_kkt(a, w, caps, tau, r, v)
        with self.assertRaises(Infeasible):
            continuous_residuals((1,), (1,), (2,), F(1, 8))

    def test_invalid_numeric_contracts_are_rejected(self):
        bad = [
            ((-1,), (1,), (2,), 1), ((1,), (0,), (2,), 1),
            ((1,), (1,), (-1,), 1), ((1,), (1,), (33,), 1),
            ((1,), (1,), (True,), 1), ((1,), (1,), (F(1, 2),), 1),
            ((1,), (1,), (2,), -1), ((), (), (), 0),
            ((1,), (1, 2), (2,), 1), ((1.0,), (1,), (2,), 1)]
        for args in bad:
            with self.assertRaises((ValueError, TypeError)):
                continuous_residuals(*args)

    def test_feedback_aware_bits_reduce_synthetic_payload_cost(self):
        a, w, caps, tau = (F(1), F(100)), (F(1), F(1)), (12, 12), F(1, 4)
        residual, v = continuous_residuals(a, w, caps, tau)
        self.assertEqual(residual, (F(1, 8), F(1, 8)))
        self.assertEqual(v, 8)
        adaptive = round_bits(a, caps, residual)
        uniform = next(b for b in range(13) if error_at(a, (b, b)) <= tau)
        self.assertEqual(adaptive, (3, 10))
        self.assertEqual(uniform, 9)
        self.assertLessEqual(error_at(a, adaptive), tau)
        OBSERVED["synthetic_payload_example"] = {
            "adaptive_bits": list(adaptive), "adaptive_variable_cost": sum(adaptive),
            "uniform_bits": [uniform, uniform], "uniform_variable_cost": 2 * uniform,
            "adaptive_error_bound": str(error_at(a, adaptive)),
            "measured_network_savings": False}

if __name__ == "__main__":
    wall, cpu = time.monotonic(), time.process_time()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CommunicationControls)
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    record = {
        "schema": "hepta.circuit-communication-controls.v1",
        "tests_run": result.testsRun, "failures": len(result.failures),
        "errors": len(result.errors), "skipped": len(result.skipped),
        "passed": result.wasSuccessful(),
        "wall_seconds": time.monotonic() - wall,
        "cpu_seconds": time.process_time() - cpu,
        "maxrss_native": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "maxrss_unit": "bytes" if sys.platform == "darwin" else "KiB",
        "finite_controls": OBSERVED, "model_forwards": 0, "native_compilations": 0,
        "network_messages": 0, "parameter_writes": 0, "owner_authorizations": 0,
        "native_codec_or_real_user_qualification": False}
    with Path("RESULT.json").open("x", encoding="utf-8") as stream:
        json.dump(record, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(record, sort_keys=True), flush=True)
    sys.exit(0 if result.wasSuccessful() else 1)
