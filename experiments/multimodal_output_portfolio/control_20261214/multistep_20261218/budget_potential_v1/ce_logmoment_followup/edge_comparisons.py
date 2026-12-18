"""Prospective saturation, normalization, TV and terminal-error comparisons."""
from fractions import Fraction
import math
import mpmath as mp
import direct_ce as backend
from known_profiles import ETAS
from scalar_reference import evaluate_law, number, tv_bound


def saturation(recorder):
    raw = (-0.75, -0.75+2.0**-20)
    shifted = tuple(value+65.0 for value in raw)
    for eta in (0.125, 1.0, 2.0, 16.0):
        old = [backend.entropic(eta, [(Fraction(1), value)]) for value in raw]
        new = [backend.entropic(eta, [(Fraction(1), value)]) for value in shifted]
        original_refs = [evaluate_law(eta, [(Fraction(1), value)]) for value in raw]
        shifted_refs = [evaluate_law(eta, [(Fraction(1), value)]) for value in shifted]
        u = [-math.expm1(-eta*value.ce)/eta for value in new]
        failures, inverse = 0, []
        for value in u:
            try:
                inverse.append(-math.log1p(-eta*value)/eta)
            except ValueError:
                inverse.append(None)
                failures += 1
        pairs = {}
        for index in (0, 1):
            pairs[f"original_ce_{index}"] = old[index].ce, original_refs[index]["ce"]
            pairs[f"shifted_ce_{index}"] = new[index].ce, shifted_refs[index]["ce"]
            pairs[f"logmoment_{index}"] = new[index].log_moment, shifted_refs[index]["log_moment"]
        pairs["original_gap"] = old[1].ce-old[0].ce, mp.mpf(2)**-20
        pairs["shifted_gap"] = new[1].ce-new[0].ce, mp.mpf(2)**-20
        recorder.emit("saturation", eta.hex(),
                      {"eta": eta, "potential": 65, "original_ce": [v.ce for v in old],
                       "shifted_ce": [v.ce for v in new], "shifted_u": u,
                       "u_inverse": inverse, "u_inverse_domain_errors": failures,
                       "float_moments": [math.exp(-eta*v.ce) for v in new],
                       "physical": {"budget": 64, "cost": 1, "next_budget": 63,
                                    "rate": 1, "lower": 1, "reward": -1, "discount": 1}},
                      pairs, {"ce_order_preserved": new[1].ce > new[0].ce,
                              "u_saturation_expected": (u[0] == u[1]) == (eta >= 1),
                              "inverse_behavior_expected": failures == (2 if eta >= 1 else 0)})


def normalization(recorder):
    rows = [(Fraction(1, 10), 0.125+index/64) for index in range(10)]
    naive_mass = 0.0
    for probability, _ in rows:
        naive_mass += float(probability)
    for eta in ETAS:
        actual, expected = backend.entropic(eta, rows), evaluate_law(eta, rows)
        naive = 0.0
        for probability, value in rows:
            naive += float(probability)*math.exp(-eta*value)
        naive_ce = None if eta == 0 else -math.log(naive)/eta
        expected_branch = "mean" if eta == 0 else (
            "pivot_logsumexp" if eta == 16 else "centered_expm1")
        recorder.emit("normalization", eta.hex(),
                      {"eta": eta, "probability": [1, 10], "atoms": 10,
                       "naive_sequential_probability_sum": naive_mass,
                       "naive_direct_moment_ce": naive_ce, "stable_ce": actual.ce,
                       "branch": actual.branch, "reference": str(expected["ce"])},
                      {"ce": (actual.ce, expected["ce"]),
                       "logmoment": (actual.log_moment, expected["log_moment"])},
                      {"exact_mass": sum((p for p, _ in rows), Fraction(0)) == 1,
                       "registered_branch": actual.branch == expected_branch})


def total_variation(recorder):
    values = (-1.0, 0.5, 2.5)
    first = list(zip((Fraction(1, 4), Fraction(1, 2), Fraction(1, 4)), values))
    second = list(zip((Fraction(3, 8), Fraction(3, 8), Fraction(1, 4)), values))
    for eta in ETAS:
        a, b = backend.entropic(eta, first), backend.entropic(eta, second)
        ra, rb = evaluate_law(eta, first), evaluate_law(eta, second)
        bound = tv_bound(eta, Fraction(7, 2), Fraction(1, 8))
        distance = abs(number(a.ce)-number(b.ce))
        recorder.emit("total_variation", eta.hex(),
                      {"eta": eta, "tv_sup_event": "1/8", "payoff_span": "7/2",
                       "observed_ce_difference": str(distance), "analytic_bound": str(bound)},
                      {"first_ce": (a.ce, ra["ce"]), "second_ce": (b.ce, rb["ce"])},
                      {"tv_bound": distance <= bound+recorder.tolerance})


def terminal_error(recorder):
    for eta in ETAS:
        def operator(quality):
            last = backend.Atom(Fraction(1), -0.125, 0.5, Fraction(1), Fraction(6), None)
            first = backend.Atom(Fraction(1), -0.25, 0.75, Fraction(1), Fraction(7), None)
            def child(state, budget, child_eta):
                return backend.backup(child_eta, budget, [last],
                                      lambda *_: quality).ce
            return backend.backup(eta, Fraction(8), [first], child).ce
        exact, changed = operator(0.5), operator(0.625)
        true_return = Fraction(-1, 4)+Fraction(3, 4)*(Fraction(-1, 8)+Fraction(1, 2)*Fraction(1, 2))
        propagated = Fraction(3, 4)*Fraction(1, 2)*Fraction(1, 8)
        bound = Fraction(3, 4)**2*Fraction(1, 8)
        recorder.emit("terminal_error", eta.hex(),
                      {"eta": eta, "terminal_error": "1/8", "beta": "3/4",
                       "physical_cost": 2, "observed_error": changed-exact,
                       "beta_squared_bound": str(bound)},
                      {"original": (exact, number(true_return)),
                       "perturbed": (changed, number(true_return+propagated)),
                       "propagation": (changed-exact, number(propagated))},
                      {"terminal_error_bound": abs(number(changed)-number(exact)) <= number(bound)})


def run_edges(recorder):
    with mp.workdps(70):
        saturation(recorder)
        normalization(recorder)
        total_variation(recorder)
        terminal_error(recorder)
