"""Exact finite witnesses for the declared trajectory-risk information state."""

import argparse
import hashlib
import itertools
import json
import platform
import sys
import time
import traceback
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

F = Fraction
PRECISIONS = (80, 120)
DECIMAL_TOLERANCE = Decimal("1e-70")
SIGNALS = ("A", "B")
ACTIONS = ("a", "b")
PAST = {"A": (F(4), F(1)), "B": (F(1), F(4))}
FUTURE = {"a": (F(1), F(4)), "b": (F(4), F(1))}
PRIOR = (F(1, 2), F(1, 2))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def dot(left, right):
    return sum((x * y for x, y in zip(left, right, strict=True)), F(0))


def decimal(value):
    value = F(value)
    return Decimal(value.numerator) / Decimal(value.denominator)


def encoded(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {str(key): encoded(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encoded(item) for item in value]
    return value


def worlds():
    return [
        {"signal": signal, "hidden_x": x, "probability": F(1, 4),
         "past_factor": PAST[signal][x]}
        for signal, x in itertools.product(SIGNALS, range(2))
    ]


def physical_partition(policy):
    return sum(
        (row["probability"] * row["past_factor"]
         * sum((policy[row["signal"]][a] * FUTURE[a][row["hidden_x"]]
                for a in ACTIONS), F(0)))
        for row in worlds()
    )


def hidden_reward_case():
    rows = worlds()
    require(sum(row["probability"] for row in rows) == 1, "world probabilities")
    histories = {}
    for signal in SIGNALS:
        selected = [row for row in rows if row["signal"] == signal]
        probability = sum(row["probability"] for row in selected)
        belief = tuple(sum(row["probability"] for row in selected
                           if row["hidden_x"] == x) / probability for x in range(2))
        nu = tuple(sum(row["probability"] * row["past_factor"] for row in selected
                       if row["hidden_x"] == x) / probability for x in range(2))
        mass = sum(nu)
        risk = tuple(item / mass for item in nu)
        values = {a: dot(nu, FUTURE[a]) for a in ACTIONS}
        future = {a: dot(belief, FUTURE[a]) for a in ACTIONS}
        histories[signal] = {"probability": probability, "belief": belief,
                             "nu": nu, "mass": mass, "risk": risk,
                             "full_conditional_partition": values,
                             "ordinary_future_partition": future}
    require(histories["A"]["belief"] == histories["B"]["belief"] == PRIOR,
            "same ordinary posterior")
    require(histories["A"]["mass"] == histories["B"]["mass"] == F(5, 2),
            "same risk mass")
    policies = []
    for choices in itertools.product(ACTIONS, repeat=2):
        policy = {signal: {a: F(a == choice) for a in ACTIONS}
                  for signal, choice in zip(SIGNALS, choices, strict=True)}
        root = physical_partition(policy)
        nested = sum(
            row["probability"] * row["past_factor"]
            * histories[row["signal"]]["ordinary_future_partition"][
                choices[SIGNALS.index(row["signal"])]]
            for row in rows
        )
        policies.append({"actions_at_A_B": choices, "root_partition": root,
                         "observed_nested_partition": nested})
    expected = (F(25, 4), F(4), F(17, 2), F(25, 4))
    require(tuple(row["root_partition"] for row in policies) == expected,
            "four history-policy partitions")
    require(all(row["observed_nested_partition"] == F(25, 4) for row in policies),
            "observed nested objective differs from full path objective")
    coefficients = tuple(physical_partition(
        {signal: {a: F(a == choice) for a in ACTIONS} for signal in SIGNALS}
    ) for choice in ACTIONS)
    require(coefficients == (F(25, 4), F(25, 4)), "all constant mixtures identity")
    mixtures = []
    for probability_a in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
        policy = {signal: {"a": probability_a, "b": 1 - probability_a}
                  for signal in SIGNALS}
        value = physical_partition(policy)
        require(value == F(25, 4), "ordinary-belief mixture witness")
        mixtures.append({"probability_a": probability_a, "partition": value})
    return {"worlds": rows, "histories": histories, "policies": policies,
            "mixture_coefficients": coefficients, "mixture_witnesses": mixtures,
            "best_partition": min(row["root_partition"] for row in policies),
            "compressed_partition": F(25, 4),
            "scope": "C/time/budget are identical; past signal I is lost only by compression"}


def revealed_reward_case():
    rows = worlds()
    visible = tuple((row["signal"], row["past_factor"]) for row in rows)
    require(len(set(visible)) == 4, "visible (I,W) identifies each world")
    histories = []
    for history in visible:
        subset = [row for row in rows
                  if (row["signal"], row["past_factor"]) == history]
        probability = sum(row["probability"] for row in subset)
        b = tuple(sum(row["probability"] for row in subset if row["hidden_x"] == x)
                  / probability for x in range(2))
        nu = tuple(sum(row["probability"] * row["past_factor"] for row in subset
                       if row["hidden_x"] == x) / probability for x in range(2))
        mass = sum(nu)
        u = tuple(value / mass for value in nu)
        require(u == b and mass == history[1], "visible rewards imply u=b")
        histories.append({"visible_history": history, "belief": b, "risk": u,
                          "mass": mass})
    policies = []
    for choices in itertools.product(ACTIONS, repeat=len(visible)):
        mapping = dict(zip(visible, choices, strict=True))
        value = sum(
            row["probability"] * row["past_factor"]
            * FUTURE[mapping[(row["signal"], row["past_factor"])]][row["hidden_x"]]
            for row in rows
        )
        policies.append({"actions_in_visible_history_order": choices,
                         "root_partition": value})
    best = min(row["root_partition"] for row in policies)
    require(len(policies) == 16 and best == F(5, 2), "revealed-policy optimum")
    require(max(row["root_partition"] for row in policies) == 10, "revealed maximum")
    return {"visible_history_order": visible, "histories": histories,
            "policies": policies, "best_partition": best,
            "policy_interface": "lookup uses observed (I,W), never latent X"}


def filter_case():
    b, u, mass = PRIOR, (F(4, 5), F(1, 5)), F(5, 2)
    likelihood = ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4)))
    stage, terminal, prefix = (F(2), F(1, 2)), (F(1), F(4)), PAST["A"]
    branches = []
    for y in range(2):
        p = sum(b[x] * likelihood[x][y] for x in range(2))
        transformed = tuple(u[x] * stage[x] * likelihood[x][y] for x in range(2))
        weight = sum(transformed)
        u_next = tuple(value / weight for value in transformed)
        alpha = weight / p
        direct_nu = tuple(b[x] * prefix[x] * stage[x] * likelihood[x][y] / p
                          for x in range(2))
        require(direct_nu == tuple(mass * value / p for value in transformed),
                "conditional nu requires physical observation normalization")
        require(sum(direct_nu) == mass * alpha, "mass update")
        require(F(1, 8) <= alpha <= 8, "exact-filter likelihood-ratio envelope")
        branches.append({"observation": y, "physical_probability": p,
                         "T_u": transformed, "w": weight, "risk_next": u_next,
                         "conditional_nu_next": direct_nu,
                         "conditional_mass_next": sum(direct_nu),
                         "physical_importance_weight": alpha,
                         "terminal_partition": dot(u_next, terminal)})
    total_weight = sum(row["w"] for row in branches)
    correct = sum(row["w"] * row["terminal_partition"] for row in branches)
    tilted_without_mass = sum(
        row["w"] / total_weight * row["terminal_partition"] for row in branches)
    ordinary_unweighted = sum(
        row["physical_probability"] * row["terminal_partition"] for row in branches)
    actual_weighted = sum(
        row["physical_probability"] * row["physical_importance_weight"]
        * row["terminal_partition"] for row in branches)
    joint_rows = []
    for x, y in itertools.product(range(2), repeat=2):
        probability = b[x] * likelihood[x][y]
        full_factor = prefix[x] * stage[x] * terminal[x]
        joint_rows.append({"hidden_x": x, "observation": y,
                           "probability": probability, "full_factor": full_factor,
                           "extra_weight": branches[y]["physical_importance_weight"]})
    full = sum(row["probability"] * row["full_factor"] for row in joint_rows)
    duplicated = sum(row["probability"] * row["full_factor"] * row["extra_weight"]
                     for row in joint_rows)
    require((total_weight, correct, tilted_without_mass, ordinary_unweighted)
            == (F(17, 10), F(2), F(20, 17), F(1180, 931)), "filter expectation values")
    require(actual_weighted == correct and full == mass * correct == 5,
            "physical and positive-kernel integrals agree")
    require(duplicated == F(77, 8) and duplicated != full, "double weighting changes target")
    require(tuple(row["w"] for row in branches) == (F(49, 40), F(19, 40)), "weights")
    return {"b": b, "u": u, "mass": mass, "likelihood": likelihood,
            "stage_factors": stage, "terminal_factors": terminal,
            "branches": branches, "tilted_probabilities": [
                row["w"] / total_weight for row in branches],
            "C": total_weight, "correct_normalized_partition": correct,
            "wrong_drop_C": tilted_without_mass, "wrong_unweighted_physical": ordinary_unweighted,
            "physical_weighted_partition": actual_weighted, "joint_worlds": joint_rows,
            "direct_full_partition": full, "wrong_double_weighted_partition": duplicated}


def improvement_case(hidden):
    old = {signal: {a: F(1, 2) for a in ACTIONS} for signal in SIGNALS}
    new = {}
    states = []
    for signal in SIGNALS:
        history = hidden["histories"][signal]
        k = {a: history["full_conditional_partition"][a] / history["mass"]
             for a in ACTIONS}
        best = min(ACTIONS, key=lambda a: k[a])
        new[signal] = {a: F(512, 513) if a == best else F(1, 513) for a in ACTIONS}
        old_local = sum(old[signal][a] * k[a] for a in ACTIONS)
        new_local = sum(new[signal][a] * k[a] for a in ACTIONS)
        residual = new_local - old_local
        occupancy = history["probability"] * history["mass"]
        states.append({"signal": signal, "K": k, "old": old[signal], "new": new[signal],
                       "old_partition": old_local, "new_partition": new_local,
                       "residual": residual, "weighted_occupancy": occupancy,
                       "rho_old": old_local - min(k.values()),
                       "rho_new": new_local - min(k.values())})
    old_root, new_root = physical_partition(old), physical_partition(new)
    optimum = hidden["best_partition"]
    difference = sum(row["weighted_occupancy"] * row["residual"] for row in states)
    old_bound = sum(row["weighted_occupancy"] * row["rho_old"] for row in states)
    new_bound = sum(row["weighted_occupancy"] * row["rho_new"] for row in states)
    require((old_root, new_root, optimum) == (F(25, 4), F(457, 114), F(4)), "root improvement")
    require(difference == new_root - old_root == F(-511, 228), "mass-weighted telescoping")
    require(old_bound == old_root - optimum == F(9, 4), "old residual optimality distance")
    require(new_bound == new_root - optimum == F(1, 114), "new residual optimality distance")
    require(all(row["residual"] == F(-511, 570) for row in states), "state improvement")
    return {"states": states, "old_root_partition": old_root, "new_root_partition": new_root,
            "optimal_root_partition": optimum, "weighted_performance_difference": difference,
            "old_residual_bound": old_bound, "new_residual_bound": new_bound,
            "lambda_over_log_2": F(5), "ordinary_posterior_tilt": old}


def decimal_checks(groups, precision):
    with localcontext() as context:
        context.prec = precision
        hidden, revealed, filtering, improved = groups
        metrics = {}
        for index, policy in enumerate(hidden["policies"]):
            actions = dict(zip(SIGNALS, policy["actions_at_A_B"], strict=True))
            value = sum(
                decimal(row["probability"]) *
                (decimal(row["past_factor"]).ln()
                 + decimal(FUTURE[actions[row["signal"]]][row["hidden_x"]]).ln()).exp()
                for row in hidden["worlds"]
            )
            expected = decimal(policy["root_partition"])
            require(abs(value - expected) <= DECIMAL_TOLERANCE, "log-reward full expectation")
            metrics[f"hidden_policy_{index}_ce"] = -value.ln()
        metrics["hidden_compression_ce_gap"] = (
            decimal(hidden["compressed_partition"] / hidden["best_partition"]).ln())
        for index, policy in enumerate(revealed["policies"]):
            metrics[f"revealed_policy_{index}_ce"] = -decimal(policy["root_partition"]).ln()
        for key in ("correct_normalized_partition", "wrong_drop_C",
                    "wrong_unweighted_physical", "direct_full_partition",
                    "wrong_double_weighted_partition"):
            metrics[f"filter_{key}_ce"] = -decimal(filtering[key]).ln()
        lam = Decimal(5) * Decimal(2).ln()
        metrics["lambda"] = lam
        for index, state in enumerate(improved["states"]):
            scores = {a: decimal(state["old"][a]) * (-lam * decimal(state["K"][a])).exp()
                      for a in ACTIONS}
            normalizer = sum(scores.values())
            q = {a: scores[a] / normalizer for a in ACTIONS}
            require(max(abs(q[a] - decimal(state["new"][a])) for a in ACTIONS)
                    <= DECIMAL_TOLERANCE, "Gibbs probability against rational root")
            forward = sum(q[a] * (q[a] / decimal(state["old"][a])).ln() for a in ACTIONS)
            reverse = sum(decimal(state["old"][a])
                          * (decimal(state["old"][a]) / q[a]).ln() for a in ACTIONS)
            descent = -decimal(state["residual"])
            require(abs((forward + reverse) / lam - descent) <= DECIMAL_TOLERANCE,
                    "Jeffreys identity")
            metrics[f"state_{index}_forward_kl"] = forward
            metrics[f"state_{index}_reverse_kl"] = reverse
            metrics[f"state_{index}_descent"] = descent
        metrics["root_ce_improvement"] = decimal(
            improved["old_root_partition"] / improved["new_root_partition"]).ln()
        metrics["old_ce_regret"] = decimal(
            improved["old_root_partition"] / improved["optimal_root_partition"]).ln()
        metrics["new_ce_regret"] = decimal(
            improved["new_root_partition"] / improved["optimal_root_partition"]).ln()
        require(metrics["root_ce_improvement"] > 0 and metrics["new_ce_regret"] > 0,
                "strict improvement is not exact optimality")
        return {key: str(value) for key, value in metrics.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    source = Path(__file__).read_bytes()
    report = {"schema": "hepta.belief_information.finite_oracle.v1", "status": "running",
              "scope": "exact finite mechanism oracle; no model, RNG, Torch, or scientific trial",
              "source": {"sha256": hashlib.sha256(source).hexdigest(), "bytes": len(source)},
              "python": platform.python_version(), "precisions": PRECISIONS,
              "cross_precision_tolerance": str(DECIMAL_TOLERANCE),
              "risk_schedule": {"eta0": "1", "beta_at_every_stage": "1"},
              "declared_groups": 4, "groups": []}
    wall, cpu = time.monotonic(), time.process_time()
    exit_code = 0
    try:
        require(__debug__, "optimized Python is outside the verification contract")
        hidden = hidden_reward_case()
        report["groups"].append({"name": "hidden_past_reward", "result": hidden, "passed": True})
        revealed = revealed_reward_case()
        report["groups"].append({"name": "observed_past_reward", "result": revealed, "passed": True})
        filtering = filter_case()
        report["groups"].append({"name": "filter_and_measure_changes", "result": filtering,
                                 "passed": True})
        improved = improvement_case(hidden)
        report["groups"].append({"name": "risk_state_policy_improvement", "result": improved,
                                 "passed": True})
        values = [hidden, revealed, filtering, improved]
        precision_results = {str(p): decimal_checks(values, p) for p in PRECISIONS}
        with localcontext() as context:
            context.prec = 120
            differences = {key: abs(Decimal(precision_results["80"][key])
                                    - Decimal(precision_results["120"][key]))
                           for key in precision_results["80"]}
            maximum = max(differences.values())
            require(maximum <= DECIMAL_TOLERANCE, "cross-precision agreement")
        report.update(status="passed", decimal_results=precision_results,
                      cross_precision_differences=differences,
                      max_cross_precision_difference=maximum)
    except Exception as error:
        exit_code = 1
        report.update(status="failed", error={"type": type(error).__name__,
                                             "message": str(error),
                                             "traceback": traceback.format_exc()})
        traceback.print_exc()
    report["internal_wall_seconds"] = time.monotonic() - wall
    report["internal_cpu_seconds"] = time.process_time() - cpu
    report["source_unchanged"] = Path(__file__).read_bytes() == source
    if not report["source_unchanged"]:
        report["status"] = "failed"
        exit_code = 1
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(encoded(report), indent=2, sort_keys=True,
                                    allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(destination)
    print(json.dumps({"status": report["status"], "groups_completed": len(report["groups"]),
                      "source_unchanged": report["source_unchanged"]}))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
