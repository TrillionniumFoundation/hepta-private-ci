"""Actual fixed single paths, followed by a separate payload-only score command."""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np

from contract import (PARENT, SEEDS, ARMS, SELECTED, models, cohort, completed,
    read_npz, write_npz, sha, require, checkpoint, finish, frozen)
from frozen_generator import FrozenGenerator
from run_single_path import checked_rollout
from metrics import load_evaluator, sampled_metrics, reference_metrics


def export(args):
    bundle, trained, out = map(Path, (args.bundle, args.training, args.output))
    prior, selected = models(bundle, trained, args.selection)
    data, _ = cohort(args.cohort, "inputs")
    cohort_hash = sha(Path(args.cohort) / "manifest.json")
    qualified = json.loads(gzip.decompress((PARENT / "single_path_qualification.json.gz").read_bytes()))
    require(qualified["passed"] and qualified["source_sha256"]["single_path.py"] == sha(PARENT / "single_path.py"),
            "Retained single-path qualification mismatch")
    out.mkdir(parents=True, exist_ok=False)
    (out / "selection.json").write_bytes(Path(args.selection).read_bytes())
    (out / "evaluator.npz").write_bytes((bundle / "run/external_evaluator.npz").read_bytes())
    count = 0
    for seed in SEEDS:
        generator = FrozenGenerator(checkpoint(bundle, seed))
        choices = selected["choices"][str(seed)]
        for arm in SELECTED:
            name, actor = choices[arm], None
            static = "T" if arm == "static" else None
            if arm in ARMS[:3]:
                parameters = read_npz(trained / f"{seed}_{arm}.npz")
                actor = parameters["weight"], parameters["bias"]
            arrays = {key: [] for key in ("token", "image", "macs", "route", "forced_stop")}
            with (out / f"{seed}_{arm}.jsonl.gz").open("xb") as raw:
                with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as trace:
                    for index, sample_id in enumerate(data["id"]):
                        draw_seed = int(np.random.SeedSequence([20261220, seed, int(sample_id)]).
                                        generate_state(1, dtype=np.uint64)[0])
                        result = checked_rollout(generator, data["x"][index:index + 1], actor,
                            arm if arm != "static" else "confidence", draw_seed,
                            name.endswith("_greedy"), static)
                        for key in arrays:
                            arrays[key].append(result[key])
                        record = dict(id=int(sample_id), training_seed=seed,
                                      random_seed=str(draw_seed), selected_policy=name, **result)
                        record["image"] = result["image"].tolist()
                        trace.write((json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode())
                        count += 1
            write_npz(out / f"{seed}_{arm}.npz", id=data["id"],
                      **{key: np.asarray(values) for key, values in arrays.items()})
            print(f"Exported paths {seed}/{arm}: {len(data['id'])}", flush=True)
    models(bundle, trained, args.selection)
    cohort(args.cohort, "inputs")
    require(cohort_hash == sha(Path(args.cohort) / "manifest.json")
            and count == 15 * len(data["id"]), "Incomplete or changed path export")
    finish(out, dict(schema="hepta.external-writers.path-export.v1", retained_rows=len(data["id"]),
        executed_paths=count, selected=selected["choices"], cohort_manifest_sha256=cohort_hash,
        training_manifest_sha256=sha(trained / "manifest.json"), train_sha256=prior["train_sha256"],
        selection_sha256=sha(args.selection), evaluation_targets_read=False,
        terminal_tree_enumerated=False, native_hia_used=False, parameter_updates=0,
        numpy_version=np.__version__))


def score(args):
    source, out = Path(args.export), Path(args.output)
    exported = completed(source, "hepta.external-writers.path-export.v1")
    require(exported["cohort_manifest_sha256"] == sha(Path(args.cohort) / "manifest.json")
            and exported["selection_sha256"] == frozen()["selection_sha256"],
            "Cohort or frozen selection changed after export")
    targets, _ = cohort(args.cohort, "targets")
    inputs, _ = cohort(args.cohort, "inputs")
    require(np.array_equal(inputs["id"], targets["id"]), "Input/target ids differ")
    evaluator = load_evaluator(source, exported)
    out.mkdir(parents=True, exist_ok=False)
    for seed in SEEDS:
        values = dict(id=targets["id"], label=targets["label"])
        values.update(reference_metrics(inputs["x"][:, :64], targets, evaluator))
        for arm in SELECTED:
            output = read_npz(source / f"{seed}_{arm}.npz")
            require(np.array_equal(output["id"], targets["id"]), "Path/target ids differ")
            name = exported["selected"][str(seed)][arm]
            row = sampled_metrics(output, targets, evaluator)
            decisions = np.where(output["route"] == "", 1, 2)
            actor_cost = 0 if arm == "static" else (1536 if arm == "original" else 288)
            has_text = np.isin(output["route"], ("T", "TI", "IT"))
            has_image = np.isin(output["route"], ("I", "TI", "IT"))
            expected = 5792 + 3200 * has_text + 4928 * has_image + decisions * actor_cost
            require(np.array_equal(expected, output["macs"])
                    and np.array_equal(output["forced_stop"], np.isin(output["route"], ("TI", "IT")))
                    and (arm != "static" or np.all(output["route"] == "T")), "Path ledger mismatch")
            values.update({name + "::" + key: value for key, value in row.items()})
        write_npz(out / f"{seed}.npz", **values)
    cohort(args.cohort, "targets")
    require(exported["cohort_manifest_sha256"] == sha(Path(args.cohort) / "manifest.json"),
            "Cohort changed during scoring")
    finish(out, dict(schema="hepta.external-writers.scores.v1", scope="actual_single_path",
        retained_rows=len(targets["id"]), selected=exported["selected"],
        cohort_manifest_sha256=exported["cohort_manifest_sha256"],
        export_manifest_sha256=sha(source / "manifest.json"),
        targets_sha256=sha(Path(args.cohort) / "targets.npz"),
        model_inference_during_scoring=False, external_policy_selection=False,
        writer_ids_available=False, numpy_version=np.__version__))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("export", "score"))
    for name in ("cohort", "output"):
        parser.add_argument("--" + name, required=True)
    for name in ("bundle", "training", "selection", "export"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    required = ("bundle", "training", "selection") if args.command == "export" else ("export",)
    if any(getattr(args, name) is None for name in required):
        parser.error("Missing command-specific inputs: " + ",".join(required))
    (export if args.command == "export" else score)(args)
