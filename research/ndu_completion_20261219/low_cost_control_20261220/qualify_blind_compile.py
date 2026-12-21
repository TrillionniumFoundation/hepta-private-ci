"""Check all fixed control states plus training-input coupled payload equality."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import blind_policy_compile
import frozen_generator
import linear_actor
import single_path
from blind_policy_compile import compile_blind_greedy
from frozen_generator import FrozenGenerator
from run_train import SEEDS, checkpoint, read_npz, sha, sources, write_json


def qualify(bundle, training):
    manifest = json.loads((training / "manifest.json").read_text())
    if manifest["source_sha256"] != sources():
        raise ValueError("Frozen training source differs")
    with np.load(bundle / "data/train.npz", allow_pickle=False) as data:
        inputs = data["x"][:2].copy()
    if inputs.shape != (2, 128):
        raise ValueError("Need two observed training rows")
    priorities = {"": [3., 2., 1.], "T": [2., 3., 1.], "TI": [1., 3., 2.],
                  "I": [2., 1., 3.], "IT": [1., 2., 3.]}
    fixtures = [("fixture_" + (route or "STOP"), 1103,
                 (np.zeros((96, 3)), np.array(bias)), route)
                for route, bias in priorities.items()]
    for seed in SEEDS:
        path = training / f"{seed}_blind.npz"
        if sha(path) != manifest["files"][path.name]:
            raise ValueError("Blind actor artifact changed")
        actor = read_npz(path)
        fixtures.append(("trained_" + str(seed), seed, (actor["weight"], actor["bias"]), None))
    records = []
    for name, seed, actor, expected_route in fixtures:
        path = checkpoint(bundle, seed)
        if sha(path) != manifest["seeds"][str(seed)]["checkpoint_sha256"]:
            raise ValueError("Generator artifact changed")
        generator = FrozenGenerator(path)
        compiled = compile_blind_greedy(actor)
        if expected_route is not None and compiled["route"] != expected_route:
            raise AssertionError("Fixture route mismatch")
        features = linear_actor.visible_features(generator.tree(inputs), "blind")
        for values, state in zip(features, ("root", "after_T", "after_I")):
            expected = np.array(compiled["states"][state]["features"])
            if not np.array_equal(values, np.broadcast_to(expected, values.shape)):
                raise AssertionError("Blind features contain a non-control-state dependency")
        coupled = []
        for row in range(2):
            draw_seed = 9197 + row
            dynamic = single_path.rollout(generator, inputs[row:row + 1], actor, "blind",
                                          np.random.default_rng(draw_seed), greedy=True)
            static = single_path.rollout(generator, inputs[row:row + 1], None, "blind",
                                         np.random.default_rng(draw_seed), static_route=compiled["route"])
            if (dynamic["route"] != compiled["route"] or static["route"] != compiled["route"]
                    or dynamic["token"] != static["token"]
                    or not np.array_equal(dynamic["image"], static["image"])
                    or dynamic["samples"] != static["samples"]
                    or dynamic["spent"] != compiled["original_macs"]
                    or static["spent"] != compiled["static_macs"]
                    or any("actor" in call["layer"] for call in static["linear_calls"])):
                raise AssertionError("Specialized execution differs in payload or cost")
            if len(dynamic["trace"]) != len(compiled["decisions"]):
                raise AssertionError("Decision count differs")
            for event, decision in zip(dynamic["trace"], compiled["decisions"]):
                node = compiled["states"][decision["state"]]
                if event["action"] != node["action"] or event["probabilities"] != node["probabilities"]:
                    raise AssertionError("Dynamic single-row decision differs from compiled graph")
            coupled.append(dict(training_row=row, token=dynamic["token"], route=dynamic["route"],
                                image_sha256=hashlib.sha256(dynamic["image"].tobytes()).hexdigest(),
                                original_macs=dynamic["spent"], static_macs=static["spent"],
                                identical_payload=True, identical_text_draws=True,
                                static_actor_calls=0))
        records.append(dict(name=name, seed=seed, compiled=compiled, coupled=coupled, passed=True))
    return dict(schema="hepta.ndu.blind-specialization-qualification.v1", passed=True,
                fixtures=5, trained_policies=3, full_control_state_checks=24,
                coupled_training_input_pairs=16, evaluation_targets_read=False,
                test_inputs_read=False, training_performed=False, records=records,
                training_manifest_sha256=sha(training / "manifest.json"),
                source_sha256={Path(module.__file__).name: sha(module.__file__) for module in
                               (blind_policy_compile, frozen_generator, linear_actor, single_path)},
                qualification_source_sha256=sha(__file__))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "training", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = qualify(args.bundle, args.training)
    write_json(args.output, report)
    print(json.dumps({key: report[key] for key in
                      ("passed", "fixtures", "trained_policies", "coupled_training_input_pairs")}))
