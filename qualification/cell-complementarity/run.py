"""Development, frozen training, then separate held-out confirmation stages."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np

from task import (FAMILIES, SEEDS, SETTINGS, array_digest, canonical, digest,
                  episodes, verify_upstream, write_json)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_protocol():
    root = Path(__file__).parent
    manifest = json.loads((root / "PROTOCOL_MANIFEST.json").read_text())
    for name, checksum in manifest["files"].items():
        if sha(root / name) != checksum:
            raise ValueError("frozen protocol/source changed: " + name)
    if manifest["settings"] != SETTINGS or manifest["seeds"] != list(SEEDS):
        raise ValueError("runtime configuration differs from frozen protocol")
    return manifest, sha(root / "PROTOCOL_MANIFEST.json")


def retain_training(root, family, seed, phase, profile):
    from models import save_models, train
    path = root / (family + "-" + str(seed))
    path.mkdir()
    data = episodes(seed, family, phase, SETTINGS["train_rows"], SETTINGS["train_length"])
    with (path / "TRAINING.npz").open("xb") as stream:
        np.savez_compressed(stream, **data)
    models, training = train(data, seed, profile)
    records = save_models(path, models)
    training.update(family=family, seed=seed, phase=phase,
                    data_arrays_sha256=array_digest(data),
                    train_file_sha256=sha(path / "TRAINING.npz"),
                    parameter_counts={"mem": sum(a.size for a in models["mem_candidate"]._cell.head.arrays),
                                      "pred": models["pred_candidate"].kernel.parameter_count})
    write_json(path / "TRAINING.json", training)
    print(canonical(dict(stage="trained", family=family, seed=seed,
                         wall_seconds=training["wall_seconds"],
                         flat_parameter_difference=training["flat_max_parameter_difference"])), flush=True)
    return path, models, records


def retain_evaluation(path, models, family, seed, length, phase, protocol_sha, formal):
    from models import evaluate, stateful_readback
    rows = SETTINGS["confirm_rows"] if formal else 512
    data = episodes(seed, family, phase, rows, length)
    started, cpu = time.perf_counter(), time.process_time()
    result, raw = evaluate(models, data)
    checks = stateful_readback(models, data, rows=8)
    if any(not c["prediction_preserved_state"] or not c["retained_goal_equal"]
           or c["max_logit_difference"] > 1e-12 for c in checks):
        raise ValueError("stateful and batched serving disagree")
    comparisons = {}
    # One-sided paired Hoeffding bounds over both contrasts in ALL 96 conditions.
    count = len(FAMILIES) * len(SEEDS) * len(SETTINGS["confirm_lengths"]) * 2
    radius = math.sqrt(2 * math.log(count / 0.05) / rows) if formal else None
    for arm in ("mem_erased", "pred_reset"):
        full = raw["action_joint"] == data["optimal_action"]
        control = raw["action_" + arm] == data["optimal_action"]
        gap = float(np.mean(full.astype(float) - control.astype(float)))
        comparisons[arm] = dict(gap=gap, radius=radius,
                               lower_bound=gap-radius if formal else None,
                               exceeds_practical_margin=(gap-radius > 0.1) if formal else None)
    raw_path = path / ("confirmation_" if formal else "development_")
    raw_path = raw_path.with_name(raw_path.name + str(length) + ".npz")
    with raw_path.open("xb") as stream:
        np.savez_compressed(stream, **data, **raw)
    output = dict(family=family, seed=seed, length=length, phase=phase, rows=rows,
                  protocol_sha256=protocol_sha, arms=result,
                  comparisons=comparisons, stateful_checks=checks,
                  raw_file=raw_path.name, raw_sha256=sha(raw_path),
                  wall_seconds=time.perf_counter()-started,
                  cpu_seconds=time.process_time()-cpu,
                  formal_confirmation=formal)
    report_path = raw_path.with_suffix(".json")
    write_json(report_path, output)
    print(canonical(dict(stage="confirmed" if formal else "development",
                         family=family, seed=seed, length=length,
                         joint_accuracy=result["joint"]["accuracy"],
                         mem_erased=result["mem_erased"]["accuracy"],
                         pred_reset=result["pred_reset"]["accuracy"],
                         flat_mismatches=result["diagnostics"]["flat_action_mismatches"])), flush=True)
    return output


def prepare(root, protocol_commit):
    manifest, checksum = check_protocol()
    root.mkdir()
    write_json(root / "PROTOCOL_MANIFEST.json", manifest)
    started, cpu = time.perf_counter(), time.process_time()
    records = []
    for family in FAMILIES:
        for seed in SEEDS:
            path, _, models = retain_training(root, family, seed, 1, checksum)
            records.append(dict(condition=path.name, family=family, seed=seed, models=models))
    frozen = dict(schema="hepta.cell.complementarity-frozen.v1",
                  protocol_commit=protocol_commit, protocol_sha256=checksum,
                  conditions=records,
                  files={str(p.relative_to(root)): sha(p) for p in sorted(root.rglob("*")) if p.is_file()},
                  wall_seconds=time.perf_counter()-started,
                  cpu_seconds=time.process_time()-cpu,
                  confirmation_generated=False,
                  python=platform.python_version(), numpy=np.__version__)
    write_json(root / "MODELS_FROZEN.json", frozen)
    return frozen


def confirm(root):
    from models import load_models
    _, checksum = check_protocol()
    frozen = json.loads((root / "MODELS_FROZEN.json").read_text())
    if frozen["protocol_sha256"] != checksum:
        raise ValueError("training used another frozen protocol")
    for name, expected in frozen["files"].items():
        if sha(root / name) != expected:
            raise ValueError("frozen training artifact changed: " + name)
    expected = [(family, seed) for family in FAMILIES for seed in SEEDS]
    if [(x["family"], x["seed"]) for x in frozen["conditions"]] != expected:
        raise ValueError("missing or reordered preregistered conditions")
    started, cpu = time.perf_counter(), time.process_time()
    results = []
    for item in frozen["conditions"]:
        path = root / item["condition"]
        models = load_models(path)
        for length in SETTINGS["confirm_lengths"]:
            report = path / ("confirmation_" + str(length) + ".json")
            if report.exists():
                prior = json.loads(report.read_text())
                if (prior["protocol_sha256"] != checksum
                    or prior["family"] != item["family"] or prior["seed"] != item["seed"]
                    or prior["length"] != length or prior["phase"] != 2
                    or prior["raw_sha256"] != sha(path / prior["raw_file"])):
                    raise ValueError("retained confirmation result changed")
                results.append(prior)
            else:
                results.append(retain_evaluation(path, models, item["family"], item["seed"],
                                                 length, 2, checksum, True))
    for name, expected_hash in frozen["files"].items():
        if sha(root / name) != expected_hash:
            raise ValueError("confirmation altered frozen training artifacts")
    groups = {}
    for family in FAMILIES:
        for length in SETTINGS["confirm_lengths"]:
            selected = [r for r in results if r["family"] == family and r["length"] == length]
            groups[family + ":" + str(length)] = dict(
                seeds=len(selected), rows=sum(r["rows"] for r in selected),
                accuracies={arm: float(np.mean([r["arms"][arm]["accuracy"] for r in selected]))
                            for arm in selected[0]["arms"] if arm != "diagnostics"},
                passes={contrast: sum(r["comparisons"][contrast]["exceeds_practical_margin"]
                                     for r in selected) for contrast in ("mem_erased", "pred_reset")})
    summary = dict(schema="hepta.cell.complementarity-confirmation.v1",
                   protocol_commit=frozen["protocol_commit"], protocol_sha256=checksum,
                   frozen_manifest_sha256=sha(root / "MODELS_FROZEN.json"),
                   conditions=len(results), fitted_conditions=len(frozen["conditions"]),
                   initialization_seeds=len(SEEDS), synthetic_task_classes=len(FAMILIES),
                   heldout_rows=sum(r["rows"] for r in results),
                   groups=groups,
                   flat_action_mismatches=sum(r["arms"]["diagnostics"]["flat_action_mismatches"] for r in results),
                   candidate_order_mismatches=sum(r["arms"]["diagnostics"]["candidate_order_mismatches"] for r in results),
                   wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu,
                   scope="synthetic controlled mechanisms; no production, independent real-world-source or RSI claim",
                   integration_candidate={"family": "constant_mode", "seed": SEEDS[0], "length": 8})
    write_json(root / "SUMMARY.json", summary)
    return summary


def pilot(root):
    root.mkdir()
    started, cpu = time.perf_counter(), time.process_time()
    snapshot = {p.name: p.read_text() for p in Path(__file__).parent.iterdir()
                if p.suffix == ".py" or p.name == "UPSTREAM.json"}
    write_json(root / "SOURCE_SNAPSHOT.json", snapshot)
    write_json(root / "SETTINGS.json", SETTINGS)
    results = []
    for family in FAMILIES:
        path, models, _ = retain_training(root, family, 901001, 90, digest(["development", SETTINGS]))
        for length in SETTINGS["confirm_lengths"]:
            results.append(retain_evaluation(path, models, family, 901001, length, 91,
                                             digest(["development", SETTINGS]), False))
    summary = dict(development_only=True, seed=901001, settings=SETTINGS, results=results,
                   wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu)
    write_json(root / "SUMMARY.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("pilot", "prepare", "confirm"))
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--protocol-commit")
    args = parser.parse_args()
    verify_upstream(args.source_root)
    sys.path.insert(0, str(Path(args.source_root).resolve()))
    root = Path(args.output).resolve()
    if args.mode == "prepare":
        if (not args.protocol_commit or len(args.protocol_commit) != 40
            or any(c not in "0123456789abcdef" for c in args.protocol_commit)):
            raise ValueError("exact published protocol commit is required")
        result = prepare(root, args.protocol_commit)
    elif args.mode == "confirm":
        result = confirm(root)
    else:
        result = pilot(root)
    print(canonical({"completed": args.mode, "output": str(root),
                     "wall_seconds": result["wall_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
