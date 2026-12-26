"""Prospectively fixed finite laws; none is fitted to a realized target."""
import numpy as np
import conditional_core as core
from conditional_dependencies import fixture
from conditional_objective import evaluate
from target_law import JointTargetLaw, FrozenAffineLawMap, digest_arrays

STEPS, TOLERANCE = (2e-5, 1e-5), 3e-7


def generic_law(observed):
    n, k = len(observed), 3
    if n != 3:
        raise ValueError("the frozen qualification uses exactly three contexts")
    probabilities = np.array([[.2, .5, .3], [.4, .15, .45], [.25, .35, .4]])
    labels = np.array([[0, 4, 9], [2, 2, 8], [7, 3, 8]], dtype=np.int64)
    grid = np.arange(64)
    images = np.stack([np.stack([.15+.7*((13*grid+17*r+11*i) % 97)/96
                                 for r in range(k)]) for i in range(n)])
    source = digest_arrays("declared.generic-score-law.v1", (probabilities, labels, images))
    return JointTargetLaw.bind(observed, probabilities, labels, images, source_id=source)


def fixed_map():
    weight = np.zeros((64, 3))
    indices = np.flatnonzero(core.VISIBLE)[[0, 3, 9, 17]]
    weight[indices] = [[.7, -.4, .2], [-.3, .6, -.5], [.5, .1, -.6], [-.2, .4, .3]]
    bias = np.array([-.4, .2, .7])
    grid = np.arange(32)
    templates = np.stack([.18+.03*np.sin(grid), .46+.03*np.cos(grid), .80+.02*np.sin(.7*grid)])
    return FrozenAffineLawMap(weight, bias, np.array([0, 4, 9]), templates)


def rebind(law, observed, *, probability=None, images=None):
    return JointTargetLaw.bind(observed, law.probabilities if probability is None else probability,
        law.labels, law.images if images is None else images, source_id=law.law_source_id,
        contract=law.contract)


def loss(parameters, observed, mean, law):
    return evaluate(core.forward(parameters, observed, mean, law)).loss


def check(analytic, central, name, h, tolerance=TOLERANCE):
    scaled = abs(analytic-central)/(1+abs(analytic)+abs(central))
    if not np.isfinite(scaled) or scaled > tolerance:
        raise AssertionError("declared finite-law directional check failed: "+name)
    return {"name": name, "h": h, "analytic": float(analytic),
            "central": float(central), "scaled_error": float(scaled)}


def parameter_direction(parameters, observed, mean, law, direction, gradient, name):
    analytic = fixture.contraction(gradient, direction)
    return [check(analytic,
        (loss(fixture.perturb(parameters, direction, h), observed, mean, law)
         -loss(fixture.perturb(parameters, direction, -h), observed, mean, law))/(2*h), name, h)
        for h in STEPS]
