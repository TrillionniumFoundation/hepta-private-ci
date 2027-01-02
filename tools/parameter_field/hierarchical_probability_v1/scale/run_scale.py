"""Prepare a frozen 50,000-token input bundle, then run one declared experiment.

Usage, from any directory:
    python3 /absolute/path/to/scale/run_scale.py --prepare
    python3 /absolute/path/to/scale/run_scale.py --run

Only Python's standard library is required. The run imports the frozen source
snapshot, not the possibly changing parent working tree. Preparation performs no
production Budget operation; inputs and sources are sealed before measurement.
"""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import random
import resource
import shutil
import sys
import time
import traceback


SCALE = Path(__file__).resolve().parent
PACKAGE = SCALE.parent
CORE_FILES = ("__init__.py", "arithmetic.py", "model.py", "statistics.py",
              "solver.py", "interval_statistics.py")


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       default=lambda item: str(item) if isinstance(item, Fraction) else fail_type(item))
            + "\n").encode("utf-8")


def fail_type(value):
    raise TypeError("unsupported JSON value: " + type(value).__name__)


def write_json(path, value):
    payload = encoded(value)
    path.write_bytes(payload)
    return {"path": path.name, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def file_record(path):
    payload = path.read_bytes()
    return {"path": str(path.relative_to(SCALE)), "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest()}


def make_inputs():
    children, levels = [[]], [[0]]
    for _ in range(3):
        next_level = []
        for parent in levels[-1]:
            row = list(range(len(children), len(children) + 32))
            children[parent] = row
            children.extend([] for _ in row)
            next_level.extend(row)
        levels.append(next_level)
    for position, parent in enumerate(levels[3][:556]):
        size = 32 if position < 555 else 28
        row = list(range(len(children), len(children) + size))
        children[parent] = row
        children.extend([] for _ in row)
    tokens, token = [], 0
    for row in children:
        tokens.append(None if row else token)
        token += not row
    internal = [node for node, row in enumerate(children) if row]
    if (token, len(internal), len(children)) != (50000, 1613, 51613):
        raise AssertionError("declared construction dimensions")
    rows = [["1/32"] * 32 if len(children[node]) == 32
            else ["1/16"] * 4 + ["1/32"] * 24 for node in internal]
    tree_input = {"children": children,
                  "deltas": ["1/64" if row else None for row in children],
                  "tokens": tokens}
    model_input = {"rows": [rows, rows]}
    rng, samples = random.Random(20270102), []
    for _ in range(256):
        selected_token, weight, units = rng.randrange(50000), rng.randrange(1, 10), rng.randrange(257)
        samples.append([[str(Fraction(units, 256)), str(Fraction(256 - units, 256))],
                        selected_token, weight])
    return tree_input, model_input, {"rows": samples}


def prepare():
    if (SCALE / "frozen_manifest.json").exists() or (SCALE / "frozen_source").exists():
        raise RuntimeError("frozen preparation exists; refusing to overwrite it")
    protocol = json.loads((SCALE / "scale_profile.json").read_text())
    if protocol["protocol_id"] != "fixed-50000-token-2-component-256-sample-20270102-v1":
        raise RuntimeError("unexpected declared protocol")
    snapshot = SCALE / "frozen_source" / "hierarchical_probability_v1"
    snapshot.mkdir(parents=True)
    for name in CORE_FILES:
        shutil.copyfile(PACKAGE / name, snapshot / name)
    records = [file_record(SCALE / "scale_profile.json"), file_record(SCALE / "run_scale.py")]
    records.extend(file_record(snapshot / name) for name in CORE_FILES)
    for name, value in zip(("tree_input.json", "model_input.json", "samples_input.json"), make_inputs()):
        path = SCALE / name
        if path.exists():
            raise RuntimeError("refusing to overwrite an input")
        write_json(path, value)
        records.append(file_record(path))
    manifest = {"schema": "hepta.scale-frozen-inputs.v1", "prepared_at_utc": utc_now(),
                "production_budget_operations_performed": 0,
                "protocol_id": protocol["protocol_id"], "files": records,
                "dependencies": "Python >=3.10 standard library only; exact local Python version recorded at run."}
    write_json(SCALE / "frozen_manifest.json", manifest)
    print(json.dumps({"status": "prepared", "files": len(records),
                      "input_bytes": sum(row["bytes"] for row in records if row["path"].endswith("_input.json")),
                      "manifest": str(SCALE / "frozen_manifest.json")}))


def verify_bundle():
    manifest_path = SCALE / "frozen_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    for record in manifest["files"]:
        if file_record(SCALE / record["path"]) != record:
            raise RuntimeError("frozen file changed: " + record["path"])
    return manifest, file_record(manifest_path)


def process_memory():
    usage = resource.getrusage(resource.RUSAGE_SELF)
    factor = 1 if sys.platform == "darwin" else 1024
    result = {"peak_rss_bytes": usage.ru_maxrss * factor,
              "os_input_blocks": usage.ru_inblock, "os_output_blocks": usage.ru_oublock}
    proc = Path("/proc/self/status")
    if proc.exists():
        for line in proc.read_text().splitlines():
            if line.startswith(("VmRSS:", "VmHWM:")):
                key, amount, unit = line.split()
                result[key.rstrip(":") + "_bytes"] = int(amount) * (1024 if unit == "kB" else 1)
    return result


def summary_payload(summary):
    return {"parent": summary.parent, "dataset": summary.dataset, "indices": summary.indices,
            "precision": summary.precision, "lower": summary.lower, "upper": summary.upper,
            "producer": {"parent": summary.producer.parent, "dataset": summary.producer.dataset,
                         "indices": summary.producer.indices, "counts": summary.producer.counts,
                         "weight": summary.producer.weight}, "weight": summary.weight}


def run(output):
    manifest, manifest_record = verify_bundle()
    if output.exists():
        raise RuntimeError("run output already exists; refusing to overwrite results")
    output.mkdir(parents=True)
    sys.path.insert(0, str(SCALE / "frozen_source"))
    from hierarchical_probability_v1.arithmetic import Budget, Refusal
    from hierarchical_probability_v1.model import Tree, Model
    from hierarchical_probability_v1.statistics import Dataset
    from hierarchical_probability_v1.interval_statistics import interval_count_shard, interval_global_gap
    from hierarchical_probability_v1.solver import step, inner_gap
    import hierarchical_probability_v1.arithmetic as frozen_arithmetic
    if Path(frozen_arithmetic.__file__).resolve().parent != SCALE / "frozen_source" / "hierarchical_probability_v1":
        raise RuntimeError("a non-frozen package was already imported")
    protocol = json.loads((SCALE / "scale_profile.json").read_text())
    budget = Budget(limit=protocol["arithmetic"]["operation_limit"])
    records = {item["path"]: item for item in manifest["files"]}
    report = {"schema": "hepta.scale-reference-result.v1", "protocol_id": manifest["protocol_id"],
              "started_at_utc": utc_now(), "status": "running", "frozen_manifest": manifest_record,
              "environment": {"python": sys.version, "platform": platform.platform(),
                              "processor": platform.processor(), "execution": "single-process CPU reference",
                              "network_used_by_runner": False, "accelerator_used": False},
              "stages": [], "artifacts": [], "frozen_files": manifest["files"],
              "budget_resets": 0, "claims": protocol["scope"]}
    wall_start, cpu_start, memory_start = time.perf_counter_ns(), time.process_time_ns(), process_memory()

    def checkpoint():
        report["budget"] = budget.receipt()
        write_json(output / "checkpoint.json", report)

    def artifact(name, value):
        record = write_json(output / name, value)
        report["artifacts"].append(record)
        return record

    def measured(name, action, input_bytes):
        stage = {"name": name, "input_artifact_bytes": input_bytes,
                 "operation_count_before": budget.operations, "memory_before": process_memory()}
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            value = action()
            stage["status"] = "completed"
            return value
        except Exception as error:
            stage["status"] = "refused" if isinstance(error, Refusal) else "failed"
            stage["error_type"], stage["error"] = type(error).__name__, str(error)
            stage["traceback"] = traceback.format_exc()
            raise
        finally:
            stage["wall_ns"], stage["cpu_ns"] = time.perf_counter_ns() - wall, time.process_time_ns() - cpu
            stage["operation_count_after"] = budget.operations
            stage["arithmetic_operations"] = budget.operations - stage["operation_count_before"]
            stage["memory_after"] = process_memory()
            report["stages"].append(stage)
            checkpoint()

    def decode():
        raw_tree = json.loads((SCALE / "tree_input.json").read_text())
        raw_model = json.loads((SCALE / "model_input.json").read_text())
        raw_data = json.loads((SCALE / "samples_input.json").read_text())
        floors = tuple(Fraction(value) if value is not None else None for value in raw_tree["deltas"])
        rows = tuple(tuple(tuple(Fraction(value) for value in row) for row in component)
                     for component in raw_model["rows"])
        samples = tuple((tuple(Fraction(value) for value in gates), token, weight)
                        for gates, token, weight in raw_data["rows"])
        return raw_tree, floors, rows, samples

    try:
        sizes = {name: records[name]["bytes"] for name in ("tree_input.json", "model_input.json", "samples_input.json")}
        raw_tree, floors, rows, samples = measured("decode_frozen_inputs", decode, sum(sizes.values()))
        tree = measured("admit_full_tree", lambda: Tree.build(raw_tree["children"], floors,
                        raw_tree["tokens"], budget), sizes["tree_input.json"])
        model = measured("admit_full_model", lambda: Model.build(tree, rows, budget), sizes["model_input.json"])
        data = measured("admit_dataset", lambda: Dataset.build(model, samples, budget), sizes["samples_input.json"])
        dimension = {"tokens": len(tree.leaves), "total_nodes": len(tree.children), "internal_nodes": len(tree.internal),
                     "tree_depth": tree.depth, "components": len(model.rows),
                     "parameter_rows": sum(len(block) for block in model.rows),
                     "scalar_parameters": sum(len(row) for block in model.rows for row in block),
                     "free_simplex_coordinates": sum(len(row) - 1 for block in model.rows for row in block)}
        if dimension != {"tokens": 50000, "total_nodes": 51613, "internal_nodes": 1613,
                          "tree_depth": 4, "components": 2, "parameter_rows": 3226,
                          "scalar_parameters": 103224, "free_simplex_coordinates": 99998}:
            raise AssertionError("admitted dimensions differ from protocol")
        report["dimensions"] = dimension
        artifact("admission.json", {"dimensions": dimension, "tree": tree.identity, "model": model.identity,
                                    "dataset": data.identity, "samples": len(data.rows)})
        summary = measured("sparse_interval_counts", lambda: interval_count_shard(model, data,
                           tuple(range(len(data.rows))), 64, budget), sizes["samples_input.json"])
        count_record = artifact("counts.json", summary_payload(summary))

        def known_counts():
            expected = {}
            for gates, token, weight in data.rows:
                previous = expected.get(token, (Fraction(0), Fraction(0)))
                expected[token] = tuple(budget.add(old, budget.mul(weight, gate))
                                        for old, gate in zip(previous, gates))
            expected = tuple(sorted(expected.items()))
            if not summary.lower == summary.producer.counts == summary.upper == expected:
                raise AssertionError("identical-component responsibility oracle disagrees")
            return {"status": "exactly_equal", "independent_oracle": "raw weight times fixed gate",
                    "coordinates": sum(len(row) for _, row in expected), "raw_weight": summary.weight}

        check = measured("known_identical_component_count_check", known_counts,
                         sizes["samples_input.json"] + count_record["bytes"])
        artifact("count_check.json", check)
        gap = measured("bounded_sparse_global_gap", lambda: interval_global_gap(model, summary, budget),
                       count_record["bytes"])
        artifact("gap.json", gap)
        active = {node for token, _ in summary.producer.counts for node, _ in tree.token_path(token)}
        active_slots = sum(len(tree.children[node]) for node in active)
        report["sparsity"] = {"observed_tokens": len(summary.producer.counts),
                              "active_internal_nodes": len(active), "active_child_slots": active_slots,
                              "total_child_slots": sum(len(row) for row in tree.children),
                              "component_node_rows_per_endpoint_pass": len(model.rows) * len(active),
                              "endpoint_passes": 2,
                              "active_internal_fraction": str(Fraction(len(active), len(tree.internal))),
                              "observed_token_fraction": str(Fraction(len(summary.producer.counts), len(tree.leaves)))}
        if gap["active_internal_nodes"] != len(active) or gap["raw_count_l1_error"] != 0:
            raise AssertionError("gap activity or exact-grid error differs")
        candidate, receipt = measured("one_exact_proxy_step", lambda: step(model, summary.producer,
                                      Fraction(1, 2), Fraction(0), budget), count_record["bytes"])
        candidate_record = artifact("candidate.json", {"parent": model.identity, "candidate": candidate.identity,
                                    "tree": tree.identity, "rows": candidate.rows,
                                    "semantics": protocol["step"]["candidate_semantics"], "step_receipt": receipt})
        eta = measured("candidate_exact_proxy_gap_check", lambda: inner_gap(model, summary.producer,
                       candidate, Fraction(1, 2), Fraction(0), budget), candidate_record["bytes"] + count_record["bytes"])
        if eta != 0:
            raise AssertionError("exact candidate has nonzero proxy gap")
        artifact("candidate_proxy_check.json", {"raw_inner_gap": eta, "step_receipt": receipt,
                                                "saved_or_adopted": False})
        report["status"] = "completed_one_reference_step"
    except Exception as error:
        report["status"] = "refused" if isinstance(error, Refusal) else "failed"
        report["error_type"], report["error"] = type(error).__name__, str(error)
        report["traceback"] = traceback.format_exc()
        report["later_arithmetic_stages_skipped"] = True
    finally:
        report["finished_at_utc"] = utc_now()
        report["total_wall_ns"], report["total_cpu_ns"] = time.perf_counter_ns() - wall_start, time.process_time_ns() - cpu_start
        report["memory_start"], report["memory_end"] = memory_start, process_memory()
        report["budget"] = budget.receipt()
        report["input_artifact_bytes"] = sum(records[name]["bytes"] for name in records if name.endswith("_input.json"))
        report["output_payload_artifact_bytes"] = sum(record["bytes"] for record in report["artifacts"])
        report["source_bundle_unchanged"] = verify_bundle()[1] == manifest_record
        admission = [stage for stage in report["stages"] if stage["name"] in
                     ("admit_full_tree", "admit_full_model", "admit_dataset")]
        sparse = [stage for stage in report["stages"] if stage["name"] in
                  ("sparse_interval_counts", "bounded_sparse_global_gap")]
        report["cost_groups"] = {name: {"wall_ns": sum(stage["wall_ns"] for stage in stages),
                                       "cpu_ns": sum(stage["cpu_ns"] for stage in stages),
                                       "arithmetic_operations": sum(stage["arithmetic_operations"] for stage in stages)}
                                 for name, stages in (("full_admission", admission), ("sparse_counts_and_gap", sparse))}
        write_json(output / "result.json", report)
        checkpoint()
    print(json.dumps({"status": report["status"], "result": str(output / "result.json"),
                      "arithmetic_operations": budget.operations, "total_wall_ns": report["total_wall_ns"],
                      "peak_rss_bytes": report["memory_end"]["peak_rss_bytes"]}))
    return 0 if report["status"] == "completed_one_reference_step" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--run", action="store_true")
    parser.add_argument("--output", type=Path, default=SCALE / "run_0001")
    args = parser.parse_args()
    if args.prepare:
        prepare()
        return 0
    return run(args.output.resolve())


if __name__ == "__main__":
    raise SystemExit(main())
