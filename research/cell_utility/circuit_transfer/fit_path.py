"""Collect optimizer iterates outside the timing experiment. Use identical solvers for timed stops."""
import json

import numpy as np
from scipy.optimize import minimize

from edit_pack import Batch
from hidden_edit import edit, loss, start, vector
from hidden_trial import matrix
from speed_trial import digest
from student import Adam
from teachers import HERE, NAMES, require

LIMITS = {"direct": 10, "adam": 128, "lbfgs": 128}
REFERENCE = json.loads((HERE/"speed_lock.json").read_bytes())


def inputs(study, new):
    _, old_x, old_y = matrix(study, [k for k in NAMES if k != new], 0)
    _, x, y = matrix(study, [new], 0)
    parent = edit(old_x, old_y, start(65, study.actions), 1)
    previous = REFERENCE["trials"][study.domain+"_"+new]
    require(digest(parent) == previous["parent"], "common parent")
    return x, y, parent


def train(x, y, prior, kernel, method, steps, observe=None):
    require(0 <= steps <= LIMITS[method], "iterations")
    batch = Batch.from_rows(x, y, True)
    net = batch.read(*prior)
    if observe:
        observe(net)
    if not steps:
        return net, 0
    if method == "direct":
        for _ in range(steps):
            net = kernel.sweep(batch, net, prior)
            if observe:
                observe(net)
        return net, steps
    if method == "adam":
        opt = Adam(net)
        for _ in range(steps):
            opt.update(batch.reverse(net, prior)[1])
            if observe:
                observe(net)
        return net, steps
    a, b = prior
    def unpack(w):
        return w[:a.size].reshape(a.shape), w[a.size:].reshape(b.shape)
    def obj(w):
        cost, jac = batch.reverse(unpack(w), prior)
        return cost, vector(jac)
    callback = (lambda point: observe(unpack(point))) if observe else None
    out = minimize(obj, vector(net), method="L-BFGS-B", jac=True,
                   callback=callback, options={"maxiter": steps})
    require(out.success or (out.status == 1 and out.nit == steps), "optimizer termination")
    return unpack(out.x), out.nfev


def run_one(study, new, compiler):
    x, y, prior = inputs(study, new)
    prior_fit = REFERENCE["trials"][study.domain+"_"+new]["updates"]
    records, models = {}, {}
    for arm, steps in LIMITS.items():
        nets = []
        def store(net):
            nets.append(tuple(v.copy() for v in net))
        final, evaluations = train(x, y, prior, compiler, arm, steps, store)
        require(digest(nets[-1]) == digest(final) and 1 < len(nets) <= steps+1, "iteration count")
        fingerprints = [digest(net) for net in nets]
        overlaps = {"direct": {1: "direct1", 3: "direct3"}, "adam": {32: "adam32", 96: "adam96"},
                    "lbfgs": {96: "lbfgs"}}[arm]
        for j, key in {0: "head", **overlaps}.items():
            if j < len(nets):
                require(fingerprints[j] == prior_fit["packed/"+key]["digest"], "previous checkpoint")
        values = [loss(x, y, net, prior) for net in nets]
        if arm == "direct":
            require(all(v <= u+1e-8 for u, v in zip(values, values[1:])), "monotonicity")
        records[arm] = dict(steps=len(nets)-1, evaluations=evaluations, loss=values, models=fingerprints)
        models[arm] = nets
    return records, models, prior
