"""Paired development, artifact freeze, and fresh held-out intervention study."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from task import (FAMILIES, SETTINGS, array_digest, canonical, episodes,
                  verify_upstream, write_json)


SEEDS = (37003, 37013, 37019, 37021, 37039, 37049, 37057, 37061,
         37087, 37097, 37117, 37123)
CONTRASTS = (("masked", "raw"), ("event", "raw"), ("event", "masked"))
PHASES = dict(training=301, confirmation=302, development_training=90, development_evaluation=91)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def protocol():
    path = HERE / "PROTOCOL_MANIFEST.json"
    manifest = json.loads(path.read_text())
    for name, checksum in manifest["files"].items():
        if sha(HERE / name) != checksum:
            raise ValueError("followup source/protocol changed: " + name)
    if (manifest["settings"] != SETTINGS or manifest["seeds"] != list(SEEDS)
        or manifest["phases"] != PHASES):
        raise ValueError("runtime differs from frozen followup")
    return manifest, sha(path)


def fit(root, family, seed, phase, profile):
    from intervention import save_fit, train_pair
    path = root / (family + "-" + str(seed))
    path.mkdir()
    data = episodes(seed, family, phase, SETTINGS["train_rows"], SETTINGS["train_length"])
    with (path / "TRAINING.npz").open("xb") as stream:
        np.savez_compressed(stream, **data)
    models, record = train_pair(data, seed, profile)
    artifacts = save_fit(path, models)
    record.update(family=family, seed=seed, phase=phase, data_sha256=array_digest(data),
                  data_file_sha256=sha(path / "TRAINING.npz"))
    write_json(path / "TRAINING.json", record)
    print(canonical(dict(stage="trained", family=family, seed=seed,
                         wall_seconds=record["wall_seconds"])), flush=True)
    return path, models, artifacts


def assess(path, models, family, seed, length, phase, profile, formal):
    from intervention import evaluate_pair
    wall, cpu = time.perf_counter(), time.process_time()
    rows = SETTINGS["confirm_rows"] if formal else 512
    data = episodes(seed, family, phase, rows, length)
    report, raw = evaluate_pair(models, data)
    multiplicity = len(FAMILIES) * len(SEEDS) * len(SETTINGS["confirm_lengths"]) * 5
    paired_radius = math.sqrt(2*math.log(multiplicity/.05)/rows) if formal else None
    accuracy_radius = math.sqrt(math.log(multiplicity/.05)/(2*rows)) if formal else None
    comparisons, absolute = {}, {}
    for candidate, baseline in CONTRASTS:
        gap = float(np.mean((raw["action_" + candidate] == data["optimal_action"]).astype(float)
                            - (raw["action_" + baseline] == data["optimal_action"]).astype(float)))
        comparisons[candidate + "-" + baseline] = dict(gap=gap, radius=paired_radius,
            lower_bound=gap-paired_radius if formal else None,
            exceeds_practical_margin=(gap-paired_radius > .05) if formal else None)
    for mode in ("masked", "event"):
        accuracy = report["arms"][mode]["accuracy"]
        absolute[mode] = dict(radius=accuracy_radius,
            lower_bound=accuracy-accuracy_radius if formal else None,
            exceeds_accuracy_floor=(accuracy-accuracy_radius > .90) if formal else None)
    filename = ("confirmation_" if formal else "development_") + str(length)
    raw_path = path / (filename + ".npz")
    with raw_path.open("xb") as stream:
        np.savez_compressed(stream, **data, **raw)
    report.update(family=family, seed=seed, length=length, phase=phase, rows=rows,
        protocol_sha256=profile, comparisons=comparisons, accuracy_bounds=absolute,
        formal_confirmation=formal, raw_file=raw_path.name, raw_sha256=sha(raw_path),
        encoded_lengths=dict(raw=length, masked=length, event=SETTINGS["train_length"]),
        wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
    write_json(path / (filename + ".json"), report)
    print(canonical(dict(stage="confirmed" if formal else "development", family=family,
        seed=seed, length=length, accuracies={mode: report["arms"][mode]["accuracy"]
        for mode in ("raw", "masked", "event")}, hidden_mode_nll=report["calibration"])), flush=True)
    return report


def prepare(root, published_commit):
    manifest, checksum = protocol()
    root.mkdir()
    wall, cpu = time.perf_counter(), time.process_time()
    write_json(root / "PROTOCOL_MANIFEST.json", manifest)
    conditions = []
    for family in FAMILIES:
        for seed in SEEDS:
            path, _, artifacts = fit(root, family, seed, PHASES["training"], checksum)
            conditions.append(dict(condition=path.name, family=family, seed=seed, artifacts=artifacts))
    record = dict(protocol_commit=published_commit, protocol_sha256=checksum,
        conditions=conditions, confirmation_generated=False,
        files={str(path.relative_to(root)): sha(path) for path in sorted(root.rglob("*")) if path.is_file()},
        wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
        python=platform.python_version(), numpy=np.__version__)
    write_json(root / "MODELS_FROZEN.json", record)
    return record


def confirm(root):
    from intervention import load_fit
    _, checksum = protocol()
    frozen = json.loads((root / "MODELS_FROZEN.json").read_text())
    expected = [(family, seed) for family in FAMILIES for seed in SEEDS]
    if (frozen["protocol_sha256"] != checksum or frozen["confirmation_generated"]
        or [(item["family"], item["seed"]) for item in frozen["conditions"]] != expected):
        raise ValueError("unexpected training freeze")
    for name, value in frozen["files"].items():
        if sha(root / name) != value:
            raise ValueError("frozen training artifact changed: " + name)
    wall, cpu = time.perf_counter(), time.process_time()
    results = []
    for item in frozen["conditions"]:
        path = root / item["condition"]
        models = load_fit(path)
        for length in SETTINGS["confirm_lengths"]:
            saved = path / ("confirmation_" + str(length) + ".json")
            if saved.exists():
                report = json.loads(saved.read_text())
                if (report["protocol_sha256"] != checksum or report["family"] != item["family"]
                    or report["seed"] != item["seed"] or report["length"] != length
                    or report["phase"] != PHASES["confirmation"]
                    or report["raw_sha256"] != sha(path / report["raw_file"])):
                    raise ValueError("retained confirmation changed")
            else:
                report = assess(path, models, item["family"], item["seed"], length,
                                PHASES["confirmation"], checksum, True)
            results.append(report)
    for name, value in frozen["files"].items():
        if sha(root / name) != value:
            raise ValueError("confirmation altered frozen models")
    groups = {}
    for family in FAMILIES:
        for length in SETTINGS["confirm_lengths"]:
            selected = [r for r in results if r["family"] == family and r["length"] == length]
            groups[family + ":" + str(length)] = dict(rows=sum(r["rows"] for r in selected),
                accuracies={mode: float(np.mean([r["arms"][mode]["accuracy"] for r in selected]))
                            for mode in selected[0]["arms"]},
                calibration={mode: {metric: float(np.mean([r["calibration"][mode][metric] for r in selected]))
                                    for metric in ("nll", "brier", "mean_confidence")}
                             for mode in selected[0]["calibration"]},
                practical_gain_passes={key: sum(r["comparisons"][key]["exceeds_practical_margin"] for r in selected)
                                       for key in selected[0]["comparisons"]},
                absolute_floor_passes={mode: sum(r["accuracy_bounds"][mode]["exceeds_accuracy_floor"] for r in selected)
                                       for mode in ("masked", "event")})
    qualification = {}
    for mode in ("masked", "event"):
        observable = [r for r in results if r["family"] in ("constant_mode", "observed_switch")]
        hidden = [r for r in results if r["family"] == "hidden_mode"]
        qualification[mode] = dict(
            all_observable_accuracy_floors=all(r["accuracy_bounds"][mode]["exceeds_accuracy_floor"] for r in observable),
            hidden_mode_all_nll_below_point75=all(r["calibration"][mode]["nll"] <= .75 for r in hidden),
            flat_exact=all(r["mechanism_checks"]["flat_probability_difference"][mode] == 0 for r in results),
            action_order_invariant=all(r["mechanism_checks"]["order_mismatches"][mode] == 0 for r in results),
            nuisance_invariant=all(r["mechanism_checks"]["nuisance"][mode]["max_probability_difference"] == 0 for r in results))
        if mode == "event":
            qualification[mode]["idle_invariant"] = all(r["mechanism_checks"]["event_idle_extension_probability_difference"] == 0 for r in results)
        qualification[mode]["finite_panel_qualified"] = all(qualification[mode].values())
    record = dict(protocol_commit=frozen["protocol_commit"], protocol_sha256=checksum,
        models_frozen_sha256=sha(root / "MODELS_FROZEN.json"), fitted_conditions=len(expected),
        initialization_seeds=len(SEEDS), synthetic_task_classes=len(FAMILIES), evaluations=len(results),
        heldout_rows=sum(r["rows"] for r in results), groups=groups, qualification=qualification,
        wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
        scope="supplied representation priors on one synthetic simulator; no adoption, architecture superiority, or RSI")
    write_json(root / "SUMMARY.json", record)
    return record


def pilot(root):
    root.mkdir()
    wall, cpu = time.perf_counter(), time.process_time()
    snapshot = {path.name: path.read_text() for path in HERE.iterdir() if path.suffix in (".py", ".md")}
    write_json(root / "SOURCE_SNAPSHOT.json", snapshot)
    write_json(root / "SETTINGS.json", dict(settings=SETTINGS, phases=PHASES, development_seed=901001))
    profile = hashlib.sha256(canonical(snapshot).encode()).hexdigest()
    reports = []
    for family in FAMILIES:
        path, models, _ = fit(root, family, 901001, PHASES["development_training"], profile)
        for length in SETTINGS["confirm_lengths"]:
            reports.append(assess(path, models, family, 901001, length,
                                 PHASES["development_evaluation"], profile, False))
    record = dict(development_only=True, reused_previously_seen_development_episodes=True,
                  reports=reports, wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu)
    write_json(root / "SUMMARY.json", record)
    return record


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
            or any(char not in "0123456789abcdef" for char in args.protocol_commit)):
            raise ValueError("published followup commit is required")
        result = prepare(root, args.protocol_commit)
    elif args.mode == "confirm":
        result = confirm(root)
    else:
        result = pilot(root)
    print(canonical(dict(completed=args.mode, output=str(root), wall_seconds=result["wall_seconds"])), flush=True)


if __name__ == "__main__":
    main()
