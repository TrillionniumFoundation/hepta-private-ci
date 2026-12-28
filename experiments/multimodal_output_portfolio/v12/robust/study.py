"""Train strip readers and measure fitted, deployment, and shift gaps."""
from hashlib import sha256
import json
import math

import numpy as np

from history import (BITS, COST, ETA, FEE, INPUTS, LIMIT, Plans, TRUTH, assess,
                     deploy, optimize, validation_bound)

SEED = 1272026
ERROR = np.array([.04, .07, .04, .07])


def digit_panels():
    from sklearn.datasets import load_digits
    x, y = load_digits(return_X_y=True)
    assert x.shape == (1797, 64)
    digest = sha256(x.astype("u1").tobytes()+y.astype("u1").tobytes()).hexdigest()
    order = np.random.default_rng(SEED).permutation(len(y))
    x, y = x[order].reshape(-1, 8, 8)/16, y[order]
    votes = []
    margins = []
    for m in range(4):
        feature = x[:, :, m::4].reshape(len(y), -1)
        d = (np.square(feature).sum(1)[:, None]+np.square(feature[:700]).sum(1)
             - 2*feature@feature[:700].T)
        kernel = np.exp(-.5*np.maximum(d, 0))
        coefficients = np.linalg.solve(kernel[:700]+.2*np.eye(700), 2*TRUTH[y[:700], m]-1)
        score = kernel[700:] @ coefficients
        votes.append((score >= 0).astype(int) << m)
        margins.append(float(np.min(abs(score))))
    word = np.sum(votes, axis=0)
    panels = {}
    for name, rows in (("control", slice(0, 500)), ("holdout", slice(500, None))):
        count = np.bincount(y[700:][rows]*16+word[rows], minlength=160).reshape(10, 16)
        panels[name] = count
    return panels, dict(dataset_sha256=digest, smallest_absolute_vote=margins)


def channel(count, common_error=0.):
    kernel = np.where(BITS[:, None, :] == BITS[None, :, :], 1-ERROR, ERROR).prod(axis=-1)
    independent = count @ kernel/count.sum()
    return (1-common_error)*independent + common_error*independent[:, ::-1]


def collision():
    # Digit 0 or 8 has one uncertain bit, written last. A tells which of B,C is reliable.
    plans = Plans(costs=(1, 2, 2, 2), limit=3)
    law = np.zeros((10, 16))
    for digit in (0, 8):
        for a in (0, 1):
            for noise in (0, 1):
                b, c = (digit//8, noise) if not a else (noise, digit//8)
                law[digit, a+2*b+4*c] += .125
    fit = optimize(law, plans)
    # Even giving the most likely digit to the key does not distinguish these histories.
    allowed = plans.binned(law, include_label=True)
    i = int(fit["upper"].argmin())
    return dict(plans=len(plans.trees), unrestricted=plans.trees[i],
                full=float(fit["upper"][i]), restricted_lower=float(fit["lower"][allowed].min()),
                gap_lower=float(fit["lower"][allowed].min()-fit["upper"][i]))


def solve_panels(panels):
    plans = Plans()
    fitted = channel(panels["control"])
    fit = optimize(fitted, plans)
    binned = plans.binned(fitted)
    classes = {"history": np.ones(len(binned), dtype=bool), "confidence_read": binned, "fixed": plans.fixed}
    choices = {}
    info = {}
    for key, allowed in classes.items():
        i = int(np.argmin(np.where(allowed, fit["upper"], np.inf)))
        raw = fit["actions"][i]
        actions, package = deploy(plans, i, raw)
        choices[key] = (i, actions)
        info[key] = dict(plans=int(allowed.sum()), trained_id=i,
                         lower=float(fit["lower"][allowed].min()),
                         upper=float(fit["upper"][i]), deployed=assess(fitted, plans, i, actions),
                         payload=package)
    i, _ = choices["history"]
    choices["unrounded"] = (i, fit["actions"][i])
    means = fit["neutral"]
    pure = [assess(fitted, plans, j, v)["risk"] for j, v in enumerate(means)]
    best = int(np.argmin(pure))
    choices["untilted_means"] = (best, deploy(plans, best, means[best])[0])
    trials = {}
    for trial, common_error in enumerate((0., .15)):
        name = "usual" if not trial else "common_inversion"
        prob = channel(panels["holdout"], common_error)
        ref = optimize(prob, plans)
        defer = optimize(prob, plans, deferred=True)
        oracle = float(ref["upper"].min())
        lower = float(ref["lower"].min())
        arms = {}
        for key, (j, x) in choices.items():
            metrics = assess(prob, plans, j, x)
            measures = dict(gap_lower=metrics["risk"]-oracle, gap_upper=metrics["risk"]-lower)
            if measures["gap_lower"] < -1e-10:
                raise AssertionError("causal policy outperformed oracle")
            arms[key] = dict(**metrics, **measures)
        same_plan = float(ref["upper"][i])
        raw_risk = arms["unrounded"]["risk"]
        decomposition = dict(read_plan=same_plan-oracle, continuous_writes=raw_risk-same_plan,
                             rounding=arms["history"]["risk"]-raw_risk)
        n = 131072
        sample = np.random.default_rng(SEED+1+trial).multinomial(n, prob.ravel()).reshape(10, 16)/n
        bound = validation_bound(sample, plans, *choices["history"], n)
        trials[name] = dict(oracle_lower=lower, oracle_upper=oracle,
                            max_tree_gap=float(ref["gap"].max()),
                            deferred_lower=float(defer["lower"].min()),
                            deferred_upper=float(defer["upper"].min()),
                            fixed_oracle=float(ref["upper"][plans.fixed].min()),
                            deployed=arms, gap_decomposition=decomposition,
                            independent_sample_check=bound)
    return dict(training=info, populations=trials, collision=collision())


if __name__ == "__main__":
    counts, metadata = digit_panels()
    print(json.dumps(dict(**metadata, seed=SEED, costs=COST, limit=LIMIT, eta=ETA, fee=FEE,
                          counts={k:v.tolist() for k,v in counts.items()}, **solve_panels(counts)),
                     allow_nan=False, indent=2))
