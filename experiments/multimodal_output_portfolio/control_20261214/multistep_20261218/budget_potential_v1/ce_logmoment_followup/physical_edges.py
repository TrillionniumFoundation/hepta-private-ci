"""Physical atom validation, zero-discount semantics and registered refusals."""
from fractions import Fraction
import mpmath as mp
import direct_ce as backend


def atom(p=Fraction(1), reward=0.0, discount=1.0, cost=1, following=7, state="live"):
    return backend.Atom(p, reward, discount, Fraction(cost), Fraction(following), state)


def physical_edges(recorder):
    calls = []
    def absent(*args):
        calls.append(args)
        raise AssertionError("Unused continuation was queried")
    zero = atom(reward=-0.25, discount=0.0, cost=2, following=6)
    value = backend.backup(1.0, Fraction(8), [zero], absent)
    recorder.emit("physical", "zero_discount",
                  {"ce": value.ce, "cost": 2, "next_budget": 6, "callbacks": calls,
                   "actual_owner_or_model_execution": False},
                  {"ce": (value.ce, -mp.mpf(1)/4)},
                  {"no_value_callback": not calls, "physical_cost_positive": zero.cost == 2,
                   "physical_budget_retained": zero.next_budget == 6})
    calls = []
    def selected(state, budget, eta):
        calls.append(state)
        if state != "live":
            raise AssertionError("Zero probability continuation queried")
        return 0.5
    rows = [atom(), atom(Fraction(0), reward=-0.5, cost=2, following=6, state="unused")]
    value = backend.backup(1.0, Fraction(8), rows, selected)
    recorder.emit("physical", "zero_probability",
                  {"ce": value.ce, "callbacks": calls, "physical_input_atoms": 2},
                  {"ce": (value.ce, mp.mpf(1)/2)},
                  {"only_positive_mass_callback": calls == ["live"],
                   "zero_mass_atom_retained_in_input": rows[1].probability == 0,
                   "zero_mass_physical_budget_valid": rows[1].next_budget == 6})


def refusal(recorder, name, operation):
    caught, reason = False, ""
    try:
        operation()
    except ValueError as exc:
        caught, reason = True, str(exc)
    except Exception as exc:
        reason = f"Wrong exception {type(exc).__name__}: {exc}"
    recorder.emit("refusal", name, {"expected": "ValueError", "reason": reason},
                  exact_checks={"rejected": caught})


def run_refusals(recorder):
    physical_edges(recorder)
    def call(rows, eta=1.0, child=lambda *_: 0.5):
        return backend.backup(eta, Fraction(8), rows, child)
    refusal(recorder, "zero_p_overspend",
            lambda: call([atom(), atom(Fraction(0), cost=9, following=0)]))
    refusal(recorder, "zero_p_budget_refund",
            lambda: call([atom(), atom(Fraction(0), cost=2, following=7)]))
    refusal(recorder, "zero_p_nonfinite_reward",
            lambda: call([atom(), atom(Fraction(0), reward=float("nan"))]))
    refusal(recorder, "negative_probability",
            lambda: call([atom(Fraction(2)), atom(Fraction(-1))]))
    refusal(recorder, "float_probability", lambda: call([atom(1.0)]))
    refusal(recorder, "incomplete_mass", lambda: call([atom(Fraction(1, 2))]))
    refusal(recorder, "negative_risk", lambda: call([atom()], eta=-0.125))
    refusal(recorder, "risk_below_domain", lambda: call([atom()], eta=1e-40))
    refusal(recorder, "nonfinite_child",
            lambda: call([atom()], child=lambda *_: float("nan")))
    refusal(recorder, "positive_child_risk_below_domain",
            lambda: call([atom(discount=0.001)], eta=1e-30))
