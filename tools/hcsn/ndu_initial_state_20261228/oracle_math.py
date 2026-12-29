"""Scalar analytical seeds for a separately declared fresh validation forward.

This helper has no model access and no executable experiment entry.
Float arithmetic is not an interval proof or a physical-law qualification.
"""
import math


def seeds(cost_rows, actor_rows, mode, kappa=1.0 / 16.0, temperature=1.0 / 8.0):
    if mode not in ("policy", "normalized_bellman"):
        raise ValueError("unknown_objective")
    if not 1 <= len(cost_rows) <= 4 or len(actor_rows) != len(cost_rows):
        raise ValueError("oracle_context_cap")
    if not 0.0 <= kappa <= 0.25 or not 0.03125 <= temperature <= 0.5:
        raise ValueError("oracle_profile")
    batch = len(cost_rows)
    growth = math.exp(kappa)
    cost_seeds, actor_seeds, roots = [], [], []
    for costs, logits in zip(cost_rows, actor_rows):
        if len(costs) != 21 or len(logits) != 5 or any(len(row) != 5 for row in logits):
            raise ValueError("oracle_shape")
        if (any(not math.isfinite(c) or not 0.0 <= c <= 4.0 for c in costs)
                or any(not math.isfinite(z) for row in logits for z in row)):
            raise ValueError("oracle_domain")
        terminal = [-c for c in costs]
        values = list(terminal)
        qs, weights = {}, {}
        for index in (4, 3, 2, 1, 0):
            children = (range(1, 5) if index == 0 else
                        range(5 + 4 * (index - 1), 9 + 4 * (index - 1)))
            row = [terminal[index]]
            for child in children:
                m = values[child]
                row.append(4.0 * growth * m / (4.0 + (1.0 - growth) * m))
            inputs = logits[index] if mode == "policy" else [q / temperature for q in row]
            shift = max(inputs)
            mass = [math.exp(x - shift) for x in inputs]
            total = math.fsum(mass)
            weight = [x / total for x in mass]
            value = (math.fsum(w * q for w, q in zip(weight, row)) if mode == "policy"
                     else temperature * (shift + math.log(total) - math.log(5.0)))
            values[index], qs[index], weights[index] = value, row, weight
        incoming = [0.0] * 21
        incoming[0] = 1.0 / batch
        g_seed = [0.0] * 21
        z_seed = [[0.0] * 5 for _ in range(5)]
        for index in range(5):
            eta = incoming[index]
            row, weight = qs[index], weights[index]
            g_seed[index] += eta * weight[0]
            if mode == "policy":
                for action in range(5):
                    z_seed[index][action] = eta * weight[action] * (row[action] - values[index])
            children = (range(1, 5) if index == 0 else
                        range(5 + 4 * (index - 1), 9 + 4 * (index - 1)))
            for action, child in enumerate(children, start=1):
                denominator = 4.0 + (1.0 - growth) * values[child]
                chi = 16.0 * growth / (denominator * denominator)
                incoming[child] += eta * weight[action] * chi
        for index in range(5, 21):
            g_seed[index] += incoming[index]
        roots.append(values[0])
        cost_seeds.append([-x for x in g_seed])
        actor_seeds.append(z_seed)
    return {"mean_root": math.fsum(roots) / batch, "roots": roots,
            "cost_seeds": cost_seeds, "actor_logits_seeds": actor_seeds,
            "contexts": batch, "value_nodes": 21 * batch,
            "decision_nodes": 5 * batch, "refine_edges": 20 * batch,
            "ordinary_model_forward": False}
