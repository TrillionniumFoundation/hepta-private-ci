"""Prospective finite-law identities and domain checks; invoked only by the runner."""
from decimal import Decimal
import math

from clock import Action, Atom, example_graph
from oracle import all_policies
from transformed import ExponentialClock, ce_from_u, g, project_terminal, risk


def path_rows(paths):
    return [{"probability": str(p), "return": str(value), "physical_spent": spent}
            for p, value, spent in paths]


def finite_checks(protocol, record):
    tolerance = protocol["scalar_tolerance"]
    graphs = {row["name"]: example_graph(tuple(row["discounts"]), tuple(row["root_costs"]))
              for row in protocol["profiles"]}
    for name, graph in graphs.items():
        controller = ExponentialClock(graph)
        for eta in protocol["risks"]:
            budget_values = {}
            for budget in protocol["budgets"]:
                best, possible = all_policies(graph, budget, eta)
                for exact_u, exact_ce, policy, moment, paths in possible:
                    actual_u = controller.value_u("root", budget, eta, policy)[0]
                    actual_ce = ce_from_u(actual_u, eta)
                    legacy_ce = controller.value("root", budget, eta, policy)[0]
                    error = max(float(abs(Decimal.from_float(actual_u) - exact_u)),
                                float(abs(Decimal.from_float(actual_ce) - exact_ce)),
                                float(abs(Decimal.from_float(legacy_ce) - exact_ce)))
                    record("finite_fixed", error <= tolerance and all(spent <= budget for _, _, spent in paths),
                           profile=name, eta=eta, budget=budget, policy=policy, u=actual_u,
                           ce=actual_ce, legacy_ce=legacy_ce, exact_u=str(exact_u),
                           exact_ce=str(exact_ce), moment=str(moment), error=error, paths=path_rows(paths))
                value = controller.value_u("root", budget, eta)[0]
                recovered = ce_from_u(value, eta)
                error = max(float(abs(Decimal.from_float(value) - best[0])),
                            float(abs(Decimal.from_float(recovered) - best[1])))
                record("finite_optimal", error <= tolerance, profile=name, eta=eta,
                       budget=budget, u=value, ce=recovered, exact_u=str(best[0]),
                       exact_ce=str(best[1]), direct_policy=best[2], error=error,
                       feasible_policy_count=len(possible))
                budget_values[budget] = (value, recovered, best[0], best[1])
            low, high = (budget_values[b] for b in protocol["budgets"])
            record("budget_monotone", high[0] >= low[0] - tolerance
                   and high[1] >= low[1] - tolerance and high[2] >= low[2] and high[3] >= low[3],
                   profile=name, eta=eta, u=[low[0], high[0]], ce=[low[1], high[1]])
        record("budget2_infeasible", not controller.feasible("root", 2), profile=name)

    zero = ExponentialClock(graphs["zero_c12"])
    invalid = {"root": "observe", "fast": "safe", "slow": "risky"}
    try:
        zero.value_u("root", 3, 1., invalid)
    except ValueError:
        rejected = True
    else:
        rejected = False
    record("zero_discount_policy", rejected, case="the_chosen_D0_continuation_still_needs_cost2")
    zero_values = [zero.value_u("root", 4, 1., {**invalid, "slow": name})[0]
                   for name in ("safe", "risky")]
    record("zero_discount_policy", zero_values[0] == zero_values[1],
           case="D0_erases_utility_after_legal_completion", values=zero_values)
    amplification = math.fsum(atom.probability * atom.discount * math.exp(-2 * atom.reward)
                              for atom in graphs["unit_c12"]["root"][0].atoms)
    record("noncontraction", amplification > 1, registered_G=amplification,
           reason="Unit discount and negative immediate reward can amplify continuation error.")
    correlated = [all_policies(graphs[name], 3, 1.)[0] for name in ("mixed_c12", "mixed_c21")]
    record("joint_correlation", correlated[1][1] > correlated[0][1],
           budget=3, eta=1., profiles=["mixed_c12", "mixed_c21"],
           global_ce=[str(row[1]) for row in correlated], policies=[row[2] for row in correlated])

    naive_errors = []
    for eta in protocol["risks"]:
        for reward in (-1., 0., .5, 2.5):
            risk_decimal, payoff = Decimal.from_float(float(eta)), Decimal.from_float(reward)
            exact = payoff if eta == 0 else (1 - (-risk_decimal * payoff).exp()) / risk_decimal
            value = g(eta, reward)
            restored = ce_from_u(value, eta)
            error = max(float(abs(Decimal.from_float(value) - exact)), abs(restored - reward))
            naive = reward if eta == 0 else (1 - math.exp(-eta * reward)) / eta
            naive_error = float(abs(Decimal.from_float(naive) - exact))
            if eta == 1e-14:
                naive_errors.append(naive_error)
            record("primitive", error <= tolerance, eta=eta, reward=reward,
                   stable_u=value, restored_ce=restored, exact_u=str(exact), error=error,
                   naive_subtraction_u=naive, naive_absolute_error=naive_error)
    record("naive_instability", max(naive_errors) > 1e-6,
           max_naive_error_at_eta_1e_minus14=max(naive_errors),
           interpretation="Diagnostic of the deliberately unstable 1-exp implementation.")

    invalid_mass = {"root": (Action("bad", (Atom(.49, 0., 1., 0, None),
                                           Atom(.51, 0., 1., 0, None))),)}
    probes = (
        ("negative_eta", lambda: risk(-.1)),
        ("eta_outside_profile", lambda: risk(2.00001)),
        ("nonfinite_head", lambda: project_terminal(math.nan, 1.)),
        ("nonpositive_moment", lambda: ce_from_u(1., 1.)),
        ("unsupported_probability_profile", lambda: ExponentialClock(invalid_mass)),
        ("negative_physical_budget", lambda: zero.value_u("root", -1, 1.)),
    )
    for name, call in probes:
        try:
            call()
        except ValueError as exc:
            record("domain_errors", True, case=name, exception=str(exc))
        else:
            record("domain_errors", False, case=name)
    return graphs
