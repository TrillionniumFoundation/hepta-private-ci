"""Audit sealed fresh arrays only; no generator, network, fit or SVD execution.

Uses the separately written, SHA-pinned stored-fit audit helpers for original
FP32 design/prediction arithmetic. Does not import the experimental simulator.
"""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import resource
import time
import traceback

import numpy as np

SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
SUFFIX = (201, 203, 209, 311, 317, 323)
FAMILIES = ("frozen", "program16_11")
POLICIES = ("dense", "periodic8", "rise1")
LAWS = ("wide", "late")
VIEWS = ("Z", "H", "U", "T")
BASES = ("affine", "affine_rff64")
KEYS = ("seed", "family", "law", "policy", "view", "basis")
HELPER_SHA256 = "8c9feead28d61836c39fc5fcbba56fa7d8f3ba700630d8900e443ea62ba9f498"
FIT_SEAL = "8b403bf9d62bf8dc7186c587a47ee0727970c9fb0cd1b5ce52221b31ac787f1e"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seal(folder, expected):
    if sha(folder / "CANDIDATES.json") != expected:
        raise AssertionError("seal differs: " + str(folder))
    closure = json.loads((folder / "CANDIDATES.json").read_text())
    members = {p.name for p in folder.iterdir() if p.is_file() and p.name != "CANDIDATES.json"}
    if set(closure) != members:
        raise AssertionError("sealed member set differs")
    for name, digest in closure.items():
        if Path(name).name != name or sha(folder / name) != digest:
            raise AssertionError("sealed bytes differ: " + name)
    return len(closure)


def load_helper(path):
    if sha(path) != HELPER_SHA256:
        raise AssertionError("independent helper source differs")
    spec = importlib.util.spec_from_file_location("sealed_independent_fit_helpers", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def group_values(rows):
    return {name: float(np.mean([r["prediction_metrics"][name] for r in rows]))
            for name in ("mse", "a_mse", "b_mse")}


def main():
    parser = argparse.ArgumentParser()
    for name in ("fit", "fresh", "helper", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--fresh-seal", required=True)
    parser.add_argument("--fit-commit", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    report = {"schema": "hepta.receiver-stored-fresh-audit.v1", "status": "failed",
              "fit_seal": FIT_SEAL, "fresh_seal": args.fresh_seal,
              "fit_commit": args.fit_commit, "new_fits": 0, "new_svds": 0,
              "network_forwards": 0, "fresh_used_for_selection": False,
              "checks": [], "groups": [], "descriptive_pairs": []}
    try:
        if np.__version__ != "2.3.5" or not re.fullmatch("[0-9a-f]{40}", args.fit_commit):
            raise AssertionError("pinned NumPy or published fit identity differs")
        A = load_helper(args.helper)
        report["fit_closure_members"] = seal(args.fit, FIT_SEAL)
        report["fresh_closure_members"] = seal(args.fresh, args.fresh_seal)
        fit = json.loads((args.fit / "FIT.json").read_text())
        fresh = json.loads((args.fresh / "EVALUATION.json").read_text())
        source = json.loads((args.fresh / "SOURCE.json").read_text())
        execution = json.loads((args.fresh / "EXECUTION.json").read_text())
        if (not fit["complete"] or not fresh["complete"] or fresh["fits"] != 0
                or fresh["fresh_used_for_selection"] or fresh["fit_commit"] != args.fit_commit
                or fresh["fit_manifest_sha256"] != FIT_SEAL
                or source["source_commit"] != "35d9496f8ac5bf6a92db458d7eed7f0263a19159"
                or source["phase"] != "evaluate" or execution["status"] != "complete"
                or source["files"] != json.loads((args.fit / "SOURCE.json").read_text())["files"]):
            raise AssertionError("incomplete or differently bound evaluation")
        expected_counts = dict(instrumented_forward32=72, canonical_forward32=0,
                               transcript_replay32=72, drive_replay32=72,
                               instrumented_episodes=73728, canonical_episodes=0,
                               transcript_replay_episodes=73728, drive_replay_episodes=73728,
                               svd_decompositions=0, candidate_heads=0, candidate_predictions=576)
        if fresh["counts"] != expected_counts or execution["counts"] != expected_counts:
            raise AssertionError("fresh costs or no-fit boundary differs")
        if fresh["unique_fresh_episodes"] != 12288:
            raise AssertionError("independent task count differs")
        choices = {tuple(r[k] for k in KEYS): r for r in fit["selected"]}
        rows = {tuple(r[k] for k in KEYS): r for r in fresh["rows"]}
        expected_keys = {(s, f, l, p, v, b) for s in SEEDS for f in FAMILIES
                         for l in LAWS for p in POLICIES for v in VIEWS for b in BASES}
        if (set(rows) != expected_keys or set(choices) != expected_keys
                or len(fresh["rows"]) != 576 or len(fit["selected"]) != 576):
            raise AssertionError("missing/duplicate fixed comparison row")
        cache, task_cache = {}, {}
        for key in sorted(rows):
            s, f, l, p, v, b = key
            row, choice = rows[key], choices[key]
            if any(row[k] != value for k, value in choice.items()):
                raise AssertionError("fresh row changed frozen selection")
            fresh_seed = (437000 if l == "wide" else 467000) + SUFFIX[SEEDS.index(s)]
            if row["fresh_seed"] != fresh_seed:
                raise AssertionError("fresh task identity differs")
            if (s, l) not in task_cache:
                task_cache[s, l] = A.arrays(args.fresh / f"{s}_{l}_fresh_task.npz")
            task = task_cache[s, l]
            if len(task["y"]) != 1024 or task["y"].dtype != np.float64:
                raise AssertionError("wrong original target dimensions or type")
            prefix = f"{s}_{f}_{l}_{p}"
            if prefix not in cache:
                record = A.arrays(args.fresh / (prefix + "_fresh_receiver.npz"))
                local = A.arrays(args.fresh / (prefix + "_fresh_local.npz"))
                q = record["local_query32"]
                if (record["payload32"].shape != (1024, 40, 2, 3)
                        or record["payload32"].dtype != np.float32
                        or record["received"].shape != (1024, 40, 2)
                        or record["received"].dtype != np.bool_
                        or q.shape != (1024, 40) or q.dtype != np.float32
                        or not A.exact(q, task["x"][:, :, 4])
                        or not A.exact(q[:, -1], task["query"])
                        or np.any(q[:, :30] != 0)
                        or np.any(q[:, 30:] != q[:, -1, None])
                        or any(np.count_nonzero(task["query"] == sign) != 512 for sign in (-1, 1))):
                    raise AssertionError("receiver/local query contract differs")
                if not np.array_equal(local["packets"], record["received"].sum(axis=(1, 2))):
                    raise AssertionError("packet accounting differs from actual receipt mask")
                values = {name: A.stored_view(args.fresh, prefix, "fresh", name) for name in VIEWS}
                cache[prefix] = (values, local["packets"])
            values, packets = cache[prefix]
            value, _, guard = values[v]
            if row["trace"] != prefix + "_fresh" or guard["prefix"] != row["trace"]:
                raise AssertionError("trace linkage differs")
            if row["packets_mean"] != float(packets.mean()) or row["packets_max"] != int(packets.max()):
                raise AssertionError("reported packet summary differs")
            head_file = args.fit / choice["artifact"]
            if sha(head_file) != choice["sha256"]:
                raise AssertionError("head bytes changed")
            head = A.arrays(head_file)
            basis = A.arrays(args.fit / f"basis_{v}_{b}.npz")
            design = A.make_design(value, task["query"], head["center32"], head["scale32"],
                                   basis["projection64"], basis["phase64"])
            prediction = np.empty(1024, dtype=np.float32)
            index = choice["lambda_index"]
            if index not in (0, 1, 2):
                raise AssertionError("undeclared selected lambda")
            for group, sign in enumerate((-1, 1)):
                take = task["query"] == sign
                prediction[take] = design[take] @ head["weights32"][index, group]
            link = row["prediction_artifact"]
            saved_path = args.fresh / link["artifact"]
            if sha(saved_path) != link["sha256"] or saved_path.stat().st_size != link["bytes"]:
                raise AssertionError("prediction artifact link differs")
            saved = A.arrays(saved_path)
            if (not A.exact(saved["prediction32"], prediction)
                    or not A.exact(saved["target64"], task["y"])
                    or not A.exact(saved["query32"], task["query"])):
                raise AssertionError("stored prediction/target/query differs")
            metrics = A.scores(prediction, task["y"], task["query"])
            zero = A.scores(np.zeros(1024), task["y"], task["query"])
            if metrics != row["prediction_metrics"] or zero != row["zero_reference"]:
                raise AssertionError("fresh metric or zero-reference arithmetic differs")
            report["checks"].append({**dict(zip(KEYS, key)), "bitwise_prediction": True,
                                     "frozen_selection_equal": True, "metrics_equal": True,
                                     "zero_reference_equal": True, "prediction_metrics": metrics})
        grouped = defaultdict(list)
        for row in rows.values():
            grouped[tuple(row[k] for k in KEYS[1:])].append(row)
        for key, values in sorted(grouped.items()):
            if sorted(r["seed"] for r in values) != sorted(SEEDS):
                raise AssertionError("group does not contain all six templates")
            failing = [r["seed"] for r in values
                       if r["prediction_metrics"]["a_mse"] > .05 or r["prediction_metrics"]["b_mse"] > .05]
            report["groups"].append({**dict(zip(KEYS[1:], key)), "seeds": list(SEEDS),
                                     "mean_metrics": group_values(values),
                                     "absolute_quality_all_six": not failing, "failing_seeds": failing})
        comparisons = [("Z", "affine", "H", "affine"), ("H", "affine", "U", "affine"),
                       ("U", "affine", "T", "affine")]
        comparisons += [(v, "affine", v, "affine_rff64") for v in VIEWS]
        for s in SEEDS:
            for f in FAMILIES:
                for l in LAWS:
                    for p in POLICIES:
                        for old_v, old_b, new_v, new_b in comparisons:
                            old = rows[s, f, l, p, old_v, old_b]["prediction_metrics"]
                            new = rows[s, f, l, p, new_v, new_b]["prediction_metrics"]
                            report["descriptive_pairs"].append({
                                "seed": s, "family": f, "law": l, "policy": p,
                                "reference": [old_v, old_b], "comparison": [new_v, new_b],
                                "delta_comparison_minus_reference": {k: new[k] - old[k] for k in old}})
        if len(cache) != 72 or len(task_cache) != 12 or len(report["groups"]) != 96 or len(report["descriptive_pairs"]) != 504:
            raise AssertionError("audit cardinality differs")
        seal(args.fit, FIT_SEAL)
        seal(args.fresh, args.fresh_seal)
        report.update(status="complete", bitwise_prediction_checks=576, metric_checks=576,
                      zero_reference_checks=576, fixed_choice_checks=576,
                      stored_replay_guards_checked=72, stored_replay_boolean_checks=504,
                      physical_cases=72, unique_task_files=12, unique_fresh_episodes=12288,
                      replay_note="Checks retained guard booleans and linked bytes; performs no new network replay.",
                      interpretation="All fixed comparisons retained; quality failure does not prove an information lower bound.")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
                      max_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        (args.output / "AUDIT.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        print(json.dumps({k: v for k, v in report.items()
                          if k not in ("checks", "groups", "descriptive_pairs")}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
