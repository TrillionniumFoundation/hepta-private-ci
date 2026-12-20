"""Exact conditional generation and NDU gradients for an order-two process."""
from dataclasses import dataclass
import math
import numpy as np

ASCII = ''.join(chr(i) for i in range(32, 127) if i != 95)


@dataclass
class Layer:
    source: np.ndarray
    destination: np.ndarray
    transition: np.ndarray
    token: np.ndarray
    source_count: int
    destination_count: int


class Topology:
    """Public mask only; no reference labels are accepted by this constructor."""
    def __init__(self, mask, alphabet=ASCII):
        if not alphabet or len(set(alphabet)) != len(alphabet) or '_' in alphabet:
            raise ValueError('unique non-hole alphabet required')
        if not isinstance(mask, str) or len(mask) > 63:
            raise ValueError('mask must have at most 63 characters')
        if any(c != '_' and c not in alphabet for c in mask):
            raise ValueError('known symbol outside alphabet')
        self.mask, self.alphabet = mask, alphabet
        self.k, self.s, self.holes = len(alphabet), len(alphabet) + 1, mask.count('_')
        contexts = np.array([self.k * self.s + self.k], dtype=np.int64)
        self.layers = []
        for char in mask:
            allowed = np.array([i for i, c in enumerate(alphabet) if c != ' ']
                               if char == '_' else [alphabet.index(char)])
            if not allowed.size:
                raise ValueError('empty legal alphabet')
            source = np.repeat(np.arange(contexts.size), allowed.size)
            token = np.tile(allowed, contexts.size)
            next_ids = (contexts[source] % self.s) * self.s + token
            next_contexts, destination = np.unique(next_ids, return_inverse=True)
            self.layers.append(Layer(source, destination, contexts[source] * self.k + token,
                                     token, contexts.size, next_contexts.size))
            contexts = next_contexts

    def target_tokens(self, target):
        if len(target) != len(self.mask) or any(c not in self.alphabet for c in target):
            raise ValueError('reference has wrong length or alphabet')
        for known, actual in zip(self.mask, target):
            if (known != '_' and known != actual) or (known == '_' and actual == ' '):
                raise ValueError('reference violates public mask')
        return np.array([self.alphabet.index(c) for c in target])


def probabilities(logits):
    if logits.ndim != 2 or not np.isfinite(logits).all():
        raise ValueError('finite matrix logits required')
    weight = np.exp(logits - logits.max(axis=1, keepdims=True))
    result = weight / weight.sum(axis=1, keepdims=True)
    if not (result > 0).all():
        raise ArithmeticError('numerical support loss')
    return result


def initial_logits(texts, alphabet=ASCII, concentration=1.0):
    """Hierarchical, positive count initialization from training text only."""
    k, s = len(alphabet), len(alphabet) + 1
    counts, bigram, unigram = np.zeros((s, s, k)), np.zeros((s, k)), np.zeros(k)
    for text in texts:
        a = b = k
        for char in text:
            c = alphabet.index(char)
            counts[a, b, c] += 1
            bigram[b, c] += 1
            unigram[c] += 1
            a, b = b, c
    unigram = (unigram + concentration / k) / (unigram.sum() + concentration)
    bigram = (bigram + concentration * unigram) / (bigram.sum(1, keepdims=True) + concentration)
    transition = (counts + concentration * bigram[None, :, :]) / (
        counts.sum(2, keepdims=True) + concentration)
    return np.log(transition.reshape(s * s, k))


def partition(prob, topology, target=None, rho=0.0, counts=True):
    """Scaled forward/backward partition and expected transition counts.

    Reward tilt uses reference missing-character accuracy only in training or
    isolated scoring. Generation calls this without reference data.
    """
    if prob.shape != (topology.s ** 2, topology.k):
        raise ValueError('model and topology differ')
    if rho < 0 or not math.isfinite(rho):
        raise ValueError('finite nonnegative risk required')
    gold = topology.target_tokens(target) if target is not None else None
    if rho and gold is None:
        raise ValueError('reward tilt requires a reference')
    alpha, scales, weights, flat, log_z = [np.ones(1)], [], [], prob.ravel(), 0.0
    for position, layer in enumerate(topology.layers):
        edge = flat[layer.transition].copy()
        if gold is not None and topology.mask[position] == '_':
            edge *= np.exp(-rho * (layer.token == gold[position]) / topology.holes)
        raw = np.bincount(layer.destination, alpha[-1][layer.source] * edge,
                          minlength=layer.destination_count)
        scale = float(raw.sum())
        if not math.isfinite(scale) or scale <= 0:
            raise ArithmeticError('partition lost positive finite mass')
        alpha.append(raw / scale)
        scales.append(scale)
        weights.append(edge)
        log_z += math.log(scale)
    expected = np.zeros(prob.size) if counts else None
    beta = [None] * (len(topology.layers) + 1)
    beta[-1] = np.ones(alpha[-1].size)
    for position in range(len(topology.layers) - 1, -1, -1):
        layer = topology.layers[position]
        continuation = weights[position] * beta[position + 1][layer.destination] / scales[position]
        if counts:
            occupation = alpha[position][layer.source] * continuation
            if abs(float(occupation.sum()) - 1) > 2e-9:
                raise ArithmeticError('backward occupation drift')
            np.add.at(expected, layer.transition, occupation)
        beta[position] = np.bincount(layer.source, continuation, minlength=layer.source_count)
    return log_z, (expected.reshape(prob.shape) if counts else None), beta


def score_gradient(prob, expected_counts):
    """Include each softmax row normalizer, including nonlegal outgoing tokens."""
    return expected_counts - prob * expected_counts.sum(axis=1, keepdims=True)


def path_statistics(prob, topology, target):
    tokens = topology.target_tokens(target)
    a = b = topology.k
    log_p, counts = 0.0, np.zeros_like(prob)
    for token in tokens:
        context = a * topology.s + b
        log_p += math.log(float(prob[context, token]))
        counts[context, token] += 1
        a, b = b, token
    return log_p, counts


def objective(logits, topologies, targets, kind, rho=2.0):
    """Normalized conditional NLL, or global finite-cohort entropic accuracy."""
    if not targets or len(topologies) != len(targets):
        raise ValueError('nonempty paired rows required')
    if kind not in ('conditional_nll', 'ndu') or rho <= 0:
        raise ValueError('unknown loss or nonpositive risk')
    prob, accumulated = probabilities(logits), np.zeros_like(logits)
    total, maximum, scalar = 0.0, -math.inf, 0.0
    for topology, target in zip(topologies, targets):
        base_z, base_counts, _ = partition(prob, topology)
        if kind == 'conditional_nll':
            path_z, path_counts = path_statistics(prob, topology, target)
            denominator = max(topology.holes, 1)
            scalar += (base_z - path_z) / denominator
            accumulated += (base_counts - path_counts) / denominator
        else:
            risk_z, risk_counts, _ = partition(prob, topology, target, rho)
            log_ratio = risk_z - base_z
            if log_ratio > maximum:
                factor = math.exp(maximum - log_ratio)
                accumulated *= factor
                total *= factor
                maximum = log_ratio
            weight = math.exp(log_ratio - maximum)
            accumulated += weight * (risk_counts - base_counts)
            total += weight
    if kind == 'conditional_nll':
        return scalar / len(targets), score_gradient(prob, accumulated) / len(targets)
    return ((maximum + math.log(total / len(targets))) / rho,
            score_gradient(prob, accumulated) / (rho * total))


def generate(prob, topology, mode, seed):
    """Public-input-only local sampling, exact bridge sampling, or bridge MAP."""
    if mode not in ('local', 'bridge', 'map'):
        raise ValueError('unknown generation mode')
    flat = prob.ravel()
    if mode == 'map':
        values, back = np.zeros(1), []
        for layer in topology.layers:
            edge_values = values[layer.source] + np.log(flat[layer.transition])
            best = np.full(layer.destination_count, -math.inf)
            np.maximum.at(best, layer.destination, edge_values)
            chosen = np.full(layer.destination_count, edge_values.size, dtype=np.int64)
            matches = np.flatnonzero(edge_values == best[layer.destination])
            np.minimum.at(chosen, layer.destination[matches], matches)
            back.append(chosen)
            values = best
        state, output = int(np.argmax(values)), []
        for layer, choices in zip(reversed(topology.layers), reversed(back)):
            edge = int(choices[state])
            output.append(topology.alphabet[int(layer.token[edge])])
            state = int(layer.source[edge])
        return ''.join(reversed(output))
    beta = partition(prob, topology, counts=False)[2] if mode == 'bridge' else None
    generator = np.random.default_rng(seed)
    state, output = 0, []
    for position, layer in enumerate(topology.layers):
        edges = np.flatnonzero(layer.source == state)
        weight = flat[layer.transition[edges]].copy()
        if beta is not None:
            weight *= beta[position + 1][layer.destination[edges]]
        weight /= weight.sum()
        edge = int(generator.choice(edges, p=weight))
        output.append(topology.alphabet[int(layer.token[edge])])
        state = int(layer.destination[edge])
    return ''.join(output)


def fit(logits, topologies, targets, kind, steps=100, learning_rate=0.03, rho=2.0):
    theta, first, second = logits.copy(), np.zeros_like(logits), np.zeros_like(logits)
    trace = []
    for step in range(1, steps + 1):
        value, gradient = objective(theta, topologies, targets, kind, rho)
        norm = float(np.linalg.norm(gradient))
        if not math.isfinite(value) or not np.isfinite(gradient).all():
            raise ArithmeticError('nonfinite training step')
        first = .9 * first + .1 * gradient
        second = .999 * second + .001 * gradient * gradient
        theta -= learning_rate * (first / (1 - .9 ** step)) / (
            np.sqrt(second / (1 - .999 ** step)) + 1e-8)
        trace.append({'step': step, 'pre_update_loss': value, 'gradient_norm': norm})
    value, _ = objective(theta, topologies, targets, kind, rho)
    return theta, trace, value
