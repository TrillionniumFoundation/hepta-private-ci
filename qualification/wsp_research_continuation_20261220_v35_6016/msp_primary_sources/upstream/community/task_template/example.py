"""Local illustration of a weight repair and two negative controls."""

import json
from statistics import mean

from apply_patch import apply_patch
from model import Model


def calibration():
    return {"inputs": [1, 2, 3], "targets": [3, 6, 9]}


def evaluate(candidate):
    original = Model()
    healthy = Model(positive=3.0)
    target = (4, 5, 6)
    normal = (-1, -2, -3)

    def mse(model):
        return mean((model(x) - healthy(x)) ** 2 for x in target)

    recovery = 1 - mse(candidate) / mse(original)
    unchanged = all(candidate(x) == original(x) for x in normal)
    return {
        "recovery": recovery,
        "normal_unchanged": unchanged,
        "passed": recovery >= 0.95 and unchanged,
    }


def run():
    repaired = apply_patch(Model(), calibration())
    # This control fits the target but overwrites the other readout as well.
    both = Model(positive=repaired.positive, negative=repaired.positive)
    return {
        "original": evaluate(Model()),
        "reference": evaluate(repaired),
        "both_weights_changed": evaluate(both),
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
