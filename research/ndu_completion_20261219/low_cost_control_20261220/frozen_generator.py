"""Float64 execution of the retained frozen joint-digits generator.

Checkpoint float32 values are promoted without changing their values.
Inputs contain observed pixels and visibility only. Targets are accepted
only by terminal_rewards, a separate training/scoring operation.
"""

import numpy as np

BASE_MACS = 5792
TEXT_MACS = 3200
IMAGE_MACS = 4928
BUDGET = 18000
ACTOR_MACS = 288
FEE = 0.05 / 10000.0
ROUTES = ("", "T", "TI", "I", "IT")
SLICES = (slice(0, 10), slice(10, 110), slice(110, 210),
          slice(210, 220), slice(220, 320))


def softmax(values):
    exp = np.exp(values - np.max(values, axis=-1, keepdims=True))
    return exp / exp.sum(axis=-1, keepdims=True)


def sigmoid(values):
    return 1.0 / (1.0 + np.exp(-values))


class FrozenGenerator:
    def __init__(self, path):
        with np.load(path, allow_pickle=False) as data:
            self.weights = {name: data[name].astype(np.float64) for name in data.files}
        if any(not np.isfinite(x).all() for x in self.weights.values()):
            raise ValueError("Nonfinite checkpoint")

    def linear(self, name, x):
        return x @ self.weights[name + ".weight"].T + self.weights[name + ".bias"]

    def mlp(self, name, x):
        return self.linear(name + ".2", np.tanh(self.linear(name + ".0", x)))

    @staticmethod
    def context(h, token, image):
        shape = token.shape
        return np.concatenate((np.broadcast_to(h[:, None, :], (*shape, 16)),
                               np.eye(10)[token], image), axis=-1)

    @staticmethod
    def features(context, probabilities, token, used, spent, actor_macs):
        shape = token.shape
        flags = np.broadcast_to([*used, (BUDGET - spent) / BUDGET], (*shape, 3))
        confidence = np.take_along_axis(probabilities, token[..., None], -1)
        ordered = np.sort(probabilities, axis=-1)
        diagnostics = np.stack((ordered[..., -1],
                                ordered[..., -1] - ordered[..., -2]), -1)
        if spent + actor_macs > BUDGET:
            raise ValueError("Decision cannot fit in budget")
        return np.concatenate((context, flags, confidence, diagnostics), axis=-1)

    def tree(self, inputs, actor_macs=ACTOR_MACS):
        inputs = np.asarray(inputs, dtype=np.float64)
        if inputs.ndim != 2 or inputs.shape[1] != 128 or not np.isfinite(inputs).all():
            raise ValueError("Expected finite observed features [N,128]")
        if np.any((inputs < 0) | (inputs > 1)):
            raise ValueError("Input range")
        if BASE_MACS + TEXT_MACS + IMAGE_MACS + 2 * actor_macs > BUDGET:
            raise ValueError("Five-route menu does not fit the declared budget")
        h = np.tanh(self.mlp("encoder", inputs))
        tl = self.linear("text_head", h)
        il = self.linear("image_head", h)
        n = len(inputs)
        token0 = np.broadcast_to(np.arange(10), (n, 10))
        p0 = softmax(tl)
        image0 = np.broadcast_to(sigmoid(il)[:, None, :], (n, 10, 64))
        ctx0 = self.context(h, token0, image0)
        tl_t = tl[:, None, :] + self.mlp("text_refiner", ctx0)
        pt = softmax(tl_t)
        il_i = il[:, None, :] + self.mlp("image_refiner", ctx0)
        image_i = sigmoid(il_i)
        ctx_i = self.context(h, token0, image_i)
        pit = softmax(tl[:, None, :] + self.mlp("text_refiner", ctx_i))
        token1 = np.broadcast_to(np.arange(10), (n, 10, 10))
        h_t = np.broadcast_to(h[:, None, :], (n, 100, 16))
        image_t = np.broadcast_to(image0[:, :, None, :], (n, 10, 10, 64))
        ctx_t = np.concatenate((h_t.reshape(n, 10, 10, 16),
                                np.eye(10)[token1], image_t), -1)
        image_ti = sigmoid(il[:, None, None, :] + self.mlp("image_refiner", ctx_t))
        x0 = self.features(ctx0, np.broadcast_to(p0[:, None, :], (n, 10, 10)),
                           token0, (0, 0), BASE_MACS, actor_macs)
        xt = self.features(ctx_t, np.broadcast_to(pt[:, :, None, :], (n, 10, 10, 10)),
                           token1, (1, 0), BASE_MACS + actor_macs + TEXT_MACS, actor_macs)
        xi = self.features(ctx_i, np.broadcast_to(p0[:, None, :], (n, 10, 10)),
                           token0, (0, 1), BASE_MACS + actor_macs + IMAGE_MACS, actor_macs)
        return dict(p0=p0, pt=pt, pit=pit, x0=x0, xt=xt, xi=xi,
                    image0=image0, image_i=image_i, image_ti=image_ti,
                    token0=token0, token1=token1)

    def original_probabilities(self, tree, greedy=False):
        outputs = []
        for name, legal in (("x0", [1, 1, 1]), ("xt", [1, 0, 1]), ("xi", [1, 1, 0])):
            scores = self.mlp("actor", tree[name][..., :93])
            scores[..., np.logical_not(legal)] = -np.inf
            p = softmax(scores)
            outputs.append(np.eye(3)[np.argmax(p, -1)] if greedy else p)
        return outputs


def terminal_rewards(tree, target, label):
    target = np.asarray(target, dtype=np.float64)
    label = np.asarray(label)
    if target.shape != (len(tree["p0"]), 64) or label.shape != (len(target),):
        raise ValueError("Target shape mismatch")
    if not np.isfinite(target).all() or np.any((target < 0) | (target > 1)):
        raise ValueError("Target range")
    if not np.isin(label, np.arange(10)).all():
        raise ValueError("Invalid label")
    def reward(image, token):
        expansion = (len(target),) + (1,) * (image.ndim - 2) + (64,)
        clean = target.reshape(expansion)
        weight = 1.0 + 3.0 * clean
        error = (((image - clean) ** 2) * weight).sum(-1) / weight.sum(-1)
        correct = token == label.reshape((len(target),) + (1,) * (token.ndim - 1))
        return correct * (1.0 - error)
    return dict(g0=reward(tree["image0"], tree["token0"]),
                gt=reward(tree["image0"][:, :, None, :], tree["token1"]),
                gi=reward(tree["image_i"], tree["token0"]),
                gti=reward(tree["image_ti"], tree["token1"]),
                git=reward(tree["image_i"][:, :, None, :], tree["token1"]))


def terminal_layout(tree):
    n = len(tree["p0"])
    base = (tree["p0"], (tree["p0"][..., None] * tree["pt"]).reshape(n, 100),
            (tree["p0"][..., None] * tree["pt"]).reshape(n, 100), tree["p0"],
            (tree["p0"][..., None] * tree["pit"]).reshape(n, 100))
    images = (tree["image0"], np.repeat(tree["image0"], 10, axis=1),
              tree["image_ti"].reshape(n, 100, 64), tree["image_i"],
              np.repeat(tree["image_i"], 10, axis=1))
    tokens = (tree["token0"], tree["token1"].reshape(n, 100),
              tree["token1"].reshape(n, 100), tree["token0"],
              tree["token1"].reshape(n, 100))
    return dict(base_mass=np.concatenate(base, 1), image=np.concatenate(images, 1),
                token=np.concatenate(tokens, 1))
