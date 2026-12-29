"""Finite hard-law KL proximal control and declared shared-head projection.

The first two updates act on terminal distributions. Projection into one shared
parameter vector is evaluated separately; it has no unconditional improvement
guarantee. Original fixed B2 law, fee locations, and outer action logits remain.
"""
import math

import numpy as np


def distribution(bits, marginal):
    return tuple(math.prod(p if b else 1-p for b, p in zip(row, marginal)) for row in bits)


def relative_entropy(new, old):
    return math.fsum(p*math.log(p/q) for p, q in zip(new, old))


def joint_step(prior, risks, tau):
    logits = tuple(math.log(q)-tau*r for q, r in zip(prior, risks))
    shift = max(logits)
    weights = tuple(math.exp(v-shift) for v in logits)
    total = math.fsum(weights)
    return tuple(w/total for w in weights)


def product_sweep(bits, marginal, risks, tau):
    current, trace = list(marginal), []
    for m in range(4):
        before = distribution(bits, current)
        conditional = [math.fsum(r*math.prod(p if b else 1-p for j, (b, p)
                       in enumerate(zip(row, current)) if j != m)
                       for row, r in zip(bits, risks) if row[m] == b_m) for b_m in (0, 1)]
        old = current[m]
        logit = math.log(old/(1-old))-tau*(conditional[1]-conditional[0])
        current[m] = 1/(1+math.exp(-logit))
        after = distribution(bits, current)
        before_loss = math.fsum(q*r for q, r in zip(before, risks))
        after_loss = math.fsum(q*r for q, r in zip(after, risks))
        kl = relative_entropy(after, before)
        trace.append({"modality": m, "conditional_risk": conditional,
                      "old_p": old, "new_p": current[m], "old_risk": before_loss,
                      "new_risk": after_loss, "kl": kl,
                      "proximal_difference": after_loss-before_loss+kl/tau})
    return tuple(current), distribution(bits, current), trace


def nodes_and_credits(model, theta, baseline, banks, eta):
    nodes = []
    for c, (row, gamma) in enumerate(zip(baseline["rows"], baseline["context"]["posterior"])):
        leaves = [("stop", row["stop"], gamma*row["action"]["posterior"][0])]
        for m, continuation in enumerate(row["continuations"]):
            for k, (leaf, partial) in enumerate(zip(continuation["leaves"],
                                                    continuation["c0"]["child_partials"])):
                leaves.append((f"paid_{m}_{k}", leaf, gamma*row["action"]["posterior"][m+1]*partial))
        for name, leaf, seed in leaves:
            marginal = tuple(model.sigmoid(v) for v in leaf["logits"])
            risks = tuple(math.exp(-eta*r["joint"]) for r in banks[c])
            prior = distribution(leaf["bits"], marginal)
            nodes.append({"context": c, "name": name, "features": (*leaf["h"], 1.0),
                          "bits": leaf["bits"], "p": marginal, "q": prior,
                          "risks": risks, "seed": seed, "logits": leaf["logits"],
                          "risk_moment": math.fsum(q*r for q, r in zip(prior, risks)),
                          "old_value": leaf["value"]})
    return nodes


def graph_value(model, fixture, baseline, terminals):
    rows, children = [], []
    for c, (original, row) in enumerate(zip(baseline["rows"], fixture["rows"])):
        fees, start = row["fees"], c*9
        values = [terminals[start]-float(model.fraction(fees["static_total"][15]))]
        for m, law in enumerate(row["laws"]):
            pair = tuple(terminals[start+1+2*m+k]-float(model.fraction(fees["terminal"][m]))
                         for k in (0, 1))
            children.extend(pair)
            step = model.c0(pair, law)
            values.append(step["value"]-float(model.fraction(fees["current"][m]))
                          -float(model.fraction(fees["dynamic_root"])))
        action = model.ce(tuple(values), tuple(4*s for s in original["actor_sigmoid"]), fixture["eta"])
        rows.append(action["value"]-float(model.fraction(fees["critic"])))
    return model.ce(tuple(rows), (0.0, 0.0), fixture["eta"])["value"], children


def project_heads(theta, nodes, targets, eta, ridge):
    result, diagnostics = list(theta), []
    features = np.array([n["features"] for n in nodes], dtype=float)
    for m in range(4):
        delta = np.array([math.log(p[m]/(1-p[m]))-n["logits"][m]
                          for n, p in zip(nodes, targets)])
        weights = np.array([n["seed"]*n["p"][m]*(1-n["p"][m])
                            /(eta*n["risk_moment"]) for n in nodes])
        if np.any(weights <= 0):
            raise ValueError("Positive recursive leaf credit required")
        scale = np.sqrt(weights)
        matrix = np.vstack((features*scale[:, None], np.sqrt(ridge)*np.eye(4)))
        rhs = np.concatenate((delta*scale, np.zeros(4)))
        edit, residual, rank, singular = np.linalg.lstsq(matrix, rhs, rcond=None)
        for j in range(3):
            result[18+3*m+j] += float(edit[j])
        result[30+m] += float(edit[3])
        diagnostics.append({"modality": m, "rank": int(rank), "singular_values": singular.tolist(),
                            "edit": edit.tolist(), "weighted_residual": float(np.sum(weights*(features@edit-delta)**2)),
                            "max_logit_residual": float(np.max(np.abs(features@edit-delta)))})
    return tuple(result), diagnostics
