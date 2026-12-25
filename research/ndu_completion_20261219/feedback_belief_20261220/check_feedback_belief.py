"""Exact public-feedback control checks; no learned model or external execution."""

import argparse
import hashlib
import itertools
import json
import platform
import time
from datetime import datetime, timezone
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path


def require(condition, message):
    if not condition:
        raise AssertionError(message)


@lru_cache(None)
def plans(budget):
    result = [("stop",)]
    if budget:
        children = plans(budget - 1)
        result.extend((a, child) for a in ("text", "image") for child in children)
        result.extend(("probe", left, right) for left in children for right in children)
    return tuple(result)


def stop_value(theta, mask):
    return F(1) if mask & (1 << theta) else F(1, 4)


def make_solvers(accuracy, probe_fee, probe_discount, refine_fee, refine_discount):
    @lru_cache(None)
    def evaluate(plan, theta, mask):
        """Simulator only: theta never appears in the policy's input."""
        action = plan[0]
        if action == "stop":
            return stop_value(theta, mask)
        if action in ("text", "image"):
            bit = 1 if action == "text" else 2
            return -refine_fee + refine_discount * evaluate(plan[1], theta, mask | bit)
        left_probability = accuracy if theta == 0 else 1 - accuracy
        continuation = left_probability * evaluate(plan[1], theta, mask)
        continuation += (1 - left_probability) * evaluate(plan[2], theta, mask)
        return -probe_fee + probe_discount * continuation

    @lru_cache(None)
    def belief(budget, mask, probability, erase_feedback=False):
        values = {"stop": probability * stop_value(0, mask)
                  + (1 - probability) * stop_value(1, mask)}
        if budget:
            for action, bit in (("text", 1), ("image", 2)):
                values[action] = -refine_fee + refine_discount * belief(
                    budget - 1, mask | bit, probability, erase_feedback)[0]
            continuation = F(0)
            for observed in (0, 1):
                likelihood0 = accuracy if observed == 0 else 1 - accuracy
                likelihood1 = 1 - likelihood0
                mass = probability * likelihood0 + (1 - probability) * likelihood1
                if mass:
                    posterior = probability if erase_feedback else probability * likelihood0 / mass
                    continuation += mass * belief(budget - 1, mask, posterior, erase_feedback)[0]
            values["probe"] = -probe_fee + probe_discount * continuation
        action = max(values, key=values.get)
        return values[action], action, values

    @lru_cache(None)
    def weighted(budget, mask, weight0, weight1):
        values = [weight0 * stop_value(0, mask) + weight1 * stop_value(1, mask)]
        if budget:
            for bit in (1, 2):
                values.append(-refine_fee * (weight0 + weight1) + weighted(
                    budget - 1, mask | bit, refine_discount * weight0,
                    refine_discount * weight1))
            continuation = F(0)
            for observed in (0, 1):
                likelihood0 = accuracy if observed == 0 else 1 - accuracy
                continuation += weighted(budget - 1, mask,
                                         probe_discount * weight0 * likelihood0,
                                         probe_discount * weight1 * (1 - likelihood0))
            values.append(-probe_fee * (weight0 + weight1) + continuation)
        return max(values)

    return evaluate, belief, weighted


def hidden_discount_checks():
    """An exact history-compression counterexample, not a real clock claim."""
    priors = (F(1, 2), F(1, 2))
    discount = ((F(1), F(1, 4)), (F(1, 4), F(1)))
    records = []
    for observed in (0, 1):
        physical = tuple(p * F(1, 2) for p in priors)
        weighted = tuple(physical[x] * discount[observed][x] for x in (0, 1))
        ordinary = tuple(x / sum(physical) for x in physical)
        tilted = tuple(x / sum(weighted) for x in weighted)
        require(ordinary == priors, "observation must not reveal the hidden state")
        require(tilted[observed] == F(4, 5), "discount-weighted posterior mismatch")
        records.append({"observed": observed, "physical": ordinary,
                        "weighted_branch": weighted, "tilted": tilted})
    best_history = sum(max(row["weighted_branch"]) for row in records)
    best_collapsed = max(sum(row["weighted_branch"][a] for row in records) for a in (0, 1))
    require((best_history, best_collapsed) == (F(1, 2), F(5, 16)), "hidden-discount regret")
    # A zero utility weight does not remove a physically possible budget violation.
    physical, weighted, costs, budget = (F(1, 2), F(1, 2)), (F(1, 2), F(0)), (1, 2), 1
    physical_legal = all(costs[x] <= budget for x in (0, 1) if physical[x])
    weighted_legal = all(costs[x] <= budget for x in (0, 1) if weighted[x])
    require(not physical_legal and weighted_legal, "physical support must govern hard constraints")
    return {"branches": records, "history_value": best_history,
            "collapsed_posterior_value": best_collapsed, "loss": best_history - best_collapsed,
            "zero_discount_physical_legal": physical_legal,
            "zero_discount_weighted_legal": weighted_legal}


def run(protocol):
    rows, comparison_count = [], 0
    probe_discount, refine_discount = map(F, protocol["discounts"])
    refine_fee = F(protocol["refine_fee"])
    grid = itertools.product(protocol["priors"], protocol["accuracies"],
                             protocol["probe_fees"], protocol["budgets"])
    for prior_s, accuracy_s, probe_fee_s, budget in grid:
        prior, accuracy, probe_fee = map(F, (prior_s, accuracy_s, probe_fee_s))
        evaluate, belief, weighted = make_solvers(
            accuracy, probe_fee, probe_discount, refine_fee, refine_discount)
        best, best_plan, ties, value_digest = None, None, 0, hashlib.sha256()
        for plan in plans(budget):
            value = prior * evaluate(plan, 0, 0) + (1 - prior) * evaluate(plan, 1, 0)
            value_digest.update((json.dumps(plan, separators=(",", ":")) + ":" + str(value) + "\n").encode())
            if best is None or value > best:
                best, best_plan, ties = value, plan, 1
            elif value == best:
                ties += 1
        exact, action, action_values = belief(budget, 0, prior)
        weighted_value = weighted(budget, 0, prior, 1 - prior)
        blind = belief(budget, 0, prior, True)[0]
        require(exact == best == weighted_value, "public-plan / belief / weighted DP disagreement")
        require(blind <= exact, "erasing observations cannot improve the optimum")
        comparison_count += len(plans(budget))
        rows.append({"prior": prior, "accuracy": accuracy, "probe_fee": probe_fee,
                     "budget": budget, "plans": len(plans(budget)), "belief": exact,
                     "weighted": weighted_value, "enumerated": best, "feedback_erased": blind,
                     "feedback_gain": exact - blind, "root_action": action,
                     "action_values": action_values, "optimal_plan": best_plan, "ties": ties,
                     "enumerated_plan_values_sha256": value_digest.hexdigest()})
    selected = next(row for row in rows if (row["prior"], row["accuracy"], row["probe_fee"], row["budget"])
                    == (F(1, 2), F(3, 4), F(1, 32), 2))
    require((selected["belief"], selected["feedback_erased"], selected["root_action"])
            == (F(353, 800), F(83, 200), "probe"), "predeclared noisy-feedback values")
    same_signal_rows = [row for row in rows if row["accuracy"] == F(1, 2)]
    require(all(row["feedback_gain"] == 0 for row in same_signal_rows), "uninformative feedback gain")
    return rows, {"models": len(rows), "enumerated_policies": comparison_count,
                  "plan_counts_by_budget": {str(b): len(plans(b)) for b in protocol["budgets"]},
                  "strict_feedback_gain_models": sum(row["feedback_gain"] > 0 for row in rows),
                  "maximum_feedback_gain": max(row["feedback_gain"] for row in rows),
                  "selected_noisy_feedback": selected, "hidden_discount": hidden_discount_checks()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-directory", required=True, type=Path)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    protocol = json.loads((source / "PROTOCOL.json").read_text())
    files = ("check_feedback_belief.py", "THEORY_ZH.md", "PROTOCOL.json")
    hashes_before = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in files}
    args.output_directory.mkdir(parents=True, exist_ok=False)
    started, wall = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    rows, summary = run(protocol)
    elapsed = time.perf_counter() - wall
    hashes_after = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in files}
    require(hashes_before == hashes_after, "source changed during execution")
    summary.update({"status": "PASS", "started_utc": started, "python": platform.python_version(),
                    "elapsed_seconds": elapsed, "inputs": hashes_before,
                    "scope": "Exact finite artificial models; no neural or HIA execution"})
    result_text = "".join(json.dumps(row, ensure_ascii=False, default=str, separators=(",", ":")) + "\n" for row in rows)
    (args.output_directory / "MODELS.jsonl").write_text(result_text)
    summary["models_sha256"] = hashlib.sha256(result_text.encode()).hexdigest()
    (args.output_directory / "SUMMARY.json").write_text(json.dumps(summary, ensure_ascii=False, default=str, indent=2) + "\n")
    print(json.dumps({"status": summary["status"], "models": summary["models"],
                      "enumerated_policies": summary["enumerated_policies"],
                      "elapsed_seconds": elapsed, "output": str(args.output_directory)}))


if __name__ == "__main__":
    main()
