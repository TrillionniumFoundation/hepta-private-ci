"""Trusted serial counterfactuals, never called by the coordinator."""
from itertools import permutations

import numpy as np
from scipy.linalg import cho_factor, cho_solve

import hybrid as h
from .. import clinc as c
from ..hidden_federated import server, verify
from ..hidden_fit import projection as p
from . import protocol as a


def public_code(y, member, seed):
    rng = np.random.default_rng(seed)
    rng.integers(2**30, size=10)
    labels = y.argmax(axis=1)
    local = np.zeros((len(y), 30))
    for d in range(10):
        local[:, 3*d:3*d+3] = np.where((labels == d)[:, None],
                                       member[:, None] == np.arange(3), -1.)
    return np.column_stack((2*y-1, local, a.signs(rng)[labels]))


def assign_public(x, y, seed, owners, restricted):
    """Single-array computation. Suppression applied as a row mask before summation."""
    labels = y.argmax(axis=1)
    points = p.unit(x[:, :-1])
    centers = a.dirs(seed)
    member = np.empty(len(y), np.uint8)
    updates = 8 if restricted else 0
    mass = []
    for step in range(updates+1):
        for d in range(10):
            ids = labels == d
            member[ids] = np.argmax(points[ids] @ centers[d].T, axis=1)
        if step == updates:
            break
        key = labels*3+member
        slot = key*4+owners
        allow = np.bincount(slot)[slot] >= 8
        mass.append(int(allow.sum()))
        for k in range(30):
            rows = allow & (key == k)
            if rows.any():
                mu = points[rows].mean(axis=0)
                norm = np.linalg.norm(mu)
                centers[k//3, k%3] = mu/(norm or 1.)
    return member, mass


def fit(x, y, seed, member):
    sign = public_code(y, member, seed)
    lo, hi = p.bounds(sign)
    target = sign
    factor = cho_factor(x.T @ x+np.eye(x.shape[1]), lower=True)
    best = np.inf
    for step in range(49):
        b = cho_solve(factor, x.T @ target)
        target = np.clip(x @ b, lo, hi)
        if step not in p.ROUNDS:
            continue
        for alpha in p.SCALES:
            scaled = alpha*b
            z = h.hidden(x, scaled)
            head = h.readout(z, y)
            objective = h.loss(z, y, scaled, head)
            if objective < best:
                model, choice, best = (scaled, head), [step, alpha], objective
    return model, choice


def change(old, fresh, y):
    labels = y.argmax(axis=1)
    delta = []
    for d in range(10):
        idx = labels == d
        delta.append(min(int((np.asarray(order)[old[idx]] != fresh[idx]).sum())
                         for order in permutations(range(3))))
    return dict(changed=sum(delta), affected=sum(v > 0 for v in delta))


def objective(x, y, model):
    b, head = model
    return h.loss(h.hidden(x, b), y, b, head)


def inspect(x, y, seed, owners, active, models, records, frozen=None):
    exact, path = p.train(x, y, seed)
    winner = path["candidates"][path["selected"]]
    choices = dict(exact=[winner["step"], winner["scale"]])
    refs = dict(exact=exact, sync_bp=c.endpoint(x, y, seed, "bp"))
    assignments = dict(exact=server.assignments(x, y, seed)[0])
    if frozen is not None:
        for key, name in (("sync_bp", "bp"), ("exact", "projection")):
            if c.model_hash(refs[key]) != frozen["models"][str(seed)][name]:
                raise ValueError("serial model drift")
    for name in ("restricted", "static"):
        membership, mass = assign_public(x, y, seed, owners, name == "restricted")
        if mass != records[name]["centroids"]["included_rows"]:
            raise ValueError("suppressed training mass mismatch")
        assignments[name] = membership
        refs[name], choices[name] = fit(x, y, seed, membership)
    for name, model in models.items():
        entry = records[name]
        entry["loss"] = objective(x, y, model)
        if name not in a.BP:
            members = assignments[a.rule(name)]
            checks = [a.commitment(members[owners == j]).hex() for j in active]
            entry["same_assignments"] = entry.pop("receipts") == checks
            if abs(entry["objective"]-entry["loss"]) >= 1e-9:
                raise ArithmeticError("bad distributed endpoint loss")
        if name not in refs:
            continue
        want = refs[name]
        gap = abs(objective(x, y, want)-entry["loss"])
        b, w = (verify.maximum(actual, expected) for actual, expected in zip(model, want, strict=True))
        same = name == "sync_bp" or entry["choice"] == choices[name]
        entry["verification"] = dict(hidden=b, readout=w, gap=gap, same_selection=same,
                                     passed=max(b, w) < 1e-7 and gap < 1e-9 and same
                                     and entry.get("same_assignments", True))
    return refs, assignments
