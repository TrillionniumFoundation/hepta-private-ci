"""Serial Latin-square workers; immutable qualification and original tool receipts."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import traceback

from common import CONFIGS, COUNT, HERE, PLAN, SEEDS, WARMUP, identity, read_json, read_plan, require, write_json
from environment import load_observation
from identity import verify
from outer import (FORMAL_OPTIONS, PUBLICATION_OPTIONS, QUALIFICATION_OPTIONS, manifest_gate,
                   options, owned_stage, publication_gate)

sys.dont_write_bytecode = True


def tool_object(raw):
    require(raw.get("isError") is not True, "Original tool call was not an error")
    text = [item["text"] for item in raw["content"] if item["type"] == "text"]
    require(len(text) == 1, "One complete original tool JSON text block")
    value = json.loads(text[0])
    require(isinstance(value, dict), "Original tool object")
    return value


def terminal_gate(raw, successful):
    value = tool_object(raw)
    require(value["output_complete"] is True and value["output_durable"] is True
            and value["terminal_publication_confirmed"] is True and type(value["exit_code"]) is int
            and isinstance(value["job_id"], str) and value["job_id"], "Authoritative durable terminal, not a running status")
    if successful:
        require(value["state"] == "succeeded" and value["exit_code"] == 0
                and value["timed_out"] is False and value["cancelled"] is False, "Actual successful external terminal")
    else:
        require(value["state"] in ("succeeded", "failed", "cancelled", "timed_out"), "Previous workload is terminal")
    return value


def qualification_gate(args):
    root, receipt_path = Path(args.qualification).resolve(), Path(args.qualification_terminal)
    manifest = manifest_gate(root, args.qualification_manifest_sha256)
    receipt_identity = identity(receipt_path)
    require(receipt_identity["sha256"] == args.qualification_terminal_sha256, "Immutable completed-job receipt")
    receipt, outer = read_json(receipt_path), read_json(root / "RESULT.json")
    require(receipt["schema"] == "hepta.raw96.wholepath.completed-job.v1"
            and receipt["outer_root"] == str(root) and receipt["outer_manifest"] == manifest
            and receipt["outer_result"] == identity(root / "RESULT.json"), "Receipt binds this exact closed output")
    terminal = terminal_gate(receipt["actual_tool_terminal"], True)
    start, logs = tool_object(receipt["actual_tool_start"]), tool_object(receipt["actual_tool_read"])
    require(start["job"]["id"] == terminal["job_id"] == logs["job_id"] == receipt["job_id"]
            and start["job"]["host"] == "rog" and start["reused"] is False and start["launch"]["ok"] is True,
            "Same unique ROG launch, terminal and complete log read")
    arguments = start["job"]["args"]
    require(isinstance(arguments, list) and all(isinstance(x, str) for x in arguments), "Original launch arguments")
    launch_text = "\n".join(arguments)
    require(all(token in launch_text for token in (str(root), args.publication, args.freeze_sha256, "outer.py", "--phase", "qualification")),
            "Original direct launch carries the exact output/publication/freeze/qualification arguments")
    for name in ("stdout", "stderr"):
        log = logs[name]
        raw = bytes.fromhex(log["bytes_hex"])
        require(log["eof"] is True and log["offset"] == 0 and log["next_offset"] == log["size"] == len(raw)
                and raw.decode("utf-8") == log["text"], "Complete original log bytes from offset zero")
    last = json.loads(logs["stdout"]["text"].strip().splitlines()[-1])
    require(last == {key: outer[key] for key in ("passed", "exit_code", "output_complete", "elapsed_seconds")},
            "Original outer stdout agrees with this immutable result")
    cleanup = outer["descendant_cleanup"]
    require(outer["schema"] == "hepta.raw96.wholepath.owned-stage.v1" and outer["kind"] == "qualification"
            and outer["source_role"] == "qualification" and outer["passed"] is True and outer["exit_code"] == 0
            and outer["output_complete"] is True and outer["timed_out"] is False and outer["wait_confirmed"] is True
            and outer["actual_popen_wait_return"] == outer["kernel_expected_returncode"] == 0
            and cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == []
            and outer["journal_errors"] == [] and outer["journal_close_confirmed"] is True
            and outer["source_publication"] == args.publication and outer["source_freeze_sha256"] == args.freeze_sha256,
            "Entire successful actual-wait qualification and ownership scope")
    require(identity(HERE / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256, "Same scientific source freeze")
    frozen = read_json(HERE / "SOURCE_FREEZE.json")["identities"]
    qualified = {key: value for key, value in frozen.items() if key != "asset/inputs.npz"}
    inner = read_json(root / "inner/RESULT.json")
    require(outer["identity_before"] == outer["identity_after"] == inner["identity_before"] == inner["identity_after"] == qualified
            and inner["schema"] == "hepta.raw96.wholepath.qualification.v1"
            and inner["source_freeze_sha256"] == args.freeze_sha256 and inner["source_role"] == "qualification"
            and inner["passed"] is True and inner["exit_code"] == 0 and inner["external_inputs_read"] is False
            and inner["targets_read"] is False and inner["model_training"] is False, "Exact qualification role and successful child")
    expected = dict(vector_cases=240, abi_cases=18, strict_cases=42, remaining_decisions=6,
        fixed_component_native_calls=261, native_component_macs=53568, numpy_component_macs=53568,
        remaining_f64_macs=1728, menu_cases=100, admission_refusals=15,
        real_paths=30, route_override_paths=30, reference_paths=42)
    require(all(inner["counts"][key] == value for key, value in expected.items())
            and inner["observed_model_paths"] == 102
            and inner["observed_total_native_calls"] == 261 + inner["counts"]["real_path_native_calls"]
            and outer["child_manifest"] == identity(root / "inner/MANIFEST.json")
            and outer["child_result"] == identity(root / "inner/RESULT.json"), "Exact finite qualification and artifact binding")
    return dict(manifest=manifest, result=identity(root / "RESULT.json"), receipt=receipt_identity,
                actual_job_id=terminal["job_id"], fixed_counts=expected, qualified_identity_count=len(qualified))


def load_gate(args, fresh):
    path = Path(args.load_attestation)
    observed = identity(path)
    require(observed["sha256"] == args.load_attestation_sha256, "Fixed parent workload-coordination receipt")
    value = read_json(path)
    require(value["schema"] == "hepta.raw96.wholepath.load-attestation.v1" and value["host"] == "rog"
            and value["known_this_task_training_or_benchmarks_running"] is False
            and value["global_concurrency_absence_claimed"] is False and value["known_terminal_evidence"],
            "Explicit bounded concurrency scope, not an unproved idle-host claim")
    issued = datetime.fromisoformat(value["issued_utc"])
    require(issued.utcoffset() is not None, "Timezone-aware issuance")
    if fresh:
        require(0 <= (datetime.now(timezone.utc) - issued).total_seconds() <= 900, "Fresh coordination before this formal run")
    evidence = []
    for entry in value["known_terminal_evidence"]:
        file = Path(entry["path"])
        actual = identity(file)
        require(actual["sha256"] == entry["sha256"], "Retained terminal receipt bytes")
        terminal = terminal_gate(read_json(file), False)
        require(terminal["job_id"] == entry["job_id"], "Named previous task has an authoritative terminal")
        evidence.append(dict(identity=actual, job_id=terminal["job_id"], state=terminal["state"], exit_code=terminal["exit_code"]))
    require(len({x["job_id"] for x in evidence}) == len(evidence), "No duplicate workload evidence")
    return dict(receipt=observed, terminal_evidence=evidence, global_concurrency_absence_claimed=False)


def run(args, output, record):
    from compare import compare_group
    plan = read_plan(args.plan)
    record["identity_before"] = verify(plan, args.freeze_sha256, "full")
    record["publication_binding"] = publication_gate(args)
    record["qualification_gate"] = qualification_gate(args)
    record["load_attestation"] = load_gate(args, True)
    record["load_before"] = load_observation()
    previous, counts, per_config, pair_counts = {}, Counter(), {name: Counter() for name in CONFIGS}, Counter()
    record["workers"], record["groups"] = [], []
    record.update(actual_counts=counts, comparison_counts=pair_counts, formal_totals=per_config, reference_entries=0)
    for round_index in range(PLAN["rounds"]):
        for seed_index, seed in enumerate(SEEDS):
            roots = {}
            for position in range(len(CONFIGS)):
                config = CONFIGS[(position + round_index + seed_index) % len(CONFIGS)]
                name = f"round_{round_index}_seed_{seed}_position_{position}_{config}"
                stage = output / "workers" / name
                item = dict(round=round_index, seed=seed, position=position, config=config, output=str(stage),
                            load_before=load_observation(), status="attempting_owned_stage")
                record["workers"].append(item)
                record["attempted_worker_stages"] = len(record["workers"])
                command = [plan["python"], "-B", str(HERE / "timing_worker.py"),
                    *options(args, ("plan", "freeze-sha256", "publication", *QUALIFICATION_OPTIONS)),
                    "--output", str(stage / "inner"), "--seed", str(seed), "--round", str(round_index), "--config", config]
                owned = owned_stage(args, stage, "worker", command, PLAN["worker_wait_seconds"])
                item.update(status="owned_stage_returned", owned_exit_code=owned["exit_code"],
                    owned_output_complete=owned["output_complete"],
                    owned_manifest=identity(stage / "MANIFEST.json"), load_after=load_observation())
                require(owned["passed"] is True and owned["output_complete"] is True, "First failed stage stops all future workers")
                row = read_json(stage / "inner/RESULT.json")
                require(row["passed"] is True and row["seed"] == seed and row["round"] == round_index
                        and row["config"] == config and row["formal_paths"] == COUNT
                        and row["warmup_paths"] == WARMUP and row["returned_paths"] == COUNT + WARMUP,
                        "Complete fresh worker, without sampling fewer inputs")
                for observed in (row["environment_before"], row["environment_after"]):
                    contract = {key: observed[key] for key in ("python", "numpy", "machine", "cpu_model", "byteorder",
                        "thread_environment", "fegetround", "openblas_identity", "openblas_threads")}
                    contract["affinity"] = observed["load"]["affinity"]
                    contract["cgroup_limits"] = {key: observed["load"]["own_cgroup"].get(key) for key in ("cpu.max", "memory.max")}
                    record.setdefault("observed_environment_contract", contract)
                    require(contract == record["observed_environment_contract"], "Same observed environment/affinity/limits across every worker")
                item["observations"] = {key: row[key] for key in ("first_request", "phases_ns",
                    "process_scope_peak_rss_kib", "elapsed_seconds", "process_cpu_seconds", "actual_formal_macs",
                    "actual_formal_calls", "natural_routes", "natural_decision_modes", "nested_components_ns",
                    "formal_window_wall_ns", "formal_window_cpu_ns")}
                counts.update(completed_workers=1, formal_paths=row["formal_paths"], warmup_paths=row["warmup_paths"],
                              returned_paths=row["returned_paths"], trace_rows=row["trace_rows"])
                roots[config] = stage
            group_path = output / "comparisons" / f"round_{round_index}_seed_{seed}"
            group = compare_group(roots, seed, round_index, previous, group_path)
            record["groups"].append(dict(seed=seed, round=round_index, manifest=identity(group_path / "MANIFEST.json"),
                result=identity(group_path / "RESULT.json"), passed=group["passed"],
                primary_aggregate_ratios=group.get("primary_aggregate_ratios"),
                secondary_behavior_differences=group["secondary_behavior_differences"]))
            pair_counts.update(group["counts"])
            record["reference_entries"] = len(previous)
            require(group["passed"] is True, "First primary or repeatability failure stops future groups; all existing rows retained")
            counts["completed_groups"] += 1
            for config in CONFIGS:
                per_config[config].update(group["formal_sums"][config])
    expected = dict(completed_workers=75, formal_paths=286725, warmup_paths=2400,
                    returned_paths=289125, trace_rows=578250, completed_groups=15)
    require(dict(counts) == expected and len(previous) == 57345
            and pair_counts["formal_primary_pairs"] == 57345 and pair_counts["warmup_primary_pairs"] == 480
            and pair_counts["repeated_path_comparisons"] == 231780
            and pair_counts["primary_mismatches"] == pair_counts["repeatability_mismatches"] == 0,
            "Complete predeclared run, all primary pairs and repeated request records")
    a, b = per_config["guarded_NumPy"], per_config["guarded_HIA_fused"]
    record.update(actual_counts=dict(counts), comparison_counts=dict(pair_counts), reference_entries=len(previous),
        formal_totals={key: dict(value) for key, value in per_config.items()},
        primary_pooled_ratios=dict(numpy_over_hia_wall=a["wall_ns"] / b["wall_ns"],
            numpy_over_hia_cpu=a["cpu_ns"] / b["cpu_ns"], hia_wall_change_percent=100 * (b["wall_ns"] / a["wall_ns"] - 1)))
    record["identity_after"] = verify(plan, args.freeze_sha256, "full")
    require(record["identity_before"] == record["identity_after"]
            and qualification_gate(args) == record["qualification_gate"]
            and publication_gate(args) == record["publication_binding"]
            and load_gate(args, False) == record["load_attestation"], "Formal run source, qualifier and coordination unchanged")
    record["load_after"] = load_observation()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*PUBLICATION_OPTIONS, *FORMAL_OPTIONS, "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started, code = time.monotonic(), 1
    record = dict(schema="hepta.raw96.wholepath.timing-driver.v1", source_freeze_sha256=args.freeze_sha256,
        source_publication=args.publication, planned=PLAN, automatic_retry=False, parameter_updates=0,
        targets_read=False, independent_new_samples=False, all_observed_rounds_retained=True,
        uninstrumented_production_latency_claimed=False)
    try:
        run(args, output, record)
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
        try:
            record["failure_identity_after"] = verify(read_plan(args.plan), args.freeze_sha256, "full")
            record["failure_qualification_gate_after"] = qualification_gate(args)
            record["failure_load_after"] = load_observation()
        except BaseException:
            record["postflight_failure"] = traceback.format_exc()
    closed = all(item.get("owned_output_complete") is True for item in record.get("workers", []))
    record.update(passed=code == 0 and closed, exit_code=code, elapsed_seconds=time.monotonic() - started,
                  output_complete=closed, snapshot_only=not closed)
    require(code != 0 or closed, "Success requires every worker output actually closed")
    write_json(output / "RESULT.json", record)
    files = {p.relative_to(output).as_posix(): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
    require("MANIFEST.json" not in files, "Driver manifest excludes itself")
    write_json(output / "MANIFEST.json", dict(output_complete=closed, files=files))
    print(json.dumps({key: record[key] for key in ("passed", "exit_code", "elapsed_seconds")}), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
