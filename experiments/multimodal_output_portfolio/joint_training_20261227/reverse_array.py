"""NumPy reverse rules for the declared finite-law binary64 research model.

These rules differentiate real-array formulas evaluated in binary64. They do
not differentiate rounding, discrete sampler decisions, or the original F32 ABI.
"""

import numpy as np


def sum_to_shape(gradient, shape):
    gradient = np.asarray(gradient, np.float64)
    while gradient.ndim > len(shape):
        gradient = gradient.sum(axis=0)
    axes = tuple(i for i, size in enumerate(shape) if size == 1)
    if axes:
        gradient = gradient.sum(axis=axes, keepdims=True)
    return gradient.reshape(shape)


class Array:
    def __init__(self, value, requires_grad=False, parents=()):
        self.value = np.asarray(value, np.float64)
        self.parents = tuple((node, rule) for node, rule in parents if node.requires_grad)
        self.requires_grad = requires_grad or bool(self.parents)
        self.grad = None

    @staticmethod
    def coerce(value):
        return value if isinstance(value, Array) else Array(value)

    def __add__(self, other):
        other = self.coerce(other)
        return Array(self.value + other.value, parents=(
            (self, lambda g: sum_to_shape(g, self.value.shape)),
            (other, lambda g: sum_to_shape(g, other.value.shape))))

    __radd__ = __add__

    def __neg__(self):
        return self * -1.0

    def __sub__(self, other):
        return self + -self.coerce(other)

    def __rsub__(self, other):
        return self.coerce(other) + -self

    def __mul__(self, other):
        other = self.coerce(other)
        return Array(self.value * other.value, parents=(
            (self, lambda g: sum_to_shape(g * other.value, self.value.shape)),
            (other, lambda g: sum_to_shape(g * self.value, other.value.shape))))

    __rmul__ = __mul__

    def reshape(self, shape):
        return Array(self.value.reshape(shape), parents=((self, lambda g: g.reshape(self.value.shape)),))

    def broadcast(self, shape):
        return Array(np.broadcast_to(self.value, shape), parents=(
            (self, lambda g: sum_to_shape(g, self.value.shape)),))

    def sum(self, axis=None, keepdims=False):
        axes = tuple(range(self.value.ndim)) if axis is None else (
            (axis,) if isinstance(axis, int) else tuple(axis))
        axes = tuple(a % self.value.ndim for a in axes)

        def pullback(g):
            if not keepdims:
                for a in sorted(axes):
                    g = np.expand_dims(g, a)
            return np.broadcast_to(g, self.value.shape)

        return Array(self.value.sum(axis=axis, keepdims=keepdims), parents=((self, pullback),))

    def last(self, index):
        def pullback(g):
            result = np.zeros_like(self.value)
            result[..., index] = g
            return result

        return Array(self.value[..., index], parents=((self, pullback),))

    def tanh(self):
        value = np.tanh(self.value)
        return Array(value, parents=((self, lambda g: g * (1.0 - value * value)),))

    def sigmoid(self):
        exp = np.exp(-np.abs(self.value))
        value = np.where(self.value >= 0, 1.0 / (1.0 + exp), exp / (1.0 + exp))
        return Array(value, parents=((self, lambda g: g * value * (1.0 - value)),))

    def softmax(self):
        shifted = self.value - self.value.max(axis=-1, keepdims=True)
        value = np.exp(shifted)
        value /= value.sum(axis=-1, keepdims=True)
        return Array(value, parents=((self, lambda g: value * (
            g - (g * value).sum(axis=-1, keepdims=True))),))

    def exp(self):
        value = np.exp(self.value)
        return Array(value, parents=((self, lambda g: g * value),))

    def linear(self, weight, bias):
        weight, bias = self.coerce(weight), self.coerce(bias)
        if weight.value.ndim != 2 or self.value.shape[-1] != weight.value.shape[1]:
            raise ValueError("Linear input/weight shape mismatch")
        value = self.value @ weight.value.T + bias.value
        return Array(value, parents=(
            (self, lambda g: g @ weight.value),
            (weight, lambda g: g.reshape(-1, g.shape[-1]).T @ self.value.reshape(-1, self.value.shape[-1])),
            (bias, lambda g: sum_to_shape(g, bias.value.shape))))

    def banked(self, weight, bias):
        weight, bias = self.coerce(weight), self.coerce(bias)
        if (weight.value.ndim != 3 or self.value.shape[-2:] != weight.value.shape[:2]
                or bias.value.shape != (weight.value.shape[0], weight.value.shape[2])):
            raise ValueError("Banked linear input/weight/bias shape mismatch")
        tokens, width, outputs = weight.value.shape
        value = np.einsum("...td,tdk->...tk", self.value, weight.value) + bias.value
        return Array(value, parents=(
            (self, lambda g: np.einsum("...tk,tdk->...td", g, weight.value)),
            (weight, lambda g: np.einsum("btd,btk->tdk", self.value.reshape(-1, tokens, width),
                                        g.reshape(-1, tokens, outputs))),
            (bias, lambda g: sum_to_shape(g, bias.value.shape))))

    def detached(self):
        return Array(self.value)

    def backward(self):
        if self.value.shape != ():
            raise ValueError("Reverse pass requires one scalar objective")
        ordered, visited = [], set()

        def visit(node):
            if id(node) in visited:
                return
            visited.add(id(node))
            for parent, _ in node.parents:
                visit(parent)
            node.grad = None
            ordered.append(node)

        visit(self)
        self.grad = np.ones((), np.float64)
        for node in reversed(ordered):
            if node.grad is None:
                continue
            if not np.isfinite(node.grad).all():
                raise FloatingPointError("Nonfinite derivative")
            for parent, rule in node.parents:
                contribution = np.asarray(rule(node.grad), np.float64)
                if contribution.shape != parent.value.shape:
                    raise ValueError("Reverse rule returned a wrong derivative shape")
                parent.grad = contribution if parent.grad is None else parent.grad + contribution


def concatenate(nodes, axis=-1):
    nodes = tuple(Array.coerce(node) for node in nodes)
    axis %= nodes[0].value.ndim
    edges, offset = [], 0
    for node in nodes:
        start, end = offset, offset + node.value.shape[axis]

        def pullback(g, start=start, end=end):
            index = [slice(None)] * g.ndim
            index[axis] = slice(start, end)
            return g[tuple(index)]

        edges.append((node, pullback))
        offset = end
    return Array(np.concatenate([node.value for node in nodes], axis=axis), parents=edges)
