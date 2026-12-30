"""Frozen finite controls for asynchronous Cell tracking and useful-work gates.

No production module, model, source owner, trainer or network is imported.
Synthetic affine, clipped and Q24 row evaluations are counted separately.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import os
import stat

ZERO = Fraction(0)
ONE = Fraction(1)
MAX_INPUT = 262144
MAX_RESULT = 2097152
MAX_BITS = 4096
MAX_CHECKS = 4096
MAX_SYNTHETIC = 4096
SCHEMA = "hepta.async-cell-circuit-admission-prospective-input.v1"


def fraction(text):
    if type(text) is not str or len(text) > 128:
        raise ValueError("bounded canonical rational string required")
    if re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?", text) is None:
        raise ValueError("rational syntax")
    value = Fraction(text)
    if str(value) != text or max(value.numerator.bit_length(), value.denominator.bit_length()) > 128:
        raise ValueError("canonical bounded rational required")
    return value


def vector(values):
    return tuple(fraction(value) for value in values)


def matrix(values):
    return tuple(vector(row) for row in values)


def dot(left, right):
    if len(left) != len(right):
        raise ValueError("dot-product shape")
    return sum((a * b for a, b in zip(left, right, strict=True)), ZERO)


def mv(a, x):
    return tuple(dot(row, x) for row in a)


def mm(a, b):
    if len(a) != len(b) or any(len(row) != len(a) for row in (*a, *b)):
        raise ValueError("square matrix shape")
    return tuple(tuple(sum((a[i][k] * b[k][j] for k in range(len(a))), ZERO)
                       for j in range(len(a))) for i in range(len(a)))


def identity(n):
    return tuple(tuple(Fraction(i == j) for j in range(n)) for i in range(n))


def distance(x, y, weights):
    return max(abs(a - b) / w for a, b, w in zip(x, y, weights, strict=True))


def primitive(value):
    if isinstance(value, Fraction):
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > MAX_BITS:
            raise ValueError("intermediate rational bit cap")
        return str(value)
    if isinstance(value, dict):
        return {str(k): primitive(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [primitive(v) for v in value]
    if value is None or type(value) in (int, str, bool):
        return value
    raise TypeError("unexpected result type")


def json_bytes(value):
    return (json.dumps(primitive(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(path, value):
    raw = json_bytes(value)
    if len(raw) > MAX_RESULT:
        raise ValueError("result byte cap")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def read_raw(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= MAX_INPUT:
            raise ValueError("bounded regular source file required")
        raw = bytearray()
        while len(raw) <= before.st_size:
            block = os.read(fd, min(65536, before.st_size + 1 - len(raw)))
            if not block:
                break
            raw.extend(block)
        after = os.fstat(fd)
        key = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
        if key(before) != key(after) or len(raw) != before.st_size:
            raise ValueError("source changed during read")
        return bytes(raw)
    finally:
        os.close(fd)


def read_new_input(path):
    raw = read_raw(path)
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("JSON noninteger numerical literal: " + value)
    return raw, json.loads(raw, object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


class Controls:
    def __init__(self, inputs):
        self.inputs = inputs
        self.checks = []
        self.results = {}
        self.counts = {"synthetic_affine_block_updates": 0,
                       "synthetic_clipped_block_updates": 0,
                       "synthetic_q24_row_evaluations": 0,
                       "synthetic_pipeline_block_evaluations": 0}

    def count(self, kind, amount=1):
        self.counts[kind] += amount
        if sum(self.counts.values()) > MAX_SYNTHETIC:
            raise ValueError("synthetic evaluation count cap")

    def check(self, case, claim, condition, detail=None):
        if len(self.checks) >= MAX_CHECKS:
            raise ValueError("check count cap")
        self.checks.append({"case": case, "claim": claim,
                            "passed": bool(condition), "detail": primitive(detail)})

    def expected(self, case, name, actual, expected):
        self.check(case, name, actual == expected, {"actual": actual, "expected": expected})

    def dag(self, case):
        name = case["id"]
        a, d, radii = matrix(case["A"]), vector(case["d"]), vector(case["domain_radii"])
        n = len(d)
        if not 1 <= n <= 3 or any(len(row) != n for row in a):
            raise ValueError("bounded DAG shape")
        self.check(name, "strict topological lower triangle",
                   all(a[i][j] == 0 for i in range(n) for j in range(i, n)))
        self.check(name, "nonnegative gains and additive errors",
                   all(x >= 0 for row in a for x in row) and all(x >= 0 for x in d))
        self.check(name, "whole product-domain self maps",
                   all(dot(tuple(abs(x) for x in a[i]), radii) + d[i] <= radii[i] for i in range(n)))
        power, path_sum = identity(n), [ZERO] * n
        for _ in range(n):
            term = mv(power, d)
            path_sum = [x + y for x, y in zip(path_sum, term, strict=True)]
            power = mm(power, a)
        self.check(name, "finite nilpotent power",
                   case["expected_nilpotent_power"] == n and all(x == 0 for row in power for x in row))
        actual = [ZERO] * n
        for i in range(n):
            actual[i] = d[i] + dot(a[i], actual)
            self.count("synthetic_affine_block_updates")
        self.expected(name, "path sum independently equals actual topological execution",
                      tuple(actual), tuple(path_sum))
        self.expected(name, "frozen exact attained errors", tuple(actual), vector(case["expected_errors"]))
        return {"actual": actual, "path_sum": path_sum, "nilpotent_power": n}

    def affine(self, case):
        name = case["id"]
        a, weights = matrix(case["A"]), vector(case["v"])
        initial = vector(case["initial"])
        base, direction = vector(case["reference_base"]), vector(case["reference_direction"])
        perturbation = vector(case["perturbation"])
        q, speed, radius = (fraction(case[key]) for key in ("q", "reference_speed", "domain_radius"))
        d, b, steps, peak = (case[key] for key in ("D", "B", "steps", "triangle_peak"))
        schedule = tuple(case["schedule"])
        n = len(initial)
        if not (1 <= n <= 3 and 0 <= d <= 8 and 1 <= b <= 8
                and b <= steps <= 96 and 1 <= peak <= 16
                and len(schedule) in range(1, 9) and all(type(i) is int and 0 <= i < n for i in schedule)):
            raise ValueError("finite asynchronous shape")
        if any(len(row) != n for row in a) or any(len(x) != n for x in (weights, base, direction, perturbation)):
            raise ValueError("affine vector shape")
        self.check(name, "common positive weighted contraction", 0 <= q < 1
            and all(w > 0 for w in weights) and all(x >= 0 for row in a for x in row)
            and all(x <= q * w for x, w in zip(mv(a, weights), weights, strict=True)))
        if not 0 <= q < 1 or any(w <= 0 for w in weights):
            raise ValueError("inapplicable contraction inputs")
        if case["read_delay_rule"] != "(slot + 2 * coordinate) mod (D + 1)" or case["perturbation_sign"] != "(-1)^slot":
            raise ValueError("frozen execution rule changed")
        def target(t):
            triangular = peak - abs((t % (2 * peak)) - peak)
            return tuple(x + y * speed * triangular for x, y in zip(base, direction, strict=True))
        targets = {t: target(t) for t in range(-d, steps + 1)}
        nu = speed * max(abs(x) / w for x, w in zip(direction, weights, strict=True))
        beta = max(abs(x) / w for x, w in zip(perturbation, weights, strict=True))
        e0 = max(distance(initial, targets[t], weights) for t in range(-d, 1))
        r = (beta + (q * d + b) * nu) / (1 - q)
        m0 = max(ZERO, e0 + (b - 1) * nu - r)
        length = d + b
        fair = all(set(schedule[(start + offset) % len(schedule)] for offset in range(b))
                   == set(range(n)) for start in range(len(schedule)))
        self.expected(name, "sliding fairness for the declared periodic schedule",
                      fair, case.get("expected_fair", True))
        self.check(name, "drift includes every negative-history transition",
                   all(distance(targets[t + 1], targets[t], weights) <= nu for t in range(-d, steps)))
        self.check(name, "targets and initial history are in the same domain",
                   all(abs(x) <= radius for y in targets.values() for x in y)
                   and all(abs(x) <= radius for x in initial))
        for field, value in (("nu", nu), ("beta", beta), ("E0", e0), ("R", r), ("M0", m0)):
            if "expected_" + field in case:
                self.expected(name, "frozen " + field, value, fraction(case["expected_" + field]))
        history = {t: initial for t in range(-d, 1)}
        trace = []
        for t in range(steps + 1):
            exponent = t // length
            factor = ONE if exponent == 0 else q ** exponent
            bound = r + factor * m0
            error = distance(history[t], targets[t], weights)
            if fair:
                self.check(name, "tracking bound at state " + str(t), error <= bound,
                           {"error": error, "bound": bound})
            self.check(name, "actual product domain at state " + str(t),
                       all(abs(x) <= radius for x in history[t]))
            row = {"state_time": t, "state": history[t], "reference": targets[t],
                   "error": error, "bound": bound, "theorem_fairness_holds": fair}
            trace.append(row)
            if t == steps:
                break
            index = schedule[t % len(schedule)]
            reads = tuple(t - ((t + 2 * j) % (d + 1)) for j in range(n))
            self.check(name, "actual bounded reads at slot " + str(t),
                       all(t - d <= s <= t and s in history for s in reads))
            offset = tuple(y - z for y, z in zip(targets[t], mv(a, targets[t]), strict=True))
            self.check(name, "affine fixed point at slot " + str(t),
                       tuple(x + y for x, y in zip(mv(a, targets[t]), offset, strict=True)) == targets[t])
            self.check(name, "whole-domain actual update at slot " + str(t),
                       all(radius * sum(abs(x) for x in a[i]) + abs(offset[i]) + abs(perturbation[i]) <= radius
                           for i in range(n)))
            next_state = list(history[t])
            sign = 1 if t % 2 == 0 else -1
            next_state[index] = (sum((a[index][j] * history[reads[j]][j] for j in range(n)), ZERO)
                                 + offset[index] + sign * perturbation[index])
            primitive(next_state)
            history[t + 1] = tuple(next_state)
            self.count("synthetic_affine_block_updates")
            row["updated_block"], row["read_state_times"] = index, reads
        if case["kind"] == "moving_target_static_bound_counterexample":
            self.expected(name, "first moving-target error", trace[1]["error"], fraction(case["expected_first_error"]))
            invalid = q ** (1 // length) * e0
            self.expected(name, "old static zero bound is invalid here",
                          invalid, fraction(case["expected_invalid_static_bound"]))
            self.check(name, "explicit violation if target drift is omitted", trace[1]["error"] > invalid)
        if case["kind"] == "unfair_schedule_counterexample":
            invalid = q ** (steps // length) * e0
            self.expected(name, "unupdated block final error", trace[-1]["error"], fraction(case["expected_last_error"]))
            self.expected(name, "incorrect claim without fairness", invalid,
                          fraction(case["expected_invalid_claimed_last_bound"]))
            self.check(name, "fairness gate refuses a real counterexample", not fair and trace[-1]["error"] > invalid)
        return {"q": q, "nu": nu, "beta": beta, "R": r, "E0": e0, "M0": m0,
                "L": length, "v": weights, "fair": fair, "trace": trace}

    def mixed_versions(self, case):
        name = case["id"]
        a0, a1 = matrix(case["A0"]), matrix(case["A1"])
        v0, v1 = vector(case["v0"]), vector(case["v1"])
        q, radius = fraction(case["q"]), fraction(case["domain_radius"])
        if case["mixed_rows"] != [0, 1] or not 0 <= q < 1 or radius <= 0:
            raise ValueError("frozen clipped two-block configuration")
        def execute(a, state):
            self.count("synthetic_clipped_block_updates", 2)
            return tuple(min(radius, max(-radius, value)) for value in mv(a, state))
        for label, a, weights in (("old", a0, v0), ("new", a1, v1)):
            self.check(name, label + " individually weighted contraction",
                       all(x <= q * w for x, w in zip(mv(a, weights), weights, strict=True))
                       and all(w > 0 for w in weights) and all(x >= 0 for row in a for x in row))
            self.expected(name, label + " zero fixed point", execute(a, (ZERO, ZERO)), (ZERO, ZERO))
        mixed = (a0[0], a1[1])
        squared_lower = mixed[0][1] * mixed[1][0]
        self.expected(name, "common contraction impossible by positive-weight product",
                      squared_lower, fraction(case["expected_common_q_squared_lower_bound"]))
        self.check(name, "mixed lower bound excludes every q below one", squared_lower > 1)
        fixed = tuple(vector(row) for row in case["expected_mixed_fixed_points"])
        for point in fixed:
            self.expected(name, "actual mixed fixed point " + str(point), execute(mixed, point), point)
        states = [vector(case["initial"])]
        for _ in range(case["steps"]):
            states.append(execute(mixed, states[-1]))
        period = case["expected_period"]
        self.check(name, "nonconstant exact cycle on a bounded common domain",
                   period == 2 and states[0] != states[1]
                   and all(states[i] == states[i - period] for i in range(period, len(states)))
                   and all(abs(x) <= radius for state in states for x in state))
        return {"mixed_matrix": mixed, "fixed_points": fixed, "trace": states,
                "common_q_squared_lower_bound": squared_lower,
                "native_CellHead_execution": False}

    def route(self, case):
        name = case["id"]
        source = self.results[case["state_case"]]
        record = source["trace"][case["state_index"]]
        state, target, bound, weights = record["state"], record["reference"], record["bound"], source["v"]
        if not source["fair"] or case["scale_bits"] != 24:
            raise ValueError("route requires the frozen admitted mathematical tracking contract")
        scale = 1 << case["scale_bits"]
        rows = matrix(case["weights"])
        bias, delta = vector(case["reference_bias"]), vector(case["candidate_bias_delta"])
        u_weights, u_bias = vector(case["uncertainty_weights"]), fraction(case["uncertainty_bias"])
        margin, threshold = fraction(case["minimum_margin"]), fraction(case["abstain_threshold"])
        def truncate(value):
            return (-1 if value < 0 else 1) * (abs(value.numerator) // value.denominator)
        def exact_raw(value):
            scaled = value * scale
            if scaled.denominator != 1:
                raise ValueError("declared parameter is not exactly Q24")
            return scaled.numerator
        feature_raw = tuple(truncate(value * scale) for value in state)
        def q24_row(row, intercept):
            accumulator = exact_raw(intercept) * scale + sum(
                exact_raw(w) * z for w, z in zip(row, feature_raw, strict=True))
            self.count("synthetic_q24_row_evaluations")
            return Fraction(truncate(Fraction(accumulator, scale)), scale)
        actual = tuple(q24_row(row, b + change) for row, b, change in zip(rows, bias, delta, strict=True))
        reference = tuple(dot(row, target) + b for row, b in zip(rows, bias, strict=True))
        errors = tuple(abs(change) + dot(tuple(abs(x) for x in row), weights) * bound
                       + Fraction(case["action_quantization_error_units"], scale)
                       for row, change in zip(rows, delta, strict=True))
        actual_u = q24_row(u_weights, u_bias)
        reference_u = dot(u_weights, target) + u_bias
        u_error = dot(tuple(abs(x) for x in u_weights), weights) * bound + Fraction(
            case["uncertainty_quantization_error_units"], scale)
        self.check(name, "every actual action error is covered",
                   all(abs(x - y) <= e for x, y, e in zip(actual, reference, errors, strict=True)))
        self.check(name, "actual uncertainty error is covered", abs(actual_u - reference_u) <= u_error)
        self.check(name, "finite successful row range rather than implicit clipping",
                   all(abs(x) <= 8 for x in (*state, *actual, *reference))
                   and 0 <= actual_u <= 8 and 0 <= reference_u <= 8)
        winner = max(range(len(actual)), key=lambda i: (actual[i], -i))
        reference_winner = max(range(len(reference)), key=lambda i: (reference[i], -i))
        action_guard = all(winner == i or actual[winner] - actual[i] >= margin + errors[winner] + errors[i]
                           for i in range(len(actual)))
        uncertainty_guard = 0 <= actual_u - u_error and actual_u + u_error <= threshold
        actual_dispatch = (0 <= actual_u <= threshold and all(winner == i or
                           actual[winner] - actual[i] >= margin for i in range(len(actual))))
        for key, value in (("reference_winner", reference_winner), ("actual_winner", winner),
                           ("action_guard", action_guard), ("uncertainty_guard", uncertainty_guard),
                           ("dispatch", actual_dispatch)):
            self.expected(name, "frozen " + key, value, case["expected_" + key])
        if action_guard and uncertainty_guard:
            self.check(name, "both numerical decisions dispatch the same winner",
                       winner == reference_winner and actual_dispatch and 0 <= reference_u <= threshold
                       and all(winner == i or reference[winner] - reference[i] >= margin
                               for i in range(len(reference))))
        return {"feature_q24": feature_raw, "reference_scores": reference, "actual_scores": actual,
                "score_error_bounds": errors, "reference_uncertainty": reference_u,
                "actual_uncertainty": actual_u, "uncertainty_error_bound": u_error,
                "action_guard": action_guard, "uncertainty_guard": uncertainty_guard,
                "numerical_dispatch": actual_dispatch, "production_dispatch_performed": False}

    def local_ridge(self, case):
        name = case["id"]
        old, targets, anchors = vector(case["old_weights"]), vector(case["local_targets"]), vector(case["anchors"])
        lam, x, target = (fraction(case[key]) for key in ("ridge_lambda", "input", "pipeline_target"))
        # Each local objective uses its own frozen scalar training feature 1.
        # The second Cell's deployed feature changes when the first Cell changes.
        candidate = tuple((t + lam * anchor) / (1 + lam)
                          for t, anchor in zip(targets, anchors, strict=True))
        def local_losses(parameters):
            return tuple((w - y) ** 2 + lam * (w - anchor) ** 2
                         for w, y, anchor in zip(parameters, targets, anchors, strict=True))
        old_losses, new_losses = local_losses(old), local_losses(candidate)
        self.expected(name, "two exact local ridge minimizers", candidate, vector(case["expected_candidates"]))
        self.check(name, "each frozen-feature derivative is exactly zero",
                   all((w - y) + lam * (w - anchor) == 0
                       for w, y, anchor in zip(candidate, targets, anchors, strict=True)))
        self.expected(name, "old local objectives", old_losses, vector(case["expected_old_local_loss"]))
        self.expected(name, "new local objectives", new_losses, vector(case["expected_new_local_loss"]))
        self.check(name, "both local objectives strictly improve",
                   all(new < prior for new, prior in zip(new_losses, old_losses, strict=True)))
        def pipeline(parameters):
            value = x
            for w in parameters:
                value *= w
                self.count("synthetic_pipeline_block_evaluations")
            return value
        old_output, new_output = pipeline(old), pipeline(candidate)
        squared = (new_output - target) ** 2
        self.expected(name, "old coherent output", old_output, fraction(case["expected_old_output"]))
        self.expected(name, "new coherent output", new_output, fraction(case["expected_new_output"]))
        self.expected(name, "global task loss increases", squared, fraction(case["expected_new_global_squared_error"]))
        if (fraction(case["ndu_lambda"]) != 0 or fraction(case["ndu_beta"]) != 0
                or case["terminal_rule"] != "-min(1,(output-target)^2)"):
            raise ValueError("frozen exact linear NDU control")
        rho, fee = fraction(case["ndu_rho"]), fraction(case["fee"])
        old_j = (-min(ONE, (old_output - target) ** 2) - fee) / (1 + rho)
        new_j = (-min(ONE, squared) - fee) / (1 + rho)
        self.expected(name, "old true root utility", old_j, fraction(case["expected_old_J"]))
        self.expected(name, "new true root utility", new_j, fraction(case["expected_new_J"]))
        self.check(name, "strict local improvement does not imply root improvement", new_j < old_j)
        return {"old_local_loss": old_losses, "new_local_loss": new_losses, "candidate": candidate,
                "frozen_local_training_features": (ONE, ONE),
                "deployed_second_input_old": old[0] * x,
                "deployed_second_input_new": candidate[0] * x,
                "old_output": old_output, "new_output": new_output,
                "global_squared_error": squared, "old_J": old_j, "new_J": new_j}

    def linear_profile(self, case):
        maximum = (-min(vector(case["failure_values"])) if "failure_values" in case
                   else fraction(case["ndu_M"]))
        if (maximum != 1 or fraction(case["ndu_lambda"]) != 0
                or fraction(case["ndu_beta"]) != 0 or fraction(case["ndu_rho"]) <= 0):
            raise ValueError("controlled exact linear NDU profile required")
        return ONE / (1 + fraction(case["ndu_rho"]))

    def policy_work(self, case):
        name = case["id"]
        contraction = self.linear_profile(case)
        values = vector(case["failure_values"])
        if values != (-ONE, ZERO):
            raise ValueError("frozen binary outcome values")
        old_p, new_p = fraction(case["old_failure_probability"]), fraction(case["new_failure_probability"])
        old_fee, new_fee = fraction(case["old_fee"]), fraction(case["new_fee"])
        self.check(name, "supplied probabilities and unclipped fee domain",
                   0 <= old_p <= 1 and 0 <= new_p <= 1
                   and 0 <= old_fee <= fraction(case["ndu_rho"])
                   and 0 <= new_fee <= fraction(case["ndu_rho"]))
        old_j, new_j = contraction * (-old_p - old_fee), contraction * (-new_p - new_fee)
        old_d = contraction * fraction(case["old_law_error_bound"])
        new_d = contraction * fraction(case["new_law_error_bound"])
        gain, lower = new_j - old_j, new_j - old_j - old_d - new_d
        for key, value in (("old_J", old_j), ("new_J", new_j), ("true_gain", gain), ("gain_lower", lower)):
            self.expected(name, "frozen " + key, value, fraction(case["expected_" + key]))
        self.check(name, "conditional lower gain does not exceed the supplied true-law gain", 0 < lower <= gain)
        setup = fraction(case["setup_unit_conversion"]) * fraction(case["setup_cost_upper"])
        nets = tuple(n * lower - setup for n in case["declared_uses"])
        accepts = tuple(value > 0 for value in nets)
        self.expected(name, "cost-aware net lower bounds", nets, vector(case["expected_net_lower"]))
        self.expected(name, "strict net acceptance", accepts, tuple(case["expected_strict_net_acceptance"]))
        minimum = setup // lower + 1
        self.expected(name, "least positive integer use count", minimum, case["expected_minimum_integer_uses"])
        self.check(name, "integer threshold has positive margin only after break even",
                   minimum * lower > setup and (minimum - 1) * lower <= setup)
        return {"old_J": old_j, "new_J": new_j, "old_error": old_d, "new_error": new_d,
                "true_gain": gain, "gain_lower": lower, "net_lower": nets,
                "declared_use_count_acceptance": accepts, "minimum_integer_uses": minimum,
                "natural_law_coverage_verified": False, "physical_cost_measured": False}

    def prediction_only(self, case):
        name = case["id"]
        contraction = self.linear_profile(case)
        p, old_q, new_q, fee = (fraction(case[key]) for key in
                               ("true_failure_probability", "old_prediction", "new_prediction", "fee"))
        old_true = contraction * (-p - fee)
        new_true = contraction * (-p - fee)
        predicted_gain = contraction * (old_q - new_q)
        self.check(name, "same physical law and fee are explicitly held fixed",
                   0 <= p <= 1 and 0 <= old_q <= 1 and 0 <= new_q <= 1
                   and 0 <= fee <= fraction(case["ndu_rho"]))
        for key, value in (("old_true_J", old_true), ("new_true_J", new_true),
                           ("predicted_gain", predicted_gain), ("true_gain", new_true - old_true)):
            self.expected(name, "frozen " + key, value, fraction(case["expected_" + key]))
        self.check(name, "optimism supplies no strict real improvement", predicted_gain > 0 and new_true == old_true)
        return {"old_true_J": old_true, "new_true_J": new_true,
                "predicted_gain": predicted_gain, "true_gain": new_true - old_true}

    def regret_only(self, case):
        name = case["id"]
        optimum, old, new, old_upper, new_upper = (fraction(case[key]) for key in
            ("optimal_value", "old_true_value", "new_true_value", "old_regret_upper", "new_regret_upper"))
        valid = 0 <= optimum - old <= old_upper and 0 <= optimum - new <= new_upper
        reduction = new_upper < old_upper
        self.expected(name, "both regret bounds remain valid", valid, case["expected_both_upper_bounds_valid"])
        self.expected(name, "upper bound shrinks", reduction, case["expected_upper_bound_reduction"])
        self.expected(name, "actual utility difference", new - old, fraction(case["expected_true_gain"]))
        self.check(name, "upper bound improvement is not policy improvement", valid and reduction and new < old)
        return {"old_regret": optimum - old, "new_regret": optimum - new,
                "old_upper": old_upper, "new_upper": new_upper, "true_gain": new - old}

    def extra_compute(self, case):
        name = case["id"]
        contraction = self.linear_profile(case)
        p = fraction(case["failure_probability"])
        base, per_step = fraction(case["fee_base"]), fraction(case["fee_per_step"])
        early_fee = base + case["early_steps"] * per_step
        late_fee = base + case["late_steps"] * per_step
        early, late = contraction * (-p - early_fee), contraction * (-p - late_fee)
        self.check(name, "same physical outcome and nonnegative exact fees",
                   0 <= p <= 1 and 0 <= early_fee < late_fee <= fraction(case["ndu_rho"]))
        for key, value in (("early_J", early), ("late_J", late), ("early_gain", early - late)):
            self.expected(name, "frozen " + key, value, fraction(case["expected_" + key]))
        self.expected(name, "exact loss from unnecessary extra computation",
                      early - late, contraction * (late_fee - early_fee))
        return {"early_J": early, "late_J": late, "early_fee": early_fee, "late_fee": late_fee,
                "early_gain": early - late, "actual_additional_rounds_executed": 0,
                "physical_cost_measured": False}

    def run(self):
        dispatch = {
            "dag_path_bound": self.dag,
            "async_affine": self.affine,
            "moving_target_static_bound_counterexample": self.affine,
            "unfair_schedule_counterexample": self.affine,
            "bounded_mixed_version_counterexample": self.mixed_versions,
            "q24_route_after_tracking": self.route,
            "coherent_local_ridge_counterexample": self.local_ridge,
            "fixed_law_policy_and_work_gain": self.policy_work,
            "prediction_only_zero_true_gain": self.prediction_only,
            "tighter_regret_is_not_improvement": self.regret_only,
            "same_action_extra_compute_cost": self.extra_compute,
        }
        self.expected("GLOBAL", "frozen prospective schema", self.inputs["schema"], SCHEMA)
        roster = [case["id"] for case in self.inputs["cases"]]
        self.expected("GLOBAL", "exact thirteen-case roster", roster, self.inputs["expected_case_ids"])
        self.check("GLOBAL", "no duplicate case identities", len(roster) == len(set(roster)) == 13)
        for case in self.inputs["cases"]:
            name = case["id"]
            try:
                result = dispatch[case["kind"]](case)
                primitive(result)
                self.results[name] = result
            except Exception as error:
                self.check(name, "unhandled control failure", False,
                           {"type": type(error).__name__, "message": str(error)[:2048]})
                self.results[name] = {"failure": {"type": type(error).__name__, "message": str(error)[:2048]}}
        return {"schema": "hepta.async-cell-circuit-admission-exact-results.v1",
                "passed": all(check["passed"] for check in self.checks),
                "checks": len(self.checks), "checks_passed": sum(check["passed"] for check in self.checks),
                "failed_checks": [check for check in self.checks if not check["passed"]],
                "cases": self.results, "synthetic_evaluation_counts": self.counts,
                "real_model_forwards": 0, "training_runs": 0, "native_runs": 0,
                "owner_adoptions": 0, "natural_samples": 0, "actual_payment": None,
                "population_calibration_verified": False,
                "production_circuit_admission": False, "authority": "DENY_ALL"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    if re.fullmatch(r"[0-9a-f]{40}", args.source_commit) is None:
        raise ValueError("full source commit label required")
    here = Path(__file__).resolve().parent
    args.output.mkdir(parents=True, exist_ok=False)
    retained = {}
    input_raw, inputs = read_new_input(here / "INPUTS.json")
    manifest_raw, manifest = read_new_input(here / "SOURCE_MANIFEST.json")
    expected_names = {"controls.py", "INPUTS.json", "PROTOCOL_AND_THEOREM_ZH.md",
                      "SOURCE_SCOPE.json", "CONTROL_SOURCE_NOTES.md"}
    if (manifest["schema"] != "hepta.async-cell-circuit-admission-source-manifest.v1"
            or set(manifest["files"]) != expected_names):
        raise ValueError("frozen source manifest roster")
    for name in sorted(expected_names):
        raw = input_raw if name == "INPUTS.json" else read_raw(here / name)
        if git_blob(raw) != manifest["files"][name]["git_blob"]:
            raise ValueError("source bytes differ: " + name)
        retained[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                          "git_blob": git_blob(raw)}
    if manifest["plan_commit"] != "5ea6e41b531e5b274935ffdd0ee9dbd85eb6dde3":
        raise ValueError("prospective input plan differs")
    write_new(args.output / "ENTERED.json",
              {"source_commit": args.source_commit, "source_commit_label_verified_by_dispatcher": None,
               "source_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
               "source_files": retained, "stage": "source_verified_before_control_calls",
               "real_model_forwards": 0, "training_runs": 0, "native_runs": 0,
               "owner_adoptions": 0, "natural_samples": 0})
    controls = Controls(inputs)
    expected_bounds = {"maximum_blocks": 3, "maximum_feedback_slots": 96,
                       "maximum_fraction_integer_bits": MAX_BITS,
                       "maximum_result_bytes": MAX_RESULT, "maximum_checks": MAX_CHECKS}
    controls.expected("GLOBAL", "frozen finite work limits", inputs["bounds"], expected_bounds)
    for name in ("model_forwards", "training_runs", "native_runs", "owner_adoptions", "natural_samples"):
        controls.expected("GLOBAL", "input declares zero " + name, inputs[name], 0)
    result = controls.run()
    for name, pin in retained.items():
        raw = read_raw(here / name)
        controls.check("SOURCE", name + " unchanged during controls",
                       len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"])
    controls.check("SOURCE", "manifest unchanged during controls",
                   read_raw(here / "SOURCE_MANIFEST.json") == manifest_raw)
    result.update({"source_commit": args.source_commit,
                   "source_manifest_sha256": hashlib.sha256(manifest_raw).hexdigest(),
                   "input_sha256": hashlib.sha256(input_raw).hexdigest(),
                   "input_git_blob": git_blob(input_raw),
                   "passed": all(check["passed"] for check in controls.checks),
                   "checks": len(controls.checks),
                   "checks_passed": sum(check["passed"] for check in controls.checks),
                   "failed_checks": [check for check in controls.checks if not check["passed"]]})
    write_new(args.output / "CHECKS.json", controls.checks)
    write_new(args.output / "RESULT.json", result)
    total = sum(path.stat().st_size for path in args.output.iterdir() if path.is_file())
    if total > MAX_RESULT:
        raise ValueError("combined retained output byte cap")
    summary = {key: result[key] for key in
               ("schema", "source_commit", "passed", "checks", "checks_passed", "failed_checks",
                "synthetic_evaluation_counts", "real_model_forwards", "training_runs", "native_runs",
                "owner_adoptions", "natural_samples", "authority")}
    print(json.dumps(primitive(summary), sort_keys=True, allow_nan=False))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
