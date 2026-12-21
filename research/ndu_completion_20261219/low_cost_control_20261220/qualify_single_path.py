"""Before-training path qualification using the first two observed training rows.

Fixed fixture policies force five routes. No model training or evaluation-target
reading occurs. Enumerated payloads serve only as an independent test oracle.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np

import frozen_generator
import linear_actor
import single_path
from frozen_generator import FrozenGenerator, ROUTES


class ScriptedRNG:
    def __init__(self, choices):
        self.choices = list(choices)

    def choice(self, count, p):
        if not self.choices:
            raise AssertionError("Unexpected categorical draw")
        value = self.choices.pop(0)
        if not 0 <= value < count or p[value] <= 0:
            raise AssertionError("Scripted category is impossible")
        return value


def qualify(checkpoint, train_data):
    with np.load(train_data, allow_pickle=False) as data:
        inputs = data["x"][:2].copy()
    if inputs.shape != (2, 128):
        raise ValueError("Need the first two observed training rows")
    generator = FrozenGenerator(checkpoint)
    tree = generator.tree(inputs)
    priorities = {"": [3.0, 2.0, 1.0], "T": [2.0, 3.0, 1.0],
                  "TI": [1.0, 3.0, 2.0], "I": [2.0, 1.0, 3.0],
                  "IT": [1.0, 2.0, 3.0]}
    records = []
    for row in range(2):
        initial, refined = row + 2, 7 - row
        for route in ROUTES:
            reference = (tree["image_ti"][row, initial, refined] if route == "TI" else
                         tree["image_i"][row, initial] if "I" in route else
                         tree["image0"][row, initial])
            expected_token = refined if "T" in route else initial
            modes = [(arm, mode) for arm in ("confidence", "state", "blind", "original")
                     for mode in ("greedy_actor", "stochastic")]
            modes.append(("confidence", "static"))
            for arm, mode in modes:
                fixture = FrozenGenerator(checkpoint)
                if arm == "original":
                    for name in ("actor.0.weight", "actor.0.bias", "actor.2.weight"):
                        fixture.weights[name] = np.zeros_like(fixture.weights[name])
                    fixture.weights["actor.2.bias"] = np.array(priorities[route])
                actor = (np.zeros((96, 3)), np.array(priorities[route]))
                choices = [initial]
                for action in route:
                    if mode == "stochastic":
                        choices.append({"T": 1, "I": 2}[action])
                    if action == "T":
                        choices.append(refined)
                if mode == "stochastic" and len(route) < 2:
                    choices.append(0)
                rng = ScriptedRNG(choices)
                result = single_path.rollout(fixture, inputs[row:row + 1], actor, arm, rng,
                                             greedy=mode == "greedy_actor",
                                             static_route=route if mode == "static" else None)
                if rng.choices or result["route"] != route or result["token"] != expected_token:
                    raise AssertionError("Route, token or categorical count differs")
                difference = float(np.abs(result["image"] - reference).max())
                if difference > 5e-14:
                    raise AssertionError("Executed payload differs from independent tree leaf")
                actor_macs = 0 if mode == "static" else (1536 if arm == "original" else 288)
                decisions = 1 if route == "" else 2
                expected_cost = 5792 + 3200 * int("T" in route) + 4928 * int("I" in route)
                expected_cost += actor_macs * decisions
                if result["spent"] != expected_cost or result["measured_macs"] != expected_cost:
                    raise AssertionError("Measured cost differs from independent path formula")
                counts = Counter(call["layer"] for call in result["linear_calls"])
                expected = Counter({"encoder.0": 1, "encoder.2": 1,
                                    "text_head": 1, "image_head": 1})
                for refiner, used in (("text_refiner", "T" in route), ("image_refiner", "I" in route)):
                    if used:
                        expected.update({refiner + ".0": 1, refiner + ".2": 1})
                if mode != "static":
                    expected.update({"actor.0": decisions, "actor.2": decisions} if arm == "original"
                                    else {"linear_actor": decisions})
                if counts != expected or any(call["input_shape"][0] != 1 for call in result["linear_calls"]):
                    raise AssertionError("Extra neural execution or batched enumeration")
                for event in result["trace"]:
                    if mode != "static" and event["remaining_fraction"] != (18000 - event["spent_before"]) / 18000:
                        raise AssertionError("Budget flag did not use actual spending")
                if result["forced_stop"] != (len(route) == 2):
                    raise AssertionError("Wrong forced-stop state")
                text_draws = sum(sample["kind"] != "actor" for sample in result["samples"])
                if text_draws != 1 + int("T" in route):
                    raise AssertionError("STOP sampled a replacement token")
                result["image"] = result["image"].tolist()
                records.append(dict(group="forced_route", training_row=row, route=route, arm=arm, mode=mode,
                                    maximum_image_difference=difference, expected_cost=expected_cost,
                                    passed=True, execution=result))
    # Nonconstant policies independently check observed-state feature slicing.
    actor_rng = np.random.default_rng(99123)
    actor = (actor_rng.normal(0, 0.2, (96, 3)), actor_rng.normal(0, 0.1, 3))
    for arm in ("confidence", "state", "blind", "original"):
        actor_macs = 1536 if arm == "original" else 288
        local_tree = generator.tree(inputs, actor_macs=actor_macs)
        reference_probabilities = (generator.original_probabilities(local_tree) if arm == "original" else
                                   linear_actor.action_probabilities(
                                       linear_actor.visible_features(local_tree, arm), actor))
        for row in range(2):
            for greedy in (False, True):
                result = single_path.rollout(generator, inputs[row:row + 1], actor, arm,
                                             np.random.default_rng(1551 + row), greedy=greedy)
                initial = result["samples"][0]["selected"]
                max_probability_difference = 0.0
                for event in result["trace"]:
                    used = event["used_before"]
                    if used == [False, False]:
                        expected = reference_probabilities[0][row, initial]
                    elif used == [True, False]:
                        expected = reference_probabilities[1][row, initial, event["token"]]
                    else:
                        expected = reference_probabilities[2][row, initial]
                    difference = float(np.max(np.abs(np.array(event["probabilities"]) - expected)))
                    if difference > 5e-14:
                        raise AssertionError("Observed-state actor probability differs from tree reference")
                    max_probability_difference = max(max_probability_difference, difference)
                route, terminal = result["route"], result["token"]
                reference_image = (local_tree["image_ti"][row, initial, terminal] if route == "TI" else
                                   local_tree["image_i"][row, initial] if "I" in route else
                                   local_tree["image0"][row, initial])
                image_difference = float(np.max(np.abs(result["image"] - reference_image)))
                if image_difference > 5e-14:
                    raise AssertionError("Nonconstant policy payload differs from independent leaf")
                result["image"] = result["image"].tolist()
                records.append(dict(group="nonconstant_policy", training_row=row, route=route, arm=arm,
                                    mode="greedy_actor" if greedy else "stochastic",
                                    maximum_image_difference=image_difference,
                                    maximum_probability_difference=max_probability_difference,
                                    passed=True, execution=result))
    return dict(schema="hepta.ndu.low-cost-single-path-qualification.v1", passed=True,
                scope="Actual frozen generator on two observed training inputs; fixture actors force all routes",
                training_performed=False, evaluation_targets_read=False,
                fixture_original_actor_modified_in_memory=True, checkpoint_file_modified=False,
                rows=2, cases=len(records), routes=list(ROUTES), records=records,
                maximum_image_difference=max(record["maximum_image_difference"] for record in records),
                native_hia_used=False,
                checkpoint_sha256=hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest(),
                training_input_bytes_sha256=hashlib.sha256(inputs.tobytes()).hexdigest(),
                source_sha256={Path(module.__file__).name: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                               for module in (frozen_generator, linear_actor, single_path)},
                qualification_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--train-data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = qualify(args.checkpoint, args.train_data)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({key: report[key] for key in ("passed", "cases", "maximum_image_difference")}))


if __name__ == "__main__":
    main()
