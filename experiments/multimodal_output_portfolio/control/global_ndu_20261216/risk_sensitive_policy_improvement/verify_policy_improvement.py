"""Deterministic policy-improvement oracle: Fraction and Decimal, no training/RNG.

The finite tree, intervals, projection examples and precisions are frozen below.
This is a mechanism oracle, not the continuous Hepta graph or a coverage trial.
"""
import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import sys
import time

F = Fraction
HALF = F(1, 2)
ETA = (F(1), HALF, F(1, 4))
GAMMA = ETA
STATES = ("root", "x", "y")
ACTIONS = ("STOP", "REFINE")
# Rewards are fixed multiples of log(2), not learned parameters.
MODEL = {
    "root": (0, (F(0), F(-1)), ((("absorb", F(1)),), (("x", HALF), ("y", HALF)))),
    "x": (1, (F(0), F(0)), ((("absorb", F(1)),), (("hx", F(1)),))),
    "y": (1, (F(4), F(0)), ((("absorb", F(1)),), (("hy", F(1)),))),
}
TERMINAL = {"absorb": F(0), "hx": F(4), "hy": F(0)}
LAMBDA_LOG2 = {"root": F(8), "x": F(4), "y": F(4)}
PRECISIONS = (80, 120)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def dot(left, right):
    return sum((a * b for a, b in zip(left, right)), F(0))


def power2(exponent):
    exponent = F(exponent)
    require(exponent.denominator == 1, "cohort power of two must be integral")
    n = exponent.numerator
    return F(2**n) if n >= 0 else F(1, 2**(-n))


def gibbs(pi, costs, lambda_log2):
    require(all(p > 0 for p in pi) and sum(pi) == 1, "positive normalized prior")
    weights = tuple(p * power2(-lambda_log2 * k) for p, k in zip(pi, costs))
    return tuple(w / sum(weights) for w in weights)


def evaluate(policy):
    values, costs = {}, {}

    def visit(node):
        if node in values:
            return values[node]
        if node in TERMINAL:
            values[node] = power2(-ETA[2] * TERMINAL[node])
        else:
            step, rewards, branches = MODEL[node]
            costs[node] = tuple(
                power2(-ETA[step] * rewards[a])
                * sum((prob * visit(nxt) for nxt, prob in branches[a]), F(0))
                for a in range(2)
            )
            values[node] = dot(policy[node], costs[node])
        return values[node]

    visit("root")
    return values, costs


def enumerate_paths(policy):
    rows = []

    def visit(node, probability, reward_units, labels, stage_factors, stop_index):
        if node in TERMINAL:
            units = reward_units + GAMMA[2] * TERMINAL[node]
            rows.append({
                "path": labels, "probability": probability,
                "terminal_index": 2 if stop_index is None else stop_index,
                "discounted_reward_log2_units": units,
                "stage_factors": stage_factors,
                "terminal_factor": power2(-ETA[2] * TERMINAL[node]),
                "trajectory_factor": power2(-units),
            })
            return
        step, rewards, branches = MODEL[node]
        for action in range(2):
            for nxt, chance in branches[action]:
                visit(
                    nxt, probability * policy[node][action] * chance,
                    reward_units + GAMMA[step] * rewards[action],
                    labels + [node + ":" + ACTIONS[action]],
                    stage_factors + [power2(-ETA[step] * rewards[action])],
                    step if action == 0 else stop_index,
                )

    visit("root", F(1), F(0), [], [], None)
    require(len(rows) == 5 and sum(r["probability"] for r in rows) == 1,
            "five complete structural paths must form a probability law")
    for row in rows:
        factor = row["terminal_factor"]
        for stage in row["stage_factors"]:
            factor *= stage
        require(factor == row["trajectory_factor"], "matched risk/discount timing")
    return rows


def direct_partition(rows):
    return sum((r["probability"] * r["trajectory_factor"] for r in rows), F(0))


def tree_case():
    old = {s: (HALF, HALF) for s in STATES}
    old_z, old_k = evaluate(old)
    new = {s: gibbs(old[s], old_k[s], LAMBDA_LOG2[s]) for s in STATES}
    new_z, new_k = evaluate(new)
    old_paths, new_paths = enumerate_paths(old), enumerate_paths(new)
    require(old_k["root"] == (F(1), F(11, 8)), "old root action partitions")
    require(old_z["root"] == F(19, 16) and new_z["root"] == F(134, 135),
            "frozen old/new partitions")
    require(direct_partition(old_paths) == old_z["root"], "old path/DP equality")
    require(direct_partition(new_paths) == new_z["root"], "new path/DP equality")
    expected_q = {"root": (F(8, 9), F(1, 9)),
                  "x": (F(1, 5), F(4, 5)), "y": (F(8, 9), F(1, 9))}
    require(new == expected_q, "exact Gibbs probabilities")
    advantage = {s: dot(new[s], old_k[s]) - old_z[s] for s in STATES}
    require(advantage == {"root": F(-7, 48), "x": F(-3, 20), "y": F(-7, 24)},
            "frozen statewise improvement margins")
    ordinary = {s: new["root"][1] * HALF for s in ("x", "y")}
    prefix_factor = power2(-ETA[0] * MODEL["root"][1][1])
    weighted = {s: ordinary[s] * prefix_factor for s in ordinary}
    require(set(ordinary.values()) == {F(1, 18)} and set(weighted.values()) == {F(1, 9)},
            "new-policy ordinary and positive-weight occupancies differ")
    correct = advantage["root"] + sum(weighted[s] * advantage[s] for s in ordinary)
    wrong = advantage["root"] + sum(ordinary[s] * advantage[s] for s in ordinary)
    require(correct == new_z["root"] - old_z["root"] == F(-421, 2160),
            "weighted performance difference")
    require(wrong == F(-23, 135) and wrong != correct, "ordinary occupancy counterexample")
    deterministic = []
    for choices in product(range(2), repeat=3):
        policy = {s: tuple(F(int(a == choice)) for a in range(2))
                  for s, choice in zip(STATES, choices)}
        values, _ = evaluate(policy)
        paths = enumerate_paths(policy)
        require(values["root"] == direct_partition(paths), "deterministic path/DP equality")
        deterministic.append({"choices": choices, "partition": values["root"], "paths": paths})
    best = min(row["partition"] for row in deterministic)
    winners = [row["choices"] for row in deterministic if row["partition"] == best]
    require(best == F(3, 4) and winners == [(1, 1, 0)], "all eight deterministic policies")
    return {"old_policy": old, "new_policy": new, "old_values": old_z,
            "new_values": new_z, "old_costs": old_k, "new_costs": new_k,
            "old_paths": old_paths, "new_paths": new_paths, "advantage": advantage,
            "ordinary_occupancy": ordinary, "weighted_occupancy": weighted,
            "correct_difference": correct, "wrong_difference": wrong,
            "deterministic_policies": deterministic, "optimal_partition": best}


def interval_row(truth, estimate, radius, candidate, prior):
    lower = tuple(k - radius for k in estimate)
    upper = tuple(k + radius for k in estimate)
    require(all(l <= k <= u for l, k, u in zip(lower, truth, upper)),
            "each interval must be centered at estimate and contain true K")
    difference = tuple(q - p for q, p in zip(candidate, prior))
    simple = dot(candidate, upper) - dot(prior, lower)
    tight = sum((d * (u if d > 0 else l)
                 for d, l, u in zip(difference, lower, upper)), F(0))
    vertices = [{"costs": ks, "advantage": dot(difference, ks)}
                for ks in product(*zip(lower, upper))]
    maximum = max(row["advantage"] for row in vertices)
    require(maximum == tight, "signed interval formula equals all-vertex maximum")
    require(not (simple <= 0) or tight <= 0, "simple gate must imply tight gate")
    require(not (tight <= 0) or all(v["advantage"] <= 0 for v in vertices),
            "accepted candidate must improve every allowed K")
    return {"true_costs": truth, "estimate": estimate, "radius": radius,
            "lower": lower, "upper": upper, "candidate": candidate,
            "simple_margin": simple, "tight_margin": tight,
            "simple_accept": simple <= 0, "tight_accept": tight <= 0,
            "truth_advantage": dot(difference, truth),
            "rectangle_maximum": maximum, "vertices": vertices}


def interval_case():
    truth, prior, radius = (F(1), F(11, 8)), (HALF, HALF), F(1, 8)
    rows = []
    for signs in product((-1, 1), repeat=2):
        estimate = tuple(k + sign * radius for k, sign in zip(truth, signs))
        candidate = gibbs(prior, estimate, F(8))
        row = interval_row(truth, estimate, radius, candidate, prior)
        row["observation_signs"] = signs
        row["fallback"] = interval_row(truth, estimate, radius, prior, prior)
        require(row["fallback"]["tight_margin"] == 0, "unchanged policy is safe")
        rows.append(row)
    require([r["tight_accept"] for r in rows] == [True, True, False, True],
            "small observed action gap must be rejected")
    require([r["simple_accept"] for r in rows] == [False, True, False, False],
            "frozen simple-gate outcomes")
    require(rows[2]["tight_margin"] == F(1, 48), "uncertain improvement must not pass")
    narrow = interval_row(truth, truth, F(1, 64), gibbs(prior, truth, F(8)), prior)
    require(narrow["simple_margin"] == F(-11, 96), "narrow simultaneous intervals")
    return {"scope": "deterministic interval algebra, not a coverage-probability trial",
            "adaptive_wide_rows": rows, "narrow_row": narrow}


def approximate_case():
    prior, estimate = (HALF, HALF), (F(3), F(1))
    candidate = gibbs(prior, estimate, F(1))
    margin = dot(prior, estimate) - dot(candidate, estimate)
    total_variation = sum(abs(q - p) for q, p in zip(candidate, prior)) / 2
    rows = []
    for error in (F(1, 10), F(1), F(2)):
        truth = (estimate[0] - error, estimate[1] + error)
        actual = dot(candidate, truth) - dot(prior, truth)
        bound = -margin + 2 * error * total_variation
        require(max(abs(k - h) for k, h in zip(truth, estimate)) == error,
                "uniform action error")
        require(actual == bound, "estimated-K margin bound is attained")
        rows.append({"error": error, "true_costs": truth, "actual_advantage": actual,
                     "bound": bound, "guaranteed_nonincrease": bound <= 0})
    projected = (F(49, 90), F(41, 90))
    projection_tv = sum(abs(p - q) for p, q in zip(projected, candidate)) / 2
    bound = -margin + (max(estimate) - min(estimate)) * projection_tv
    actual = dot(projected, estimate) - dot(prior, estimate)
    require(bound == actual == F(4, 45), "projection penalty bound is attained")
    return {"prior": prior, "estimated_costs": estimate, "proposal": candidate,
            "estimated_margin": margin, "action_error_rows": rows,
            "projection": {"policy": projected, "total_variation": projection_tv,
                           "bound": bound, "actual_advantage": actual}}


def decimal(value):
    value = F(value)
    return Decimal(value.numerator) / Decimal(value.denominator)


def kl(p, q):
    return sum((decimal(a) * (decimal(a) / decimal(b)).ln()
                for a, b in zip(p, q) if a != 0), Decimal(0))


def decimal_checks(tree, precision):
    metrics, entropy_rows, projection_rows, residual_rows = {}, [], [], []
    with localcontext() as context:
        context.prec = precision
        tolerance = Decimal(10) ** (-(precision - 10))
        log2 = Decimal(2).ln()
        for state in STATES:
            prior, proposal = tree["old_policy"][state], tree["new_policy"][state]
            costs = tree["old_costs"][state]
            step = decimal(LAMBDA_LOG2[state]) * log2
            forward, reverse = kl(proposal, prior), kl(prior, proposal)
            margin = dot(prior, costs) - dot(proposal, costs)
            identity_error = abs((forward + reverse) / step - decimal(margin))
            require(identity_error <= tolerance, "Jeffreys identity")
            greedy = min(range(2), key=lambda a: costs[a])
            comparator = tuple(F(int(a == greedy)) for a in range(2))
            three_point = (kl(comparator, prior) - kl(comparator, proposal) - forward) / step
            greedy_gap = dot(proposal, costs) - min(costs)
            require(abs(three_point - decimal(greedy_gap)) <= tolerance, "three-point identity")
            comparator_bound = -decimal(prior[greedy]).ln() / step
            pinsker_bound = decimal(sum(abs(q - p) for q, p in zip(proposal, prior))**2) / step
            require(decimal(greedy_gap) <= comparator_bound + tolerance, "greedy comparator bound")
            require(decimal(margin) + tolerance >= pinsker_bound, "Pinsker improvement bound")
            entropy_rows.append({"state": state, "margin": margin, "forward_kl": forward,
                                 "reverse_kl": reverse, "identity_error": identity_error,
                                 "greedy_gap": greedy_gap, "three_point": three_point,
                                 "greedy_gap_bound": comparator_bound, "pinsker_bound": pinsker_bound})
            metrics[state + ".forward_kl"] = forward
            metrics[state + ".reverse_kl"] = reverse
        prior, costs = (HALF, HALF), (F(3), F(1))
        target = gibbs(prior, costs, F(1))
        choices = (("prior", prior), ("target", target),
                   ("pass", (F(1, 3), F(2, 3))),
                   ("fail", (F(49, 90), F(41, 90))))
        for label, candidate in choices:
            left = kl(candidate, target) - kl(prior, target)
            advantage = dot(candidate, costs) - dot(prior, costs)
            right = kl(candidate, prior) + log2 * decimal(advantage)
            require(abs(left - right) <= tolerance, "baseline-relative forward-KL identity")
            accepted = left <= 0
            require(accepted == (label != "fail"), "projection pass/fail predicate")
            projection_rows.append({"label": label, "policy": candidate,
                                    "forward_kl_difference": left, "identity_rhs": right,
                                    "advantage": advantage, "accepted": accepted})
            metrics["projection." + label] = left
        target_one = gibbs(prior, (F(1), F(4)), F(1))
        shared = tuple((a + b) / 2 for a, b in zip(target_one, target))
        require(shared == (F(49, 90), F(41, 90)), "shared cross-entropy minimizer")
        target_mean = (target_one[0] + target[0]) / 2
        derivative = -target_mean / shared[0] + (1 - target_mean) / (1 - shared[0])
        curvature = target_mean / shared[0]**2 + (1 - target_mean) / (1 - shared[0])**2
        require(derivative == 0, "exact shared projection stationarity")
        require(curvature > 0, "strictly convex scalar cross-entropy projection")
        old_loss = (kl(target_one, prior) + kl(target, prior)) / 2
        new_loss = (kl(target_one, shared) + kl(target, shared)) / 2
        require(new_loss < old_loss, "aggregate reverse-KL projection loss improves")
        shared_partition = dot(shared, costs)
        require(shared_partition == F(94, 45) > dot(prior, costs), "root policy worsens")
        projection_counterexample = {
            "targets": (target_one, target), "shared_policy": shared,
            "projection_derivative": derivative, "projection_curvature": curvature,
            "old_training_loss": old_loss, "new_training_loss": new_loss,
            "old_root_partition": F(2), "new_root_partition": shared_partition,
            "root_ce_loss": decimal(F(47, 45)).ln()}
        metrics["projection.old_loss"], metrics["projection.new_loss"] = old_loss, new_loss
        metrics["projection.root_loss"] = projection_counterexample["root_ce_loss"]
        optimal_policy = {"root": (F(0), F(1)), "x": (F(0), F(1)), "y": (F(1), F(0))}
        for label, policy in (("old", tree["old_policy"]), ("new", tree["new_policy"]),
                              ("optimal", optimal_policy)):
            values, actions = evaluate(policy)
            residual = {s: values[s] - min(actions[s]) for s in STATES}
            expected = {"old": {"root": F(3, 16), "x": F(1, 4), "y": F(3, 8)},
                        "new": {"root": F(8, 135), "x": F(1, 10), "y": F(1, 12)},
                        "optimal": {s: F(0) for s in STATES}}
            require(residual == expected[label], "frozen uniform Bellman residuals")
            require(all(r >= 0 for r in residual.values()), "nonnegative Bellman residual")
            bound = residual["root"] + 2 * max(residual["x"], residual["y"])
            require(bound == {"old": F(15, 16), "new": F(7, 27), "optimal": F(0)}[label],
                    "frozen propagated optimality bounds")
            partition_gap = values["root"] - tree["optimal_partition"]
            require(F(0) <= partition_gap <= bound, "uniform residual optimality bound")
            z_min = F(1, 2)  # Exact full-tree reward support [-log 2,+log 2].
            ce_gap = (decimal(values["root"]) / decimal(tree["optimal_partition"])).ln()
            ce_bound = (1 + decimal(bound / z_min)).ln()
            require(ce_gap <= ce_bound + tolerance, "CE regret conversion")
            residual_rows.append({"policy": label, "residual": residual, "partition_gap": partition_gap,
                                  "bound": bound, "root_lower_partition": z_min,
                                  "ce_regret": ce_gap, "ce_bound": ce_bound})
            metrics[label + ".ce"] = -decimal(values["root"]).ln()
            metrics[label + ".ce_regret"], metrics[label + ".ce_bound"] = ce_gap, ce_bound
        neutral_q = gibbs(prior, (F(-1), F(0)), F(1))
        neutral_noop = gibbs(prior, (F(1), F(1)), F(1))
        gain = dot(neutral_q, (F(1), F(0))) - HALF
        require(neutral_noop == prior and neutral_q == (F(2, 3), F(1, 3)) and gain == F(1, 6),
                "risk-neutral partition degeneracy and separate reward update")
        neutral_kl = (kl(neutral_q, prior) + kl(prior, neutral_q)) / log2
        require(abs(neutral_kl - decimal(gain)) <= tolerance, "neutral Gibbs gain identity")
        metrics["neutral.kl_gain"] = neutral_kl
        for label in ("old", "new"):
            rows = tree[label + "_paths"]
            direct = sum((decimal(row["probability"])
                          * (-decimal(row["discounted_reward_log2_units"]) * log2).exp()
                          for row in rows), Decimal(0))
            require(abs(direct - decimal(tree[label + "_values"]["root"])) <= tolerance,
                    "independent Decimal trajectory exponential expectation")
            metrics[label + ".decimal_path_partition"] = direct
        return {"precision": precision, "tolerance": tolerance, "entropy": entropy_rows,
                "forward_projection": projection_rows, "shared_projection": projection_counterexample,
                "optimality_residual": residual_rows,
                "neutral": {"partition_update": neutral_noop, "reward_update": neutral_q, "gain": gain},
                "metrics": metrics}


def jsonable(value):
    if isinstance(value, F):
        return str(value.numerator) + "/" + str(value.denominator)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {key: jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    report = {"status": "running", "cohort": "risk_sensitive_policy_improvement_finite_v1",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "python": platform.python_version(), "precisions": PRECISIONS,
              "random_draws": 0, "training_steps": 0, "scientific_trials": 0,
              "natural_modalities_executed": 0, "completed_checks": []}
    try:
        report["tree"] = tree = tree_case()
        report["completed_checks"].append("finite_tree_paths_and_weighted_occupancy")
        report["simultaneous_intervals"] = interval_case()
        report["completed_checks"].append("data_centered_intervals_and_all_vertices")
        report["approximate_margins"] = approximate_case()
        report["completed_checks"].append("uniform_action_and_projection_error_margins")
        report["decimal_runs"] = runs = []
        for precision in PRECISIONS:
            runs.append(decimal_checks(tree, precision))
        report["completed_checks"].extend(("jeffreys_and_forward_projection",
                                           "uniform_bellman_residual_optimality",
                                           "neutral_boundary"))
        with localcontext() as context:
            context.prec = 130
            differences = {key: abs(runs[0]["metrics"][key] - runs[1]["metrics"][key])
                           for key in runs[0]["metrics"]}
            require(max(differences.values()) <= Decimal("1e-70"), "80/120 digit agreement")
        report["cross_precision_absolute_differences"] = differences
        report["completed_checks"].append("independent_precision_agreement")
        report["status"] = "passed"
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
    report["wall_seconds"] = time.perf_counter() - started
    report["cpu_seconds"] = time.process_time() - cpu
    args.output.write_text(json.dumps(jsonable(report), indent=2, sort_keys=True,
                                      allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "checks": len(report["completed_checks"]),
                      "output": str(args.output), "source_sha256": report["source_sha256"]}))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())

