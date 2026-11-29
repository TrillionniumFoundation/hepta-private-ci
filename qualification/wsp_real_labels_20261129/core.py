"""Shared-head forward interventions and an explicit analytic-gradient comparator.

The secant writer does not call the gradient routine. It is supervised fitting
from full forward responses, not a claim that data or task feedback is free.
"""
import time

import numpy as np


def scores(x, text, w, cache=False):
    a, b = x @ w, text @ w
    an, bn = np.linalg.norm(a, axis=1, keepdims=True), np.linalg.norm(b, axis=1, keepdims=True)
    if min(an.min(), bn.min()) < 1e-12:
        raise ValueError("normalization singularity")
    u, v = a / an, b / bn
    z = 12 * u @ v.T
    return (z, (u, v, an, bn)) if cache else z


def softmax(z):
    q = np.exp(z - z.max(axis=1, keepdims=True))
    return q / q.sum(axis=1, keepdims=True)


def logsoftmax(z):
    a = z - z.max(axis=1, keepdims=True)
    return a - np.log(np.exp(a).sum(axis=1, keepdims=True))


def metrics(z, labels):
    losses = -logsoftmax(z)[np.arange(len(z)), labels]
    correct = z.argmax(axis=1) == labels
    return {key: {"nll": float(losses[mask].mean()), "top1": float(correct[mask].mean()), "n": int(mask.sum())}
            for key, mask in {"new": labels < 36, "old": labels >= 36, "all": np.ones(len(labels), dtype=bool)}.items()}


def retention_pass(m, p):
    return m["old"]["nll"] <= p["old"]["nll"] + .10 + 1e-12 and m["old"]["top1"] >= p["old"]["top1"] - .02 - 1e-12


def quality_pass(m, p):
    return retention_pass(m, p) and m["new"]["nll"] <= p["new"]["nll"] - .10 + 1e-12


def directions(x, text, labels, w0):
    _, singular, vt = np.linalg.svd(text, full_matrices=True)
    rank = int((singular > singular[0] * 1e-10).sum())
    null = vt[rank:].T
    if null.shape[1] < 1:
        raise ValueError("no exact text-null directions")
    k = x @ null
    new = labels < 36
    z = x @ w0
    template = text @ w0
    template /= np.linalg.norm(template, axis=1, keepdims=True)
    residual = np.linalg.norm(z[new], axis=1, keepdims=True) * template[labels[new]] - z[new]
    g_new = k[new].T @ k[new] / new.sum()
    g_old = k[~new].T @ k[~new] / (~new).sum()
    ridge = 1e-3 * np.trace(g_new + g_old) / null.shape[1]
    coeff = np.linalg.solve(g_new + g_old + ridge * np.eye(null.shape[1]), k[new].T @ residual / new.sum())
    left, values, right = np.linalg.svd(coeff, full_matrices=False)
    count = min(16, len(values))
    basis = np.einsum("ir,rj->rij", null @ left[:, :count], right[:count])
    if not np.allclose(basis.reshape(count, -1) @ basis.reshape(count, -1).T, np.eye(count), atol=1e-10):
        raise ValueError("direction orthogonality")
    fixed = np.einsum("r,rij->ij", values[:count], basis)
    return basis, fixed, null, {"text_rank": rank, "null_dim": null.shape[1], "singular_values": values.tolist(), "ridge": float(ridge), "max_text_basis_response": float(np.max(np.abs(np.einsum("ci,rij->rcj", text, basis))))}


def forward_probe(x, text, w0, basis):
    eps = .02 * np.linalg.norm(w0)
    responses = []
    for q in basis:
        a = scores(x, text, w0 + eps * q)
        b = scores(x, text, w0 - eps * q)
        response = (a - b) / (2 * eps)
        response -= response.mean(axis=1, keepdims=True)
        responses.append(response)
    return np.stack(responses, axis=-1), float(eps)


def secant_delta(j, parent, labels, basis, mode):
    mask = labels < 36
    y = labels.copy()
    if mode == "wrong_target":
        y[mask] = 6 * (y[mask] // 6) + (y[mask] % 6 + 1) % 6
    desired = 2 * (np.eye(72)[y[mask]] - softmax(parent[mask]))
    a = j[mask].reshape(-1, len(basis))
    b = j[~mask].reshape(-1, len(basis))
    gram = a.T @ a / len(a)
    if mode != "unprotected":
        gram += b.T @ b / len(b)
    coef = np.linalg.solve(gram + .001 * np.eye(len(basis)), a.T @ desired.ravel() / len(a))
    return np.einsum("r,rij->ij", coef, basis)


def capped(delta, w0):
    cap = .20 * np.linalg.norm(w0)
    return delta * min(1., cap / max(float(np.linalg.norm(delta)), 1e-30))


def choose(dev, text, labels, w0, candidates):
    p = metrics(scores(dev, text, w0), labels)
    records = []
    for name, weight in candidates:
        actual = weight.astype(np.float32).astype(np.float64)
        m = metrics(scores(dev, text, actual), labels)
        records.append({"name": name, "metrics": m, "retention_pass": retention_pass(m, p),
                        "quality_pass": quality_pass(m, p), "norm": float(np.linalg.norm(actual - w0))})
    eligible = [i for i, r in enumerate(records) if r["retention_pass"]]
    winner = min(eligible, key=lambda i: (records[i]["metrics"]["new"]["nll"], records[i]["norm"], i))
    return candidates[winner][1].astype(np.float32), {"index": winner, "name": records[winner]["name"], "candidates": records, "parent": p}


def objective_gradient(x, text, labels, w, w0, reference, basis=None):
    """Full two-sided normalization chain rule; traditional training comparator."""
    z, (u, v, an, bn) = scores(x, text, w, cache=True)
    p, l = softmax(z), logsoftmax(z)
    new = labels < 36
    g = np.empty_like(p)
    g[new] = p[new]
    g[np.flatnonzero(new), labels[new]] -= 1
    g[new] /= new.sum()
    g[~new] = (p[~new] - reference[~new]) / (~new).sum()
    loss = -l[np.flatnonzero(new), labels[new]].mean()
    loss += np.mean(np.sum(reference[~new] * (np.log(reference[~new]) - l[~new]), axis=1))
    du, dv = 12 * g @ v, 12 * g.T @ u
    da = (du - u * np.sum(du * u, axis=1, keepdims=True)) / an
    db = (dv - v * np.sum(dv * v, axis=1, keepdims=True)) / bn
    delta = w - w0
    loss += .001 * np.sum(delta * delta)
    gradient = x.T @ da + text.T @ db + .002 * delta
    if basis is not None:
        gradient = np.einsum("rij,ij->r", basis, gradient)
    return float(loss), gradient


def adam_candidates(x, text, labels, w0, reference, seconds, basis=None):
    start = time.perf_counter()
    variable = np.zeros(len(basis)) if basis is not None else w0.copy()
    m, v = np.zeros_like(variable), np.zeros_like(variable)
    snapshots = [("keep", w0.copy())]
    budget_snapshots = [("keep", w0.copy())]
    trace = []
    equal_count = 0
    terminal_equal = None
    for step in range(1, 129):
        w = w0 + np.einsum("r,rij->ij", variable, basis) if basis is not None else variable
        loss, grad = objective_gradient(x, text, labels, w, w0, reference, basis)
        m = .9 * m + .1 * grad
        v = .999 * v + .001 * grad * grad
        variable -= .003 * (m / (1 - .9**step)) / (np.sqrt(v / (1 - .999**step)) + 1e-8)
        if basis is not None:
            variable *= min(1., .20 * np.linalg.norm(w0) / max(np.linalg.norm(variable), 1e-30))
            current = w0 + np.einsum("r,rij->ij", variable, basis)
        else:
            variable = w0 + capped(variable - w0, w0)
            current = variable
        elapsed = time.perf_counter() - start
        trace.append({"step": step, "loss_before": loss, "elapsed": elapsed})
        if elapsed <= seconds:
            equal_count = step
            terminal_equal = current.copy()
            if step % 8 == 0:
                budget_snapshots.append((f"step{step}", current.copy()))
        if step in (32, 64, 128):
            snapshots.append((f"step{step}", current.copy()))
    if terminal_equal is not None and equal_count % 8:
        budget_snapshots.append((f"step{equal_count}", terminal_equal))
    return snapshots, budget_snapshots, trace, equal_count, time.perf_counter() - start
