"""Development-only scoring after all policy decisions; never used by the policy."""
from collections import Counter
import math

from policy_math import g, outcome


def ce(eta, returns):
    mean_u = math.fsum(g(eta, value) for value in returns) / len(returns)
    return mean_u if eta == 0 else -math.log1p(-eta * mean_u) / eta


def evaluate(decisions, episodes):
    by_key = {e["key"]: e for e in episodes}
    rows = []
    for decision in decisions:
        episode, step = by_key[decision["cohort"]], decision["stop_node"]
        costs = {0: 2, 1: 4, 7: 16}
        fixed = {str(k): outcome(c, episode["quality"][k])
                 for k, c in costs.items() if c <= decision["budget"]}
        value = outcome(costs[step], episode["quality"][step])
        rows.append({"cohort": episode["key"], "budget": decision["budget"],
                     "eta0": decision["eta0"], "stop_node": step,
                     "selected_batch_quality": episode["quality"][step],
                     "counterfactual_batch_nfe": costs[step], "return": value,
                     "constant_returns": fixed, "hindsight_upper_return": max(fixed.values())})
    cells = []
    groups = list(dict.fromkeys(r["cohort"].split("_", 1)[1].removesuffix("_steps25") for r in rows))
    for group in groups:
        for budget in (2, 4, 16):
            for eta in (0.0, 0.125, 1.0, 2.0):
                selected = [r for r in rows if r["budget"] == budget and r["eta0"] == eta
                            and r["cohort"].split("_", 1)[1].removesuffix("_steps25") == group]
                if len(selected) != 3:
                    raise AssertionError("Three paired seed-level batch returns required")
                returns = [r["return"] for r in selected]
                cells.append({"group": group, "budget": budget, "eta0": eta,
                              "cohorts": [r["cohort"] for r in selected], "policy_returns": returns,
                              "policy_ce": ce(eta, returns),
                              "mean_batch_quality": math.fsum(r["selected_batch_quality"] for r in selected) / 3,
                              "mean_counterfactual_nfe": math.fsum(r["counterfactual_batch_nfe"] for r in selected) / 3,
                              "stop_counts": dict(Counter(str(r["stop_node"]) for r in selected)),
                              "constant_ce": {k: ce(eta, [r["constant_returns"][k] for r in selected])
                                              for k in selected[0]["constant_returns"]},
                              "hindsight_ce": ce(eta, [r["hindsight_upper_return"] for r in selected])})
    if len(rows) != 144 or len(cells) != 48:
        raise AssertionError("All registered budgets, risks and conditions must remain")
    return {"rows": rows, "cells": cells, "new_model_calls": 0,
            "scope": "Old-content in-sample descriptive evaluation; not blind validation or actual savings."}
