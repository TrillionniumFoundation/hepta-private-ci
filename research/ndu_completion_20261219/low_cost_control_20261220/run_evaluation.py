"""Export target-blind terminal laws; score only an already frozen export."""
import argparse
import json
from pathlib import Path

import numpy as np

from frozen_generator import FrozenGenerator, terminal_layout, ROUTES, SLICES, FEE, BUDGET
from linear_actor import ARMS, action_probabilities, visible_features, terminal_mass, route_macs
from run_train import SEEDS, checkpoint, sources, sha, read_npz, write_npz, write_json

MODES = ("stochastic", "greedy")


def verify_files(directory, manifest):
    for name, digest in manifest["files"].items():
        if Path(name).name != name or sha(directory / name) != digest:
            raise ValueError("Artifact identity mismatch: " + name)


def training(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    if manifest["source_sha256"] != sources():
        raise ValueError("Training/source mismatch")
    verify_files(directory, manifest)
    return manifest


def export(args):
    bundle, trained, out = map(Path, (args.bundle, args.training, args.output))
    prior = training(trained)
    fixed = sources()
    selected = None
    if args.split == "test":
        if not args.selection:
            raise ValueError("Test export requires the frozen validation selection")
        selected = json.loads(Path(args.selection).read_text())
        if (selected["source_sha256"] != fixed or selected["split"] != "validation"
                or selected["training_manifest_sha256"] != sha(trained / "manifest.json")):
            raise ValueError("Validation selection identity mismatch")
    input_path = bundle / f"data/{args.split}_inputs.npz"
    data = read_npz(input_path)
    if set(data) != {"x", "id"} or data["x"].shape != (len(data["id"]), 128):
        raise ValueError("Export accepts observed inputs and identifiers only")
    if data["id"].dtype != np.int64 or len(np.unique(data["id"])) != len(data["id"]):
        raise ValueError("Invalid input identifiers")
    if np.intersect1d(data["id"], read_npz(trained / "train_ids.npz")["id"]).size:
        raise ValueError("Evaluation and training identifiers overlap")
    out.mkdir(parents=True, exist_ok=False)
    evaluator_path = bundle / "run/external_evaluator.npz"
    with (out / "evaluator.npz").open("xb") as handle:
        handle.write(evaluator_path.read_bytes())
    if selected is not None:
        with (out / "selection.json").open("xb") as handle:
            handle.write(Path(args.selection).read_bytes())
    for seed in SEEDS:
        path = checkpoint(bundle, seed)
        if sha(path) != prior["seeds"][str(seed)]["checkpoint_sha256"]:
            raise ValueError("Generator changed after training")
        generator = FrozenGenerator(path)
        tree = generator.tree(data["x"])
        law = terminal_layout(tree)
        law.update(id=data["id"], observed_pixels=data["x"][:, :64])
        for arm in ARMS:
            parameters = read_npz(trained / f"{seed}_{arm}.npz")
            for mode in MODES:
                probabilities = action_probabilities(visible_features(tree, arm),
                    [parameters["weight"], parameters["bias"]], greedy=mode == "greedy")
                law[f"mass::{arm}_{mode}"] = terminal_mass(tree, probabilities)
                law[f"macs::{arm}_{mode}"] = route_macs(288)
        original = generator.tree(data["x"], actor_macs=1536)
        for mode in MODES:
            law[f"mass::original_{mode}"] = terminal_mass(original,
                generator.original_probabilities(original, greedy=mode == "greedy"))
            law[f"macs::original_{mode}"] = route_macs(1536)
        for route, indices in zip(ROUTES, SLICES):
            name = "static_" + (route or "STOP")
            mass = np.zeros_like(law["base_mass"])
            mass[:, indices] = law["base_mass"][:, indices]
            law[f"mass::{name}"] = mass
            law[f"macs::{name}"] = route_macs(0)
        for key, mass in law.items():
            if key.startswith("mass::") and (not np.isfinite(mass).all() or (mass < 0).any()
                    or not np.allclose(mass.sum(1), 1, atol=2e-14, rtol=0)):
                raise ArithmeticError("Invalid exported terminal mass")
        write_npz(out / f"{seed}.npz", **law)
    if sources() != fixed:
        raise ValueError("Source changed during export")
    write_json(out / "manifest.json", dict(schema="hepta.low-cost.export.v1", split=args.split,
        source_sha256=fixed, training_manifest_sha256=sha(trained / "manifest.json"),
        inputs_sha256=sha(input_path), evaluation_targets_read=False,
        selection_sha256=sha(args.selection) if selected is not None else None,
        checkpoint_sha256={str(s): sha(checkpoint(bundle, s)) for s in SEEDS},
        files={p.name: sha(p) for p in sorted(out.iterdir()) if p.is_file()}))


def score(args):
    bundle, trained, out = map(Path, (args.bundle, args.training, args.output))
    prior = training(trained)
    exported = json.loads((out / "manifest.json").read_text())
    if (exported["split"] != args.split or exported["source_sha256"] != sources()
            or exported["training_manifest_sha256"] != sha(trained / "manifest.json")):
        raise ValueError("Scoring/export identity mismatch")
    verify_files(out, exported)
    if exported["inputs_sha256"] != sha(bundle / f"data/{args.split}_inputs.npz"):
        raise ValueError("Input archive changed")
    selected = json.loads((out / "selection.json").read_text()) if args.split == "test" else None
    if selected is not None and sha(out / "selection.json") != exported["selection_sha256"]:
        raise ValueError("Selection changed after test export")
    target_path = bundle / f"data/{args.split}_targets.npz"
    targets = read_npz(target_path)
    evaluator = read_npz(out / "evaluator.npz")
    if (str(evaluator["train_sha256"]) != prior["train_sha256"]
            or evaluator["coef"].shape != (10, 64)
            or not np.array_equal(evaluator["classes"], np.arange(10))):
        raise ValueError("External evaluator identity mismatch")
    if (set(targets) != {"target", "label", "id"} or not np.isfinite(targets["target"]).all()
            or ((targets["target"] < 0) | (targets["target"] > 1)).any()
            or not np.isin(targets["label"], np.arange(10)).all()):
        raise ValueError("Invalid scoring targets")
    destination = out / "scores"
    destination.mkdir(exist_ok=False)
    summary = dict(schema="hepta.low-cost.scores.v1", split=args.split, seeds={},
        targets_sha256=sha(target_path), export_manifest_sha256=sha(out / "manifest.json"),
        test_reused_from_prior_research=True, evaluator_sha256=sha(out / "evaluator.npz"))
    choices = {}
    for seed in SEEDS:
        law = read_npz(out / f"{seed}.npz")
        n = len(law["id"])
        if (not np.array_equal(law["id"], targets["id"])
                or targets["target"].shape != (n, 64) or targets["label"].shape != (n,)):
            raise ValueError("Output and target identity/shape mismatch")
        pixels, token = law["image"], law["token"]
        if not np.isfinite(pixels).all() or ((pixels < 0) | (pixels > 1)).any():
            raise ValueError("Invalid generated pixels")
        clean = targets["target"][:, None, :].astype(np.float64)
        weights = 1 + 3 * clean
        mse = ((pixels - clean) ** 2 * weights).sum(-1) / weights.sum(-1)
        text_ok = token == targets["label"][:, None]
        image_class = (pixels @ evaluator["coef"].T + evaluator["intercept"]).argmax(-1)
        image_ok = image_class == targets["label"][:, None]
        leaf = dict(G=text_ok * (1 - mse), text_accuracy=text_ok, weighted_mse=mse,
                    image_classifier_accuracy=image_ok, text_image_consistency=token == image_class,
                    joint_success=text_ok & image_ok & (mse <= .08))
        per_input, rows = {"id": law["id"]}, {}
        for key in sorted(k for k in law if k.startswith("mass::")):
            name, mass = key[6:], law[key]
            macs = law["macs::" + name]
            if macs.max() > BUDGET or macs.min() < 0:
                raise ValueError("Invalid terminal budget")
            metrics = {k: (mass * v).sum(1) for k, v in leaf.items()}
            metrics["expected_macs"] = (mass * macs).sum(1)
            metrics["utility"] = metrics["G"] - FEE * metrics["expected_macs"]
            metrics.update({"route_probability_" + (r or "STOP"): mass[:, s].sum(1)
                            for r, s in zip(ROUTES, SLICES)})
            per_input.update({name + "::" + k: v for k, v in metrics.items()})
            rows[name] = {k: float(v.mean()) for k, v in metrics.items()}
        choices[str(seed)] = ({arm: max((arm + "_" + m for m in MODES),
            key=lambda name: rows[name]["utility"]) for arm in (*ARMS, "original")}
            if selected is None else selected["choices"][str(seed)].copy())
        if selected is None:
            choices[str(seed)]["static"] = max(("static_" + (r or "STOP") for r in ROUTES),
                                               key=lambda name: rows[name]["utility"])
        baseline = choices[str(seed)]["static"]
        paired = {arm: {metric: float((per_input[name + "::" + metric]
                        - per_input[baseline + "::" + metric]).mean())
                        for metric in ("utility", "G", "expected_macs")}
                  for arm, name in choices[str(seed)].items() if arm != "static"}
        reference = {}
        for name, image in (("clean_target", targets["target"]), ("corrupted_input", law["observed_pixels"])):
            prediction = (image @ evaluator["coef"].T + evaluator["intercept"]).argmax(-1)
            reference[name] = float((prediction == targets["label"]).mean())
        write_npz(destination / f"{seed}.npz", **per_input)
        summary["seeds"][str(seed)] = dict(policies=rows, selected=choices[str(seed)],
            paired_delta_vs_selected_static=paired, evaluator_reference_accuracy=reference,
            per_input_sha256=sha(destination / f"{seed}.npz"))
    write_json(destination / "summary.json", summary)
    if selected is None:
        write_json(out / "selection.json", dict(schema="hepta.low-cost.selection.v1", split="validation",
            choices=choices, source_sha256=sources(), training_manifest_sha256=sha(trained / "manifest.json"),
            validation_export_manifest_sha256=sha(out / "manifest.json"),
            validation_scores_sha256=sha(destination / "summary.json")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("export", "score"))
    for name in ("bundle", "training", "output"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--split", choices=("validation", "test"), required=True)
    parser.add_argument("--selection")
    args = parser.parse_args()
    (export if args.command == "export" else score)(args)
