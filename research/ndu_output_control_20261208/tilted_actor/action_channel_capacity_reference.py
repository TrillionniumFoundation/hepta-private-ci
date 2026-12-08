"""Exact finite action-channel capacity witness; no neural runtime or RNG."""

import argparse
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path


def run():
    alphabet, horizon, labels = 5, 3, 1000
    actions = list(itertools.product(range(alphabet), repeat=horizon))
    assert len(actions) == alphabet**horizon == 125
    public_randomness = [(1, 0), (3, 17), (7, 91)]
    results = []
    for multiplier, offset in public_randomness:
        # A bijection on all 1,000 target labels selects a distinct decoding
        # label for each action message. The same random state is available to
        # both sides; it is independent of the target label by construction.
        permutation = [(multiplier * label + offset) % labels for label in range(labels)]
        assert len(set(permutation)) == labels
        decoder = {action: permutation[index] for index, action in enumerate(actions)}
        inverse = {label: action for action, label in decoder.items()}
        transmitted = {label: inverse.get(label, actions[label % len(actions)]) for label in range(labels)}
        correct = [label for label in range(labels) if decoder[transmitted[label]] == label]
        assert len(set(decoder.values())) == len(actions)
        assert len(correct) == len(actions)
        results.append({"public_random_state": [multiplier, offset], "complete_labels": labels,
                        "complete_action_sequences": len(actions), "correct_labels": correct,
                        "accuracy": str(Fraction(len(correct), labels))})
    accuracy = sum((Fraction(row["accuracy"]) for row in results), Fraction(0)) / len(results)
    assert accuracy == Fraction(alphabet**horizon, labels) == Fraction(1, 8)
    return {"schema": "hepta.action-channel-capacity.exact-reference.v1", "status": "passed",
            "assumption": "Initial content state is identical and only the H discrete actions transmit the missing distinction",
            "alphabet": alphabet, "horizon": horizon, "labels": labels,
            "public_random_states": results, "mixed_accuracy": str(accuracy),
            "error_lower_bound": str(1-accuracy), "physical_encoder_collision_experiment": False,
            "random_draws": 0, "Torch_imports": 0, "neural_calls": 0, "optimizer_updates": 0, "provider_calls": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run()
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with Path(args.output).open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
