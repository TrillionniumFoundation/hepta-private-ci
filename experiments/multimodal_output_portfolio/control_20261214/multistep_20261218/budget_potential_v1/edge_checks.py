"""Registered counterexamples and domain refusals; no sampling."""
from fractions import Fraction
import math
import mpmath as mp
import budget_potential as backend


def atom(reward=0.0, discount=1.0, cost=1, following=5, quality=0.0, probability=Fraction(1)):
    return backend.Atom(probability, reward, discount, Fraction(cost), Fraction(following), quality)


def value(edge, budget=6, rate=0.25, lower=0.0, eta=1.0, shifted=True):
    return backend.backup(eta, budget, rate, lower, [edge],
                          lambda q, b, e: backend.terminal_value(e, b, rate, lower, q,
                                                                 shifted=shifted),
                          shifted=shifted)


def ce(eta, u):
    return u if eta == 0 else -math.log1p(-eta*u)/eta


def counterexamples(recorder):
    edge = atom(-0.125, 0.5, 1, 7, 0.25)
    original = value(edge, 8, 0.25, 0.25, shifted=False)
    shifted = value(edge, 8, 0.25, 0.25)
    omitted = backend.backup(1.0, 8, 0.25, 0.25, [edge],
                              lambda q, b, e: backend.utility(e, q))
    recorder.emit("edge", "terminal_correction",
                  {"original_ce": ce(1, original), "shifted_ce": ce(1, shifted),
                   "omitted_terminal_ce": ce(1, omitted), "physical_cost": 1},
                  {"original": (ce(1, original), mp.mpf(0)),
                   "shifted": (ce(1, shifted), mp.mpf(9)/4),
                   "omitted": (ce(1, omitted), mp.mpf(5)/4)},
                  {"omission_changes_objective": abs(ce(1, shifted)-ce(1, omitted)) > 0.5})
    originals, shifts = [], []
    for budget in (6, 8):
        edge = atom(following=budget-1)
        originals.append(ce(1, value(edge, budget, shifted=False)))
        shifts.append(ce(1, value(edge, budget)))
    recorder.emit("edge", "different_initial_budgets",
                  {"budgets": [6, 8], "original_ce": originals, "shifted_ce": shifts},
                  {"true_difference": (originals[1]-originals[0], mp.mpf(0)),
                   "potential_only_difference": (shifts[1]-shifts[0], mp.mpf(1)/2)},
                  {"subtract_own_potential": all(abs(shifts[i]-0.25*b-originals[i]) <=
                                                recorder.tolerance for i, b in enumerate((6, 8)))})
    edge = atom(-0.25)
    changed = backend.shifted_reward(edge, 6, 0.25, 0.0)
    raw_gain, new_gain = math.exp(0.5), math.exp(-2*changed)
    recorder.emit("edge", "negative_reward_gain",
                  {"original_gain": raw_gain, "shifted_gain": new_gain,
                   "shifted_reward": changed},
                  {"raw": (raw_gain, mp.exp(mp.mpf(1)/2)), "new": (new_gain, mp.mpf(1))},
                  {"original_not_contractive": raw_gain > 1, "shifted_nonexpansive": new_gain <= 1})
    joint = [atom(0.0, 0.0, 2, 4, 0.0, Fraction(1, 2)),
             atom(0.0, 1.0, 1, 5, 1.0, Fraction(1, 2))]
    actual = backend.backup(1.0, 6, 0.25, 0.0, joint,
                            lambda q, b, e: backend.utility(e, q), shifted=False)
    true_m = (1+mp.exp(-1))/2
    false_m = (3+mp.exp(-1))/4
    recorder.emit("edge", "joint_law_not_product",
                  {"joint_u": actual, "joint_ce": ce(1, actual),
                   "independent_marginals_ce": str(-mp.log(false_m)),
                   "joint_zero_risk_mean": "1/2", "independent_zero_risk_mean": "1/4"},
                  {"joint_u": (actual, 1-true_m), "joint_ce": (ce(1, actual), -mp.log(true_m))},
                  {"wrong_product_changes_value": -mp.log(true_m) > -mp.log(false_m)})
    callbacks = []
    edge = atom(-0.125, 0.0, 2, 4)
    def unused_child(*args):
        callbacks.append(args)
        raise AssertionError("D=0 must skip unused value")
    actual = backend.backup(2.0, 6, 0.25, 0.25, [edge], unused_child)
    expected_return = mp.mpf(13)/8
    recorder.emit("edge", "zero_discount_keeps_cost",
                  {"validated_cost": 2, "validated_next_budget": 4,
                   "child_value_callbacks": len(callbacks), "shifted_u": actual,
                   "actual_owner_or_model_execution": False},
                  {"shifted_u": (actual, (1-mp.exp(-2*expected_return))/2)},
                  {"no_child_value_read": len(callbacks) == 0,
                   "positive_physical_cost": edge.cost == 2 and edge.next_budget == 4})
    edge = atom(-0.3, 1.0, 3, 3)
    actual = backend.shifted_reward(edge, 6, 0.1, 0.0)
    expected = Fraction.from_float(-0.3)+3*Fraction.from_float(0.1)
    recorder.emit("edge", "fraction_slack",
                  {"represented_rate": "0x1.999999999999ap-4",
                   "shifted_reward_hex": actual.hex(),
                   "expected": [expected.numerator, expected.denominator]},
                  exact_checks={"positive_tiny_slack": expected == Fraction(1, 2**55),
                                "no_cancellation_in_first_term":
                                Fraction.from_float(actual) == expected})


def refusal(recorder, name, operation):
    caught, reason = False, ""
    try:
        operation()
    except ValueError as exc:
        caught, reason = True, str(exc)
    except Exception as exc:
        reason = f"Wrong exception {type(exc).__name__}: {exc}"
    recorder.emit("edge", name, {"expected": "ValueError", "reason": reason},
                  exact_checks={"rejected": caught})


def run_edges(recorder):
    with mp.workdps(70):
        counterexamples(recorder)
        refusal(recorder, "d0_cost_above_budget",
                lambda: value(atom(discount=0.0, cost=7, following=0)))
        refusal(recorder, "budget_refund",
                lambda: value(atom(discount=0.0, cost=2, following=5)))
        refusal(recorder, "reward_below_bound", lambda: value(atom(reward=-0.5)))
        refusal(recorder, "incomplete_joint_mass",
                lambda: value(atom(probability=Fraction(1, 2))))
        refusal(recorder, "terminal_below_bound",
                lambda: backend.terminal_value(1.0, 5, 0.25, 0.25, -0.5))
        refusal(recorder, "physical_float",
                lambda: value(atom(), budget=6.0))
