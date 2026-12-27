"""Independent scalar reference extracted from the joint qualification source."""

import math

import numpy as np


def scalar_tree(parameters, x, target, label, margin, model):
    """Independent one-state operations; never call the differentiated graph."""
    weights = {key[2:]: value for key, value in parameters.items() if key.startswith("g/")}
    h, tl, il = (value[0] for value in model._draft(weights, x[None, :]))
    p0, image0 = model._softmax(tl), model._sigmoid(il)
    pixel_weight = 1 + 3 * target.astype(np.float64)

    def quality(image, token):
        error = math.fsum(float(w) * float(a - b) ** 2 for w, a, b in zip(pixel_weight, image, target))
        return float(token == label) * (1 - error / math.fsum(pixel_weight))

    def scores(name, context, probabilities, token):
        f = np.concatenate((context, probabilities))
        w, b = parameters["p/" + name + ".weight"][token], parameters["p/" + name + ".bias"][token]
        return np.array([math.fsum(float(a) * float(c) for a, c in zip(f, w[:, k])) + float(b[k])
                         for k in range(w.shape[1])])

    costs = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
    result = {route: [] for route in costs}
    for i in range(10):
        ctx = model._context(h, i, image0)
        root = model._softmax(np.r_[0.0, (scores("root", ctx, p0, i) - margin) / 0.05])
        result["STOP"].append((p0[i] * root[0], quality(image0, i), image0, i, i))
        pt = model._softmax(tl + model._refine(weights, "text_refiner", ctx))
        for j in range(10):
            ctx_t = model._context(h, j, image0)
            gate_t = float(model._sigmoid((scores("after_t", ctx_t, pt, j)[0] - margin) / 0.05))
            image_ti = model._sigmoid(il + model._refine(weights, "image_refiner", ctx_t))
            prefix = p0[i] * root[1] * pt[j]
            result["T"].append((prefix * (1 - gate_t), quality(image0, j), image0, i, j))
            result["TI"].append((prefix * gate_t, quality(image_ti, j), image_ti, i, j))
        image_i = model._sigmoid(il + model._refine(weights, "image_refiner", ctx))
        ctx_i = model._context(h, i, image_i)
        gate_i = float(model._sigmoid((scores("after_i", ctx_i, p0, i)[0] - margin) / 0.05))
        result["I"].append((p0[i] * root[2] * (1 - gate_i), quality(image_i, i), image_i, i, i))
        pit = model._softmax(tl + model._refine(weights, "text_refiner", ctx_i))
        for j in range(10):
            result["IT"].append((p0[i] * root[2] * gate_i * pit[j], quality(image_i, j), image_i, i, j))
    totals = {"mass": [], "moment": [], "net": []}
    for route, leaves in result.items():
        for probability, q, _, _, _ in leaves:
            net = q - 5e-6 * costs[route]
            totals["mass"].append(float(probability))
            totals["moment"].append(float(probability) * math.exp(-2 * net))
            totals["net"].append(float(probability) * net)
    return result, {key: math.fsum(values) for key, values in totals.items()}


class ForcedChoices:
    def __init__(self, sequence):
        self.sequence = list(sequence)

    def choice(self, count, p):
        if not self.sequence:
            raise AssertionError("Unexpected extra sampling step")
        value = self.sequence.pop(0)
        assert 0 <= value < count and np.asarray(p).shape == (count,)
        assert np.isfinite(p).all() and (np.asarray(p) >= 0).all() and abs(sum(p) - 1) < 2e-12
        return value


