#!/usr/bin/env python3
"""Finite Fraction controls, not a native learner or admission implementation."""

import argparse
import hashlib
import itertools
import json
import math
import platform
import sys
import time
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path


def squared_distance(left, right):
    assert len(left) == len(right)
    return sum((a - b) ** 2 for a, b in zip(left, right))


def binomial(n, successes, probability):
    return F(math.comb(n, successes)) * probability**successes * (1 - probability) ** (n - successes)


def onehot_risk(r, probability):
    mean = (probability, 1 - probability)
    return sum(
        binomial(r, successes, probability)
        * squared_distance((F(successes, r + 1), F(r - successes, r + 1)), mean)
        for successes in range(r + 1)
    )


def classify(scores):
    return max(range(len(scores)), key=scores.__getitem__)


def nearest_grid(value, scale):
    assert 0 <= value <= 1 and scale > 0
    rounded = (value * scale + F(1, 2)).__floor__()
    return F(rounded, scale)


def bin_index(point, dimension, level):
    assert len(point) == dimension and all(0 <= value <= 1 for value in point)
    side = 2**level
    index = 0
    for value in point:
        index = index * side + min((value * side).__floor__(), side - 1)
    return index


@dataclass(frozen=True)
class SyntheticStats:
    # These fixture labels/IDs are ordinary data, never production capabilities.
    context: tuple
    event_ids: frozenset
    bins: tuple

    def fit(self):
        return tuple(tuple(F(count, total + 1) for count in sums) for total, sums in self.bins)


def summarize(events, dimension=1, level=0, labels=("a0", "a1")):
    bins = [[0, [0] * len(labels)] for _ in range(2 ** (dimension * level))]
    ids = set()
    for event_id, point, label in events:
        if event_id in ids:
            raise ValueError("duplicate synthetic event")
        ids.add(event_id)
        assert 0 <= label < len(labels)
        cell = bins[bin_index(point, dimension, level)]
        cell[0] += 1
        cell[1][label] += 1
    return SyntheticStats((dimension, level, labels), frozenset(ids), tuple((n, tuple(s)) for n, s in bins))


def merge(left, right):
    if left.context != right.context or left.event_ids & right.event_ids:
        raise ValueError("incompatible context or overlapping synthetic event")
    bins = tuple((ln + rn, tuple(a + b for a, b in zip(ls, rs))) for (ln, ls), (rn, rs) in zip(left.bins, right.bins))
    return SyntheticStats(left.context, left.event_ids | right.event_ids, bins)


def probability_controls():
    binomial_cases = conditional_cases = weighted_cases = classifier_cases = objective_cases = 0
    probabilities = (F(0), F(1, 7), F(1, 2), F(1))
    class_probabilities = (F(0), F(1, 3), F(1, 2), F(1))
    for n, p in itertools.product(range(17), probabilities):
        expectation = sum(binomial(n, r, p) / (r + 1) for r in range(n + 1))
        identity = (1 - (1 - p) ** (n + 1)) / (n + 1)
        assert p * expectation == identity <= F(1, n + 1)
        assert sum(binomial(n, r, p) for r in range(n + 1)) == 1
        if p == 0:
            assert expectation == 1
        binomial_cases += 1
        for q in class_probabilities:
            weighted_risk = p * sum(binomial(n, r, p) * onehot_risk(r, q) for r in range(n + 1))
            assert weighted_risk <= identity
            weighted_cases += 1
    for r, q in itertools.product(range(17), class_probabilities):
        mu = (q, 1 - q)
        norm = sum(v * v for v in mu)
        exact = (r * (1 - norm) + norm) / (r + 1) ** 2
        assert onehot_risk(r, q) == exact <= F(1, r + 1)
        conditional_cases += 1
        for successes in range(r + 1):
            fit = (F(successes, r + 1), F(r - successes, r + 1))
            for score in (fit, tuple(nearest_grid(v, 2**24) for v in fit)):
                excess = max(mu) - mu[classify(score)]
                assert excess**2 <= 2 * squared_distance(score, mu)
                classifier_cases += 1
    for r in range(17):
        for successes in range(r + 1):
            optimum = (F(successes, r + 1), F(r - successes, r + 1))

            def objective(w):
                return successes * squared_distance(w, (1, 0)) + (r - successes) * squared_distance(w, (0, 1)) + sum(v * v for v in w)

            for probe in ((F(0), F(0)), (F(1, 3), F(2, 3)), (F(1), F(1)), (F(-1, 2), F(4, 3))):
                assert objective(probe) - objective(optimum) == (r + 1) * squared_distance(probe, optimum)
                objective_cases += 1
    return {"binomial_cases": binomial_cases, "conditional_onehot_cases": conditional_cases,
            "weighted_bin_cases": weighted_cases, "pointwise_classifier_cases": classifier_cases,
            "completed_square_cases": objective_cases}


def population_controls():
    # Independent enumeration of every dataset, rather than reuse of the risk formula.
    atoms = tuple((F(2 * i + 1, 8), i % 2) for i in range(4))
    dataset_cases = distribution_cases = 0
    for n, level in itertools.product(range(5), range(3)):
        population = summarize(tuple((i, (x,), label) for i, (x, label) in enumerate(atoms)), level=level)
        means = tuple(tuple(F(v, total) for v in sums) for total, sums in population.bins)
        approximation = sum(squared_distance(means[bin_index((x,), 1, level)], (1 - label, label)) for x, label in atoms) / 4
        expected = F(0)
        for sample in itertools.product(atoms, repeat=n):
            fit = summarize(tuple((i, (x,), label) for i, (x, label) in enumerate(sample)), level=level).fit()
            error = sum(squared_distance(fit[bin_index((x,), 1, level)], (1 - label, label)) for x, label in atoms) / 4
            estimation = sum(F(total, 4) * squared_distance(w, mean) for (total, _), w, mean in zip(population.bins, fit, means))
            assert error == approximation + estimation
            expected += error / 4**n
            dataset_cases += 1
        assert expected <= approximation + F(2**level, n + 1)
        distribution_cases += 1
    schedule_cases = 0
    for dimension, n in itertools.product(range(1, 9), range(1, 1025)):
        level = (n.bit_length() - 1) // (2 * dimension)
        assert (2 ** (dimension * level)) ** 2 <= n
        schedule_cases += 1
    assert bin_index((F(1),), 1, 2) == 3
    return {"fully_enumerated_datasets": dataset_cases, "population_distributions": distribution_cases,
            "integer_schedule_cases": schedule_cases, "zero_sample_schedule": {"level": 0, "bins": 1}}


def merge_controls():
    events = tuple((i, (F(2 * i + 1, 16),), i % 2) for i in range(8))
    centralized = summarize(events, level=2)
    shards = tuple(summarize(events[2 * i:2 * i + 2], level=2) for i in range(4))
    for order in itertools.permutations(shards):
        joined = summarize((), level=2)
        for shard in order:
            joined = merge(joined, shard)
        assert joined == centralized and joined.fit() == centralized.fit()
    before = shards[0]
    for invalid in (before, summarize(events[2:4], level=1), summarize(events[2:4], level=2, labels=("a1", "a0"))):
        try:
            merge(before, invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid merge accepted")
        assert before == shards[0]
    a = summarize((("e0", (F(1, 4),), 0),))
    b = summarize((("e1", (F(1, 4),), 1),))
    correct = merge(a, b).fit()[0]
    averaged = tuple((x + y) / 2 for x, y in zip(a.fit()[0], b.fit()[0]))
    duplicated_prior = (F(1, 4), F(1, 4))
    assert correct == (F(1, 3), F(1, 3)) and correct != averaged == duplicated_prior
    world_a = (("a0", (F(1, 4),), 0), ("a1", (F(3, 4),), 1))
    world_b = (("b0", (F(1, 4),), 1), ("b1", (F(3, 4),), 0))
    assert summarize(world_a).bins == summarize(world_b).bins
    assert summarize(world_a, level=1).bins != summarize(world_b, level=1).bins
    return {"merge_orders": math.factorial(4), "rejected_merges": 3,
            "prior_once": {"correct": list(map(str, correct)), "fit_average_or_two_priors": list(map(str, averaged))},
            "same_parent_moments_different_child_moments": True}


def precision_and_bias_controls():
    scale = 2**24
    values = {F(s, r + 1) for r in range(17) for s in range(r + 1)} | {F(1, 2 * scale), F(1)}
    for value in values:
        assert abs(nearest_grid(value, scale) - value) <= F(1, 2 * scale)
        assert 0 <= value - F((value * scale).__floor__(), scale) < F(1, scale)
    mu = (F(1, 3), F(2, 3))
    rounded = tuple(nearest_grid(v, scale) for v in mu)
    positive_grid_error = squared_distance(mu, rounded)
    assert positive_grid_error == F(2, 9 * scale**2) > 0
    delta = F(1, 4 * scale)
    margin_mu = (F(1, 2) - delta, F(1, 2) + delta)
    margin_rounded = tuple(nearest_grid(v, scale) for v in margin_mu)
    assert margin_rounded == (F(1, 2), F(1, 2)) and classify(margin_rounded) == 0
    class_excess = max(margin_mu) - margin_mu[classify(margin_rounded)]
    assert class_excess == F(1, 2 * scale)
    assert class_excess**2 == 2 * squared_distance(margin_mu, margin_rounded)
    # Exact 2x2 normal equation for an indicator plus trainable bias.
    weight = bias = F(2 - 1, 2 * 2 - 1)
    assert 2 * weight + bias == weight + 2 * bias == 1
    assert weight + bias == F(2, 3) != F(1, 2)
    return {"quantized_values": len(values), "Q": scale,
            "positive_fixed_Q_regression_error": str(positive_grid_error),
            "positive_fixed_Q_class_excess": str(class_excess),
            "bin_only_prediction": "1/2", "trainable_bias_prediction": str(weight + bias)}


def off_policy_control():
    worlds = ((F(1, 2), F(0)), (F(1, 2), F(1)))
    logs = tuple(tuple((event_id, "constant-context", 0, rewards[0]) for event_id in range(8)) for rewards in worlds)
    gains = tuple(rewards[1] - rewards[0] for rewards in worlds)
    assert logs[0] == logs[1] and gains == (F(-1, 2), F(1, 2))
    return {"identical_logged_events_per_world": 8, "logging_action": "a0",
            "logging_reward": "1/2", "target_action": "a1", "target_gains": list(map(str, gains))}


def run():
    started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
    controls = {"probability": probability_controls(), "population": population_controls(),
                "merge": merge_controls(), "precision_and_bias": precision_and_bias_controls(),
                "off_policy": off_policy_control()}
    return {"status": "all finite exact controls passed", "groups": len(controls), "controls": controls,
            "elapsed_ns": time.perf_counter_ns() - started, "process_cpu_ns": time.process_time_ns() - cpu_started,
            "timing_scope": "control functions only; excludes imports and receipt serialization",
            "python": sys.version, "platform": platform.platform(),
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "base_commit": "544b4cee4a0535888ec81c994dcf8dbb4d79d29e",
            "arithmetic": "Python standard-library integers and fractions.Fraction; no floating-point risk comparisons",
            "gpu_used": False, "external_models_or_tools_called": False, "native_qualification": False,
            "scope": "Synthetic finite controls of the accompanying proof; no authorized data issuer, global learner, teacher truth, generalization experiment, speedup or PoUW certificate."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    payload = json.dumps(result, indent=2) + "\n"
    args.output.write_text(payload)
    print(payload, end="")
