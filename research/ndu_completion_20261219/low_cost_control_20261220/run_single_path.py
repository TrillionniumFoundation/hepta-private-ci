"""Export selected single-path outputs, then score them in a separate invocation."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

import numpy as np

from frozen_generator import FrozenGenerator, FEE, ROUTES, sigmoid
from run_train import SEEDS, SOURCE, checkpoint, sources, sha, read_npz, write_json, write_npz
from single_path import rollout

ARMS = ("confidence", "state", "blind", "original", "static")


def execution_sources():
    return sources() | {name: sha(SOURCE / name) for name in
                        ("single_path.py", "run_single_path.py", "SINGLE_PATH_PROTOCOL.md")}


def verify_files(directory, manifest):
    for name, digest in manifest["files"].items():
        if Path(name).name != name or sha(directory / name) != digest:
            raise ValueError("Artifact identity mismatch: " + name)


def checked_rollout(generator, x, actor, arm, seed, greedy, static_route):
    draws, candidate = [], []
    rng = np.random.default_rng(seed)
    class RecordedRNG:
        def choice(self, count, p):
            chosen = rng.choice(count, p=p)
            draws.append((count, int(chosen)))
            return chosen
    original_linear = generator.linear
    def observed_linear(name, value):
        output = original_linear(name, value)
        if name == "image_head":
            candidate[:] = [output.copy()]
        elif name == "image_refiner.2":
            candidate[0] = candidate[0] + output
        return output
    generator.linear = observed_linear
    try:
        result = rollout(generator, x, actor, arm, RecordedRNG(), greedy, static_route)
    finally:
        generator.linear = original_linear
    route = result["route"]
    if route not in ROUTES or (static_route is not None and route != static_route):
        raise ValueError("Executed route differs from selected policy")
    actor_cost = 0 if static_route is not None else (1536 if arm == "original" else 288)
    decisions = 1 if route == "" else 2
    expected = Counter({"encoder.0": 1, "encoder.2": 1, "text_head": 1, "image_head": 1})
    for name, used in (("text_refiner", "T" in route), ("image_refiner", "I" in route)):
        if used:
            expected.update({name + ".0": 1, name + ".2": 1})
    if actor_cost:
        expected.update({"actor.0": decisions, "actor.2": decisions} if arm == "original"
                        else {"linear_actor": decisions})
    measured = 0
    for call in result["linear_calls"]:
        ins, outs = call["input_shape"], call["output_shape"]
        weight = [outs[1], ins[1]] if call["weight_layout"] == "out_in" else [ins[1], outs[1]]
        if ins[0] != 1 or outs[0] != 1 or call["weight_shape"] != weight or call["macs"] != ins[1] * outs[1]:
            raise ValueError("Invalid actual Linear shape or MAC record")
        measured += ins[1] * outs[1]
    formula = 5792 + 3200 * int("T" in route) + 4928 * int("I" in route) + decisions * actor_cost
    if (Counter(call["layer"] for call in result["linear_calls"]) != expected
            or measured != formula or measured != result["spent"] or measured != result["macs"]
            or measured != result["measured_macs"] or measured > 18000):
        raise ValueError("Executed call inventory or budget differs")
    text_draws = [value for count, value in draws if count == 10]
    expected_actor_draws = decisions if static_route is None and not greedy else 0
    if (sum(count == 3 for count, _ in draws) != expected_actor_draws
            or len(text_draws) != 1 + int("T" in route) or result["token"] != text_draws[-1]
            or not np.array_equal(result["image"], sigmoid(candidate[0])[0])):
        raise ValueError("Returned payload differs from the last actual candidate")
    if len(route) < 2 and (result["trace"][-1]["action"] != 0 or
                          result["trace"][-1]["token"] != result["token"]):
        raise ValueError("STOP replaced the current token")
    if result["forced_stop"] != (len(route) == 2):
        raise ValueError("Wrong forced-stop state")
    result.update(independent_mac_check=True, last_candidate_preserved=True,
                  observed_rng_draws=draws)
    return result


def export(args):
    bundle, trained, out = map(Path, (args.bundle, args.training, args.output))
    prior = json.loads((trained / "manifest.json").read_text())
    fixed = execution_sources()
    if prior["source_sha256"] != sources():
        raise ValueError("Training source changed")
    verify_files(trained, prior)
    selected = json.loads(Path(args.selection).read_text())
    if (selected["schema"] != "hepta.low-cost.selection.v1" or selected["split"] != "validation"
            or selected["source_sha256"] != sources()
            or selected["training_manifest_sha256"] != sha(trained / "manifest.json")):
        raise ValueError("Validation selection does not match training")
    qualification_path = SOURCE / "single_path_qualification.json.gz"
    qualified = json.loads(gzip.decompress(qualification_path.read_bytes()))
    if not qualified["passed"] or qualified["source_sha256"]["single_path.py"] != fixed["single_path.py"]:
        raise ValueError("Single-path source does not match qualification")
    input_path = bundle / "data/test_inputs.npz"
    data = read_npz(input_path)
    if (set(data) != {"x", "id"} or data["x"].shape != (360, 128)
            or data["id"].shape != (360,) or data["id"].dtype != np.int64
            or (data["id"] < 0).any() or len(np.unique(data["id"])) != 360
            or np.intersect1d(data["id"], read_npz(trained / "train_ids.npz")["id"]).size):
        raise ValueError("Expected 360 unique target-blind held-out inputs")
    out.mkdir(parents=True, exist_ok=False)
    (out / "selection.json").write_bytes(Path(args.selection).read_bytes())
    manifest = dict(schema="hepta.low-cost.single-path.export.v1", split="test",
                    source_sha256=fixed, training_manifest_sha256=sha(trained / "manifest.json"),
                    selection_sha256=sha(args.selection), inputs_sha256=sha(input_path),
                    evaluation_targets_read=False, terminal_tree_enumerated=False, native_hia_used=False,
                    qualification_gzip_sha256=sha(qualification_path),
                    evaluator_sha256=sha(bundle / "run/external_evaluator.npz"),
                    train_sha256=prior["train_sha256"], numpy_version=np.__version__, seeds={})
    for seed in SEEDS:
        generator_path = checkpoint(bundle, seed)
        if sha(generator_path) != prior["seeds"][str(seed)]["checkpoint_sha256"]:
            raise ValueError("Frozen generator identity changed")
        generator, choices = FrozenGenerator(generator_path), selected["choices"][str(seed)]
        if set(choices) != set(ARMS):
            raise ValueError("Expected exactly five selected policies")
        manifest["seeds"][str(seed)] = dict(checkpoint_sha256=sha(generator_path), policies=choices)
        for arm in ARMS:
            name, actor, static = choices[arm], None, None
            if arm == "static":
                static = name.removeprefix("static_")
                static = "" if static == "STOP" else static
                if not name.startswith("static_") or static not in ROUTES:
                    raise ValueError("Unknown selected static route")
            elif name not in (arm + "_greedy", arm + "_stochastic"):
                raise ValueError("Unknown selected dynamic policy")
            if arm in ARMS[:3]:
                state = read_npz(trained / f"{seed}_{arm}.npz")
                actor = state["weight"], state["bias"]
            arrays = {key: [] for key in ("token", "image", "macs", "route", "forced_stop")}
            with (out / f"{seed}_{arm}.jsonl.gz").open("xb") as raw:
                with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as trace:
                    for index, sample_id in enumerate(data["id"]):
                        draw_seed = int(np.random.SeedSequence([20261220, seed, int(sample_id)]).
                                        generate_state(1, dtype=np.uint64)[0])
                        result = checked_rollout(generator, data["x"][index:index + 1], actor,
                                                 arm if arm != "static" else "confidence",
                                                 draw_seed, name.endswith("_greedy"), static)
                        for key in arrays:
                            arrays[key].append(result[key])
                        record = dict(id=int(sample_id), training_seed=seed, random_seed=str(draw_seed),
                                      selected_policy=name, **result)
                        record["image"] = result["image"].tolist()
                        trace.write((json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode())
            write_npz(out / f"{seed}_{arm}.npz", id=data["id"], **{k: np.asarray(v) for k, v in arrays.items()})
    if fixed != execution_sources():
        raise ValueError("Execution source changed during export")
    manifest["executed_paths"] = 3 * 5 * 360
    manifest["files"] = {p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}
    write_json(out / "manifest.json", manifest)


def score(args):
    bundle, out = Path(args.bundle), Path(args.output)
    manifest = json.loads((out / "manifest.json").read_text())
    if manifest["schema"] != "hepta.low-cost.single-path.export.v1" or manifest["source_sha256"] != execution_sources():
        raise ValueError("Single-path export/source mismatch")
    verify_files(out, manifest)
    if sha(out / "selection.json") != manifest["selection_sha256"]:
        raise ValueError("Selection changed after export")
    target_path, evaluator_path = bundle / "data/test_targets.npz", bundle / "run/external_evaluator.npz"
    target, evaluator = read_npz(target_path), read_npz(evaluator_path)
    if (set(target) != {"id", "target", "label"} or target["target"].shape != (360, 64)
            or target["label"].shape != (360,) or not np.isfinite(target["target"]).all()
            or np.any((target["target"] < 0) | (target["target"] > 1))
            or not np.isin(target["label"], np.arange(10)).all()
            or sha(evaluator_path) != manifest["evaluator_sha256"]
            or str(evaluator["train_sha256"]) != manifest["train_sha256"]
            or evaluator["coef"].shape != (10, 64) or not np.array_equal(evaluator["classes"], np.arange(10))):
        raise ValueError("Scoring target/evaluator mismatch")
    destination = out / "sampled_scores"
    destination.mkdir(exist_ok=False)
    summary = dict(schema="hepta.low-cost.single-path.scores.v1", seeds={},
                   export_manifest_sha256=sha(out / "manifest.json"), targets_sha256=sha(target_path),
                   scope="One actual stochastic text/image path per selected policy, seed and input; not 320-leaf expectation",
                   test_reused_from_prior_research=True, paired_policy_sampling=True)
    for seed in SEEDS:
        rows, values = {}, {"id": target["id"]}
        for arm in ARMS:
            output = read_npz(out / f"{seed}_{arm}.npz")
            image, token, macs = output["image"], output["token"], output["macs"]
            if (not np.array_equal(output["id"], target["id"]) or image.shape != (360, 64)
                    or token.shape != (360,) or not np.isin(token, np.arange(10)).all()
                    or not np.isfinite(image).all() or np.any((image < 0) | (image > 1))
                    or macs.shape != (360,) or np.any((macs < 0) | (macs > 18000))):
                raise ValueError("Invalid generated output")
            clean = target["target"].astype(np.float64)
            weight = 1 + 3 * clean
            mse = ((image - clean) ** 2 * weight).sum(-1) / weight.sum(-1)
            text_ok = token == target["label"]
            image_class = (image @ evaluator["coef"].T + evaluator["intercept"]).argmax(-1)
            image_ok = image_class == target["label"]
            g = text_ok * (1 - mse)
            metrics = dict(G=g, utility=g - FEE * macs, measured_macs=macs,
                           text_accuracy=text_ok, weighted_mse=mse, image_classifier_accuracy=image_ok,
                           text_image_consistency=token == image_class,
                           joint_success=text_ok & image_ok & (mse <= .08))
            values.update({arm + "::" + key: value for key, value in metrics.items()})
            rows[arm] = {key: float(value.mean()) for key, value in metrics.items()}
            rows[arm]["route_counts"] = dict(Counter(str(route) or "STOP" for route in output["route"]))
        paired = {arm: {key: float((values[arm + "::" + key] - values["static::" + key]).mean())
                        for key in ("utility", "G", "measured_macs")} for arm in ARMS[:-1]}
        write_npz(destination / f"{seed}.npz", **values)
        summary["seeds"][str(seed)] = dict(policies=rows, paired_delta_vs_static=paired)
    write_json(destination / "summary.json", summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("export", "score"))
    for option in ("bundle", "output"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--training")
    parser.add_argument("--selection")
    arguments = parser.parse_args()
    if arguments.command == "export" and (not arguments.training or not arguments.selection):
        parser.error("export requires --training and --selection")
    (export if arguments.command == "export" else score)(arguments)
