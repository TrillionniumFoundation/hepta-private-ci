"""UNRUN finite-control reference: exact Fraction and separately labelled floats."""
import itertools
import json
import math

from fraction_meter import Dual, add, sub, mul, div, cmp, maximum
from fraction_meter import floating, initialize, pack, q

CASE_CAP = 17
CHECK_CAP = 1024
REPORT_CAP = 2_097_152
FLOAT_TOL = 1e-10
POLICIES = tuple(itertools.product((0, 1), repeat=3))
CLOCK = {0: 0, 1: 1, 2: 1, 3: 2, 4: 2, 5: 1}
ENTRY_USED = False


class Record:
    def __init__(self):
        self.data = {"schema": "hepta.finite-control-envelope.reference.v1",
                     "complete": False, "first_error": None, "current_case": None,
                     "cases": [], "checks": [], "work": None,
                     "counts": {"policy_evaluations": 0, "bellman_primal": 0,
                                "bellman_directions": 0, "smooth_evaluations": 0},
                     "model_forward": 0, "model_backward": 0,
                     "float_checks_are_interval_proof": False}
        self.current = None

    def begin(self, name, kind):
        if len(self.data["cases"]) >= CASE_CAP:
            raise RuntimeError("case_cap")
        self.current = {"name": name, "kind": kind, "complete": False}
        self.data["cases"].append(self.current)
        self.data["current_case"] = name
        return self.current

    def check(self, name, passed, detail=None):
        if len(self.data["checks"]) >= CHECK_CAP:
            raise RuntimeError("check_cap")
        row = {"case": self.data["current_case"], "name": name,
               "pass": bool(passed), "detail": detail}
        self.data["checks"].append(row)
        if not row["pass"]:
            raise AssertionError(name)

    def finish(self):
        self.current["complete"] = True
        self.data["current_case"] = None
        self.current = None

    def count(self, key, cap):
        self.data["counts"][key] += 1
        if self.data["counts"][key] > cap:
            raise RuntimeError("call_cap:" + key)


def model(theta):
    """Declared sufficient public states; all fees=0; no hidden-state policy."""
    t = Dual(theta, q(1))
    terms = {3: -1 + t / 5, 4: -3 - t / 6, 5: -2 + t / 4}
    specifications = {
        0: ((2 + t / 4, (1 + t) / 2, 1, 2),
            (Dual(q(3, 2)) + t / 5, (2 - t) / 3, 1, 2)),
        1: ((Dual(1), (1 + t) / 3, 2, 5),
            (Dual(1), (2 - t) / 4, 2, 5)),
        2: ((Dual(q(3, 2)) + t / 6, (1 + t) / 2, 3, 4),
            (Dual(q(5, 4)) + t / 8, (2 - t) / 3, 3, 4)),
    }
    rows = {v: tuple((e, ((left, p), (right, 1 - p)))
                     for e, p, left, right in actions)
            for v, actions in specifications.items()}
    return rows, terms


def validate_model(record, rows, terms):
    record.check("three_decisions_two_actions",
                 tuple(rows) == (0, 1, 2) and all(len(a) == 2 for a in rows.values()))
    for w, terminal in terms.items():
        record.check("terminal_domain:" + str(w),
                     cmp(terminal.value, q(-4)) >= 0 and cmp(terminal.value, q(0)) <= 0)
    for v, actions in rows.items():
        for a, (e, children) in enumerate(actions):
            prefix = str(v) + ":" + str(a)
            record.check("probability_mass:" + prefix,
                         cmp(add(children[0][1].value, children[1][1].value), q(1)) == 0)
            record.check("positive_support:" + prefix,
                         all(cmp(p.value, q(0)) > 0 for _, p in children))
            record.check("dag_and_common_clock:" + prefix,
                         all(w > v for w, _ in children)
                         and len({CLOCK[w] for w, _ in children}) == 1)
            record.check("growth_domain:" + prefix, cmp(e.value, q(1)) >= 0)
            duration = CLOCK[children[0][0]] - CLOCK[v]
            record.check("zero_tick_identity:" + prefix, duration > 0 or
                         (cmp(e.value, q(1)) == 0 and cmp(e.derivative, q(0)) == 0))


def flow(e, mean):
    return div(mul(mul(q(4), e), mean), sub(q(4), mul(sub(e, q(1)), mean)))


def flow_partials(e, mean):
    denominator = sub(q(4), mul(sub(e, q(1)), mean))
    squared = mul(denominator, denominator)
    chi = div(mul(q(16), e), squared)
    by_e = div(mul(mul(q(4), mean), add(q(4), mean)), squared)
    return chi, by_e


def exact_policy(record, rows, terms, policy, audit):
    record.count("policy_evaluations", 24)
    values = dict(terms)
    audit["nodes"] = []
    for v in (2, 1, 0):
        e, children = rows[v][policy[v]]
        mean = Dual(0)
        for w, p in children:
            mean = mean + p * values[w]
        values[v] = 4 * e * mean / (4 - (e - 1) * mean)
        audit["nodes"].append({"node": v, "value": pack(values[v].value),
                               "gradient": pack(values[v].derivative)})
    return values


def bellman(record, rows, terms, audit):
    record.count("bellman_primal", 3)
    values = {w: g.value for w, g in terms.items()}
    all_q, active = {}, {}
    audit["nodes"] = []
    for v in (2, 1, 0):
        candidates = []
        for a, (e, children) in enumerate(rows[v]):
            mean = q(0)
            for w, p in children:
                mean = add(mean, mul(p.value, values[w]))
            value = flow(e.value, mean)
            all_q[v, a] = value
            candidates.append(value)
        values[v] = maximum(candidates)
        active[v] = tuple(a for a, value in enumerate(candidates)
                          if cmp(value, values[v]) == 0)
        audit["nodes"].append({"node": v, "value": pack(values[v]),
                               "active": active[v]})
    return values, active, all_q


def direction(record, rows, terms, values, active, d, audit):
    record.count("bellman_directions", 6)
    derivative = {w: mul(g.derivative, d) for w, g in terms.items()}
    audit["nodes"] = []
    for v in (2, 1, 0):
        candidates = []
        for a, (e, children) in enumerate(rows[v]):
            mean, dm = q(0), q(0)
            for w, p in children:
                mean = add(mean, mul(p.value, values[w]))
                dm = add(dm, add(mul(p.value, derivative[w]),
                                 mul(mul(p.derivative, d), values[w])))
            chi, by_e = flow_partials(e.value, mean)
            clock_term = mul(by_e, mul(e.derivative, d))
            value = add(mul(chi, dm), clock_term)
            probability = div(mul(q(-1), flow(e.value, mean)), q(4))
            by_kappa = mul(mul(q(-4), probability), sub(q(1), probability))
            via_kappa = mul(by_kappa, div(mul(e.derivative, d), e.value))
            record.check("clock_credit:" + str((v, a)), cmp(clock_term, via_kappa) == 0)
            if a in active[v]:
                candidates.append(value)
        derivative[v] = maximum(candidates)
        audit["nodes"].append({"node": v, "direction": pack(derivative[v])})
    return derivative


def exact_case(record, theta):
    row = record.begin("dag_theta_" + str(theta), "exact Fraction")
    row["theta"] = pack(theta)
    rows, terms = model(theta)
    validate_model(record, rows, terms)
    saved = {}
    row["policies"] = []
    for policy in POLICIES:
        audit = {"policy": policy, "complete": False}
        row["policies"].append(audit)
        saved[policy] = exact_policy(record, rows, terms, policy, audit)
        audit["complete"] = True
    row["bellman"] = {}
    values, active, all_q = bellman(record, rows, terms, row["bellman"])
    for v in (0, 1, 2):
        envelope = maximum(saved[p][v].value for p in POLICIES)
        record.check("policy_envelope:" + str(v), cmp(values[v], envelope) == 0)
    row["directions"] = []
    for sign in (-1, 1):
        d = q(sign)
        audit = {"direction": sign}
        row["directions"].append(audit)
        observed = direction(record, rows, terms, values, active, d, audit)
        for v in (0, 1, 2):
            candidates = [mul(saved[p][v].derivative, d) for p in POLICIES
                          if cmp(saved[p][v].value, values[v]) == 0]
            expected = maximum(candidates)
            record.check("active_policy_direction:" + str((v, sign)),
                         cmp(observed[v], expected) == 0)
    record.check("shared_child_two_incoming",
                 rows[0][0][1][1][0] == 2 and rows[1][0][1][0][0] == 2)
    record.finish()
    return rows, terms, values, saved


def normalized_lse(values, tau):
    peak = max(values)
    exponentials = [floating("exp", math.exp, (x - peak) / tau) for x in values]
    total = sum(exponentials)
    value = peak + tau * floating("log_mean", math.log, total / len(values))
    return value, tuple(x / total for x in exponentials)


def smooth(record, rows, terms, tau, audit):
    record.count("smooth_evaluations", 9)
    values = {w: float(g.value) for w, g in terms.items()}
    bounds = {w: 0.0 for w in terms}
    policy = [None, None, None]
    audit["nodes"] = []
    for v in (2, 1, 0):
        candidates, propagated = [], []
        for e, children in rows[v]:
            mean = sum(float(p.value) * values[w] for w, p in children)
            value = floating("flow", lambda x, y: 4 * x * y / (4 - (x - 1) * y),
                             float(e.value), mean)
            candidates.append(value)
            propagated.append(float(e.value) *
                              sum(float(p.value) * bounds[w] for w, p in children))
        values[v], _ = normalized_lse(candidates, tau)
        bounds[v] = tau * floating("log_count", math.log, 2) + max(propagated)
        policy[v] = 0 if candidates[0] >= candidates[1] else 1
        audit["nodes"].append({"node": v, "q_hex": [x.hex() for x in candidates],
                               "value_hex": values[v].hex(), "bound_hex": bounds[v].hex(),
                               "greedy": policy[v]})
    return values, bounds, tuple(policy)


def soft_case(record, theta, tau_pair, cached):
    tau = tau_pair[0] / tau_pair[1]
    row = record.begin("soft_theta_" + str(theta) + "_tau_" + str(tau_pair),
                       "float64 fixed tolerance; not interval-certified")
    rows, terms, exact_values, policies = cached
    row["theta"] = pack(theta)
    row["tau"] = list(tau_pair)
    approximate, bounds, greedy = smooth(record, rows, terms, tau, row)
    row["greedy_policy"] = greedy
    row["exact_greedy_values"] = {str(v): pack(policies[greedy][v].value)
                                  for v in (0, 1, 2)}
    for v in (0, 1, 2):
        s, b = approximate[v], bounds[v]
        truth, policy_value = float(exact_values[v]), float(policies[greedy][v].value)
        record.check("range:" + str(v), -4 - FLOAT_TOL <= s <= FLOAT_TOL)
        record.check("smooth_lower:" + str(v), s <= truth + FLOAT_TOL)
        record.check("node_bound:" + str(v), 0 <= b and truth - s <= b + FLOAT_TOL)
        record.check("greedy_sandwich:" + str(v),
                     s <= policy_value + FLOAT_TOL and policy_value <= truth + FLOAT_TOL)
        record.check("greedy_regret:" + str(v), truth - policy_value <= b + FLOAT_TOL)
    record.finish()


def tie_case(record):
    row = record.begin("exact_tie_and_flow_partials", "exact hand expectations")
    zero = q(0)
    at = (Dual(-2, q(1)), Dual(-2, q(-1)))
    row["values"] = [pack(a.value) for a in at]
    row["directions"] = []
    for d in (q(-1), q(0), q(1)):
        observed = maximum(mul(a.derivative, d) for a in at)
        expected = q(abs(d.numerator), d.denominator)
        row["directions"].append({"d": pack(d), "observed": pack(observed)})
        record.check("tie_absolute_direction:" + str(d), cmp(observed, expected) == 0)
    record.check("mean_active_gradient_zero",
                 cmp(div(add(at[0].derivative, at[1].derivative), q(2)), zero) == 0)
    for t in (q(-1, 8), q(1, 8)):
        value = maximum((add(q(-2), t), sub(q(-2), t)))
        record.check("tie_is_local_min:" + str(t), cmp(value, q(-2)) > 0)
    value = flow(q(2), q(-2))
    chi, by_e = flow_partials(q(2), q(-2))
    row["flow"] = {"value": pack(value), "chi": pack(chi), "by_E": pack(by_e)}
    record.check("hand_flow", cmp(value, q(-8, 3)) == 0)
    record.check("hand_mean_partial", cmp(chi, q(8, 9)) == 0)
    record.check("hand_E_partial", cmp(by_e, q(-4, 9)) == 0)
    record.finish()


def normalization_case(record):
    row = record.begin("normalization_and_smooth_tie", "float64 hand expectations")
    tau = 0.5
    unnormalized = tau * floating("log_unnormalized", math.log, 2.0)
    normalized_zero, _ = normalized_lse((0.0, 0.0), tau)
    tie_value, tie_weights = normalized_lse((-2.0, -2.0), tau)
    tie_derivative = tie_weights[0] - tie_weights[1]
    row.update(unnormalized_hex=unnormalized.hex(),
               normalized_zero_hex=normalized_zero.hex(),
               smooth_tie_value_hex=tie_value.hex(),
               smooth_tie_derivative_hex=tie_derivative.hex())
    record.check("unnormalized_leaves_domain", unnormalized > 0)
    record.check("normalized_zero", normalized_zero == 0)
    record.check("smooth_tie_value", tie_value == -2.0)
    record.check("smooth_tie_gradient_zero", tie_derivative == 0)
    record.finish()


def active_step_case(record):
    row = record.begin("active_policy_linear_step", "exact hand expectation")
    eta, g = q(1, 8), q(1)
    old, new = q(-2), maximum((add(q(-2), eta), sub(q(-2), eta)))
    gain = sub(new, old)
    bound = mul(eta, mul(g, g))
    row.update(gain=pack(gain), bound=pack(bound), L=pack(q(0)))
    record.check("active_bound", cmp(gain, bound) >= 0)
    record.check("active_hand_gain", cmp(gain, q(1, 8)) == 0)
    record.finish()


def near_active_step_case(record):
    row = record.begin("epsilon_strategy_needs_gap", "exact hand counterexample")
    theta, eta, gradient = q(1, 8), q(1, 16), q(-1)
    old = maximum((add(q(-2), theta), sub(q(-2), theta)))
    old_strategy = sub(q(-2), theta)
    epsilon = sub(old, old_strategy)
    next_theta = add(theta, mul(eta, gradient))
    new = maximum((add(q(-2), next_theta), sub(q(-2), next_theta)))
    gain = sub(new, old)
    naive = mul(eta, mul(gradient, gradient))
    corrected = sub(naive, epsilon)
    row.update(gain=pack(gain), epsilon=pack(epsilon),
               naive=pack(naive), corrected=pack(corrected))
    record.check("epsilon_hand_gap", cmp(epsilon, q(1, 4)) == 0)
    record.check("actual_gain_negative", cmp(gain, q(-1, 16)) == 0)
    record.check("without_epsilon_is_false", cmp(gain, naive) < 0)
    record.check("with_epsilon_holds", cmp(gain, corrected) >= 0)
    record.finish()


def curvature_step_case(record):
    row = record.begin("fixed_policy_quadratic_curvature", "exact hand expectation")
    eta, gradient, lipschitz = q(1, 4), q(1), q(2)
    gain = sub(eta, mul(eta, eta))
    bound = mul(mul(eta, sub(q(1), div(mul(lipschitz, eta), q(2)))),
                mul(gradient, gradient))
    row.update(gain=pack(gain), bound=pack(bound), L=pack(lipschitz))
    record.check("curvature_bound_equality", cmp(gain, bound) == 0)
    record.check("curvature_hand_gain", cmp(gain, q(3, 16)) == 0)
    record.finish()


def run():
    global ENTRY_USED
    if ENTRY_USED:
        raise RuntimeError("entry_already_consumed")
    ENTRY_USED = True
    record, work = Record(), None
    try:
        work = initialize()
        parameters = (q(-1, 2), q(0), q(1, 2))
        cached = {}
        for theta in parameters:
            cached[theta] = exact_case(record, theta)
        tie_case(record)
        for theta in parameters:
            for tau in ((1, 8), (1, 2), (2, 1)):
                soft_case(record, theta, tau, cached[theta])
        normalization_case(record)
        active_step_case(record)
        near_active_step_case(record)
        curvature_step_case(record)
        expected = {"policy_evaluations": 24, "bellman_primal": 3,
                    "bellman_directions": 6, "smooth_evaluations": 9}
        record.check("all_frozen_cases", len(record.data["cases"]) == CASE_CAP
                     and all(c["complete"] for c in record.data["cases"]))
        record.check("exact_call_inventory", record.data["counts"] == expected)
        record.data["complete"] = True
    except BaseException as error:
        record.data["first_error"] = {"case": record.data["current_case"],
                                      "type": type(error).__name__,
                                      "message": str(error)[:1024]}
    finally:
        if work is not None:
            try:
                record.data["work"] = work.snapshot()
            except BaseException as cleanup:
                observation = {"type": type(cleanup).__name__,
                               "message": str(cleanup)[:1024]}
                record.data["cleanup_error"] = observation
                if record.data["first_error"] is None:
                    record.data["first_error"] = observation
                record.data["complete"] = False
    return record.data


if __name__ == "__main__":
    result = run()
    raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if len(raw.encode("utf-8")) > REPORT_CAP:
        result["complete"] = False
        if result["first_error"] is None:
            result["first_error"] = {"type": "ReportCap", "message": "report_byte_cap"}
        # Preserve the finite prefix; an oversized report is a failed entry.
        raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)
    print(raw, flush=True)
    raise SystemExit(0 if result["complete"] else 1)
