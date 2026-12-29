"""Separate complete external CE and the original implicit query NDU."""
from dataclasses import dataclass
import numpy as np
from hq_dependencies import ETA, Ledger, PRICE, ScoreSupport, digest, driver, frozen, pooled, terminal
from hq_physics import check_generation


@dataclass(frozen=True, eq=False)
class Evaluation:
    generation: object
    support: ScoreSupport
    leaves: tuple
    steps: tuple
    ndu_rows: np.ndarray
    external_rows: np.ndarray
    ndu_value: float
    external_value: float
    ndu_weights: np.ndarray
    external_weights: np.ndarray
    event_weights: np.ndarray
    seal: str = ""


def fingerprint(value):
    entries = [(k, getattr(value, k)) for k in ("ndu_rows", "external_rows", "ndu_weights",
                                               "external_weights", "event_weights")]
    for event, leaf in enumerate(value.leaves):
        entries += [(str(event) + k, getattr(leaf, k)) for k in ("outputs", "image", "probabilities",
            "prior", "difference", "conditional", "component", "log_moment", "posterior", "value")]
    entries.append(("score_support", value.support.missing_images))
    return digest(value.generation.seal + value.support.identity
                  + repr((value.ndu_value, value.external_value, value.steps)), entries)


def check(value):
    if type(value) is not Evaluation:
        raise ValueError("The exact scored generation is required")
    check_generation(value.generation)
    if fingerprint(value) != value.seal:
        raise ValueError("A saved objective or complete terminal law changed")
    for event, leaf in enumerate(value.leaves):
        if (leaf.support is not value.support
                or not np.array_equal(leaf.outputs, value.generation.outputs[event])
                or not np.array_equal(leaf.prior, value.generation.cache.beliefs[event])):
            raise ValueError("The terminal belongs to a different output, target law or owner")


def evaluate(generation, support, ledger):
    check_generation(generation)
    if type(support) is not ScoreSupport or type(ledger) is not Ledger:
        raise ValueError("The support is restricted to the offline scorer")
    cache = generation.cache
    n = len(cache.parent.observed)
    leaves = tuple(ledger.call("terminal", str(event), lambda event=event: terminal.terminal(
        generation.outputs[event], cache.parent.observed, cache.beliefs[event], support))
        for event in range(len(generation.outputs)))
    if cache.mode == "static":
        ndu_rows = external_rows = leaves[0].value - 19 * PRICE
        steps = ()
        event_weights = np.ones((n, 1))
    else:
        children = np.stack([leaf.value - 18 * PRICE for leaf in leaves], axis=1)
        steps = tuple(ledger.call("implicit", str(row), lambda row=row: driver.implicit_bernoulli(
            tuple(float(x) for x in children[row]), cache.observation.laws[row].marginal(1),
            driver.coefficients_from_features(tuple(float(x) for x in cache.parent.features[row])),
            driver.ContinuationBox(-.35, 1.))) for row in range(n))
        ndu_rows = np.array([driver.subtract_current_fee(step, 19 * PRICE) for step in steps])
        score = np.log(cache.observation.probabilities) + np.stack(
            [leaf.log_moment for leaf in leaves], axis=1)
        peak = score.max(axis=1)
        weights = np.exp(score - peak[:, None])
        totals = weights.sum(axis=1)
        event_weights = weights / totals[:, None]
        external_rows = -(peak + np.log(totals)) / ETA - 37 * PRICE
    ndu, nw = pooled(ndu_rows)
    external, ew = pooled(external_rows)
    result = Evaluation(generation, support, leaves, steps,
        frozen(ndu_rows, (n,), "NDU rows", 4.), frozen(external_rows, (n,), "external CE rows", 4.),
        float(ndu), float(external), frozen(nw, (n,), "NDU context credit", 1.),
        frozen(ew, (n,), "external context credit", 1.),
        frozen(event_weights, event_weights.shape, "external event credit", 1.))
    object.__setattr__(result, "seal", fingerprint(result))
    check(result)
    ledger.sink.arrays("evaluated_values", {"values": np.array([ndu, external]),
        "ndu_rows": ndu_rows, "external_rows": external_rows, "ndu_weights": nw,
        "external_weights": ew, "event_weights": event_weights})
    return result


def atoms(value):
    check(value)
    cache, rows = value.generation.cache, []
    work = 19 if cache.mode == "static" else 37
    for row in range(len(cache.parent.observed)):
        for event, leaf in enumerate(value.leaves):
            event_mass = 1. if cache.mode == "static" else cache.observation.probabilities[row, event]
            for target in range(3):
                quality = 1 - np.mean(leaf.difference[row, target] ** 2)
                for token in range(10):
                    mass = event_mass * leaf.prior[row, target] * leaf.probabilities[row, token]
                    reward = .5 * (token == leaf.labels[target]) + .5 * quality - work * PRICE
                    rows.append((row, event, target, token, mass, work, reward))
    return np.asarray(rows, dtype=np.float64)
