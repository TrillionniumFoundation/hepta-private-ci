"""Fixed synthetic tasks, independent seed pairs and descriptive paired intervals."""
from dataclasses import dataclass
import hashlib
import math

import numpy as np


@dataclass(frozen=True)
class Scenario:
    name: str
    kind: str
    length: int
    reliability: float
    hazard: float = 0.
    switches: tuple = ()


BASE_SCENARIOS = (
    Scenario("static_iid", "static", 64, .65),
    Scenario("markov_iid", "markov", 64, .8, .125),
    Scenario("forced_iid", "forced", 64, .8, switches=(48,)),
)
HELDOUT_SCENARIOS = BASE_SCENARIOS + (
    Scenario("static_long_shift", "static", 128, .6),
    Scenario("markov_high_hazard", "markov", 64, .8, .25),
    Scenario("double_switch", "forced", 96, .8, switches=(32, 80)),
)
SPLITS = {"train": (12010000, 64), "calibration": (13010000, 64), "heldout": (14010000, 128)}
BOOTSTRAP_REPLICATES = 2000


def episode(scenario, seed, initial_sign):
    if initial_sign not in (-1, 1):
        raise ValueError("Explicit mirror sign required")
    rng = np.random.Generator(np.random.PCG64(seed))
    flips = rng.random(scenario.length)
    correct = rng.random(scenario.length)
    distractors = rng.uniform(-1., 1., (scenario.length, 31))
    latent = int(initial_sign)
    truth, observations = [], []
    for index in range(scenario.length):
        if index in scenario.switches or (index > 0 and flips[index] < scenario.hazard):
            latent = -latent
        truth.append(latent)
        observations.append(latent if correct[index] < scenario.reliability else -latent)
    inputs = np.column_stack((np.asarray(observations, dtype=np.float64), distractors))
    return inputs, np.asarray(truth, dtype=np.int8)


def known_process_score(observations, scenario):
    """Oracle process parameters, never the actual latent label or initial sign."""
    evidence = math.log(scenario.reliability / (1 - scenario.reliability))
    if scenario.hazard == 0:
        count = 0
        for index, observation in enumerate(observations):
            if index in scenario.switches:
                count = -count
            count += int(observation)
        return math.tanh(.5 * evidence * count)
    odds = 0.
    for index, observation in enumerate(observations):
        if index:
            odds = 2 * math.atanh((1 - 2 * scenario.hazard) * math.tanh(odds / 2))
        if index in scenario.switches:
            odds = -odds
        odds += float(observation) * evidence
    return math.tanh(odds / 2)


def input_hash(inputs):
    return hashlib.sha256(np.asarray(inputs, dtype="<f8").tobytes()).hexdigest()


def group_summary(records, scenario_index):
    """Mirror pairs are the sampling units; bootstrap intervals are descriptive."""
    names = sorted(records[0]["scores"])
    labels = np.array([r["label"] for r in records])
    seeds = sorted({r["seed"] for r in records})
    by_seed = [[i for i, row in enumerate(records) if row["seed"] == seed] for seed in seeds]
    if any(len(indices) != 2 or {records[i]["mirror"] for i in indices} != {-1, 1} for indices in by_seed):
        raise ValueError("Complete independent mirror pairs required")
    correctness, predictions = {}, {}
    for name in names:
        values = np.array([row["scores"][name] for row in records])
        predictions[name] = np.where(values > 0, 1, -1)
        correctness[name] = predictions[name] == labels
    indices = np.random.default_rng(16000000 + scenario_index).integers(
        len(seeds), size=(BOOTSTRAP_REPLICATES, len(seeds)))
    result = {}
    for name in names:
        baseline = (("ewma_selected" if name.startswith("ewma_") else "hcsn_selected") if "_erase_" in name
                    else ("ewma_fast" if name.startswith("ewma_") else "hcsn_fast"))
        actual, previous = correctness[name], correctness[baseline]
        pair_accuracy = np.array([np.mean(actual[ids]) for ids in by_seed])
        pair_delta = np.array([np.mean(actual[ids].astype(float) - previous[ids]) for ids in by_seed])
        bootstrap = pair_delta[indices].mean(axis=1)
        quantiles = np.quantile(bootstrap, (.025, .975))
        radius = math.sqrt(2 * math.log(40) / len(seeds))
        mean = float(pair_delta.mean())
        result[name] = dict(episodes=len(records), independent_pairs=len(seeds),
            correct=int(actual.sum()), accuracy=float(actual.mean()),
            zero_scores=sum(row["scores"][name] == 0 for row in records),
            comparison_baseline=baseline,
            losses=int(np.sum(previous & ~actual)), repairs=int(np.sum(~previous & actual)),
            both_correct=int(np.sum(previous & actual)), both_wrong=int(np.sum(~previous & ~actual)),
            paired_accuracy=pair_accuracy.tolist(), paired_accuracy_change=pair_delta.tolist(),
            mean_paired_accuracy_change=mean,
            descriptive_pair_bootstrap_95_interval=quantiles.tolist(),
            distribution_free_95_hoeffding_interval=[max(-1., mean - radius), min(1., mean + radius)],
            interval_scope="Independent generated seed pairs within this scenario; bootstrap is descriptive, Hoeffding bounds the scenario mean. Neither proves universal task retention.")
    return result
