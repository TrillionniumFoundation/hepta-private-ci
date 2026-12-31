"""Compile explicit probability rules into F32 tensors without data fitting."""
import numpy as np

from .model import ARRAYS, Belief

DENOMINATOR = 65536
DEFAULT_P = (.6, .75, .9)
DEFAULT_H = (0., .02, .1, .3)


def compile_bank(probabilities=DEFAULT_P, hazards=DEFAULT_H):
    pairs = [(p, h) for p in probabilities for h in hazards]
    if not 1 <= len(pairs) <= 64:
        raise ValueError("one to 64 hypotheses required")
    transition, emission, records = [], [], []
    for p, h in pairs:
        if not np.isfinite(p) or not .5 < p < 1 or not np.isfinite(h) or not 0 <= h <= .5:
            raise ValueError("interior informative reliability and valid hazard required")
        pq, hq = round(p*DENOMINATOR), round(h*DENOMINATOR)
        if not DENOMINATOR//2 < pq < DENOMINATOR:
            raise ValueError("reliability lost on Q16 grid")
        p, h = pq/DENOMINATOR, hq/DENOMINATOR
        transition.append([[1-h, h], [h, 1-h]])
        emission.append([[1-p, p], [p, 1-p]])
        records.append(dict(p_q16=pq, h_q16=hq))
    k = len(pairs)
    readout = np.zeros((2, 2*k), dtype=np.float32)
    readout[0, ::2], readout[1, 1::2] = 1, 1
    model = Belief(np.ones((k, 2)), transition, emission, readout)
    return model, dict(origin="authored probability rules", data_examples=0,
        gradient_steps=0, optimizer_steps=0, hypotheses=records,
        f32_parameter_count=sum(getattr(model, n).size for n in ARRAYS),
        observation_clock="one supplied observation step; not physical seconds")


def replace_component(model, index, *, reliability=None, hazard=None):
    if type(index) is not int or not 0 <= index < len(model.prior):
        raise ValueError("component index outside model")
    p = .75 if reliability is None else reliability
    h = 0. if hazard is None else hazard
    one, _ = compile_bank((p,), (h,))
    arrays = {n: getattr(model, n).copy() for n in ARRAYS}
    for name, requested in (("transition", hazard), ("emission", reliability)):
        if requested is not None:
            block = arrays[name][index]
            if not np.array_equal(block, block[::-1, ::-1]):
                raise ValueError("named probability edit requires a symmetric block")
            arrays[name][index] = getattr(one, name)[0]
    changed = Belief(*(arrays[n] for n in ARRAYS), parent=model.identity)
    diffs = {n: np.argwhere(getattr(model, n) != getattr(changed, n)).tolist() for n in ARRAYS}
    return changed, dict(parent=model.identity, candidate=changed.identity,
        changed_indices=diffs, state_migration="genesis or complete observation replay")


def flat_weights(model):
    return np.concatenate([getattr(model, n).ravel() for n in ARRAYS]).astype("<f4")


def from_flat(model, words):
    words = np.asarray(words)
    if words.dtype != np.dtype("<f4") or words.ndim != 1 or words.size != flat_weights(model).size:
        raise ValueError("exact F32 flat payload required")
    arrays, offset = [], 0
    for name in ARRAYS:
        shape = getattr(model, name).shape
        size = getattr(model, name).size
        arrays.append(words[offset:offset+size].reshape(shape))
        offset += size
    return Belief(*arrays, parent=model.identity)
