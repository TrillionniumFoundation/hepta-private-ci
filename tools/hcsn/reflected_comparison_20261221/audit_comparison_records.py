#!/usr/bin/env python3
"""Audit saved matched-comparison evidence, never execute a model or new FD.

Example after real collection:
  python audit_comparison_records.py --execution EXECUTION_DIR --archive RESULTS.zip \
    --archive-sha256 SHA256 --result-identity RESULT_IDENTITY.json --output NEW_DIR
Direct target/regression algebra and preflight FD arithmetic have a separate audit.
"""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import struct
import time
import zipfile

import numpy as np

from audit_direct_common import Audit
from audit_comparison_rounds import arm_rounds, counter_template
from audit_comparison_values import bits, check_metric, effective, frozen, predictions, shaped

ARMS = ("bp_search", "direct_search", "plain_bp")
PHASES = ("preflight", "initial", *ARMS)


def relative(root, name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or ".." in path.parts or "\\" in name or str(path) != name:
        raise ValueError("noncanonical evidence path: " + name)
    result = root.joinpath(*path.parts)
    if result.is_symlink() or root.resolve() not in result.resolve().parents:
        raise ValueError("evidence path escaped its root")
    return result


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bind_evidence(audit, archive_path, expected_sha):
    archive_bytes = audit.read(archive_path)
    audit.check("archive:expected_sha256", sha(archive_bytes) == expected_sha)
    if sha(archive_bytes) != expected_sha:
        raise ValueError("archive SHA256 mismatch")
    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.infolist()
        names = [item.filename for item in entries]
        audit.check("archive:unique_files", len(names) == len(set(names)) and all(not x.is_dir() for x in entries))
        for item in entries:
            path = relative(audit.execution, item.filename)
            saved = audit.read(path)
            member = archive.read(item)
            audit.check("archive:member:"+item.filename, saved == member)
        disk_names = {str(p.relative_to(audit.execution)) for p in audit.execution.rglob("*") if p.is_file()}
        audit.check("archive:complete_disk_inventory", disk_names == set(names))
    manifest = audit.json(audit.execution / "ARTIFACTS.json")
    audit.check("artifacts:no_excluded_scientific_files", manifest["excluded_scientific_files"] == [])
    listed = []
    for item in manifest["files"]:
        data = audit.read(relative(audit.execution, item["path"]))
        audit.check("artifacts:identity:"+item["path"], len(data) == item["bytes"] and sha(data) == item["sha256"])
        listed.append(item["path"])
    audit.check("artifacts:unique_inventory", len(listed) == len(set(listed)))
    audit.check("artifacts:all_except_manifest", set(listed) == set(names)-{"ARTIFACTS.json"})
    audit.check("artifacts:raw_bytes", sum(x["bytes"] for x in manifest["files"]) == manifest["raw_bytes"])
    return {"sha256": expected_sha, "bytes": len(archive_bytes), "members": len(names)}


def fixture_labels(audit, path, count):
    data = audit.read(path)
    if data[:8] != b"HCSNI01\0" or struct.unpack(">3I", data[8:20]) != (count, 8, 10) or len(data) != 20+161*count:
        raise ValueError("invalid original fixture encoding")
    labels = np.frombuffer(data[-count:], dtype=np.uint8).copy()
    audit.check(str(path.name)+":labels_in_range", bool(np.all(labels < 10)))
    return labels


def provenance(audit, execution):
    directory = audit.execution / "provenance"
    manifest_path = directory / "INPUT_MANIFEST.json"
    manifest = audit.json(manifest_path)
    plan_path = directory / "RUN_PLAN.json"
    plan = audit.json(plan_path)
    audit.check("provenance:manifest_hash", sha(audit.read(manifest_path)) == execution["package_manifest_sha256"] == plan["package_manifest_sha256"])
    audit.check("provenance:run_plan_hash", sha(audit.read(plan_path)) == execution["run_plan_sha256"])
    by_name = {item["path"]: item for item in manifest["files"]}
    audit.check("provenance:unique_sources", len(by_name) == len(manifest["files"]))
    for item in manifest["files"]:
        if item["path"] == manifest["binary_path"]:
            audit.check("provenance:recorded_binary_hash", execution["binary_sha256"] == item["sha256"])
            continue
        data = audit.read(relative(directory / "source", item["path"]))
        audit.check("provenance:source:"+item["path"], sha(data) == item["sha256"] and len(data) == item["bytes"])
    protocol_path = relative(directory / "source", manifest["protocol_path"])
    protocol = audit.json(protocol_path)
    audit.check("protocol:identity", sha(audit.read(protocol_path)) == plan["protocol_sha256"])
    audit.check("protocol:fixed_science", protocol["data"]["rounds"] == 24 and protocol["data"]["batch_size"] == 32
                and protocol["common_direction_shell"]["taus_in_tie_order"] == [-1, -.5, -.25, -.125, 1, .5, .25, .125]
                and protocol["common_direction_shell"]["infinity_cap"] == .01 and protocol["coordinates"]["gain_floor"] == 1e-8)
    audit.check("provenance:unchanged_package", execution["changed_package_files"] == [])
    specs = protocol["parent"]["allowed_input_members"]
    audit.check("inputs:owner_copies_protocol", execution["input_identities"] == specs)
    for key, item in specs.items():
        data = audit.read(relative(audit.execution / "inputs", item["destination"]))
        audit.check("inputs:identity:"+key, sha(data) == item["sha256"] and len(data) == item["bytes"])
        final = execution["final_input_identities"][key]
        audit.check("inputs:final_receipt:"+key, final["matches_frozen_input"] is True
                    and final["sha256"] == final["source_sha256"] == item["sha256"])
    return protocol


def stage(audit, name, expected_work, owner):
    directory = audit.execution / name
    summary = audit.json(directory / "SUMMARY.json")
    work = audit.json(directory / "WORK.json")
    timing = audit.json(directory / "TIMING.json")
    invocation = audit.json(directory / "INVOCATION.json")
    audit.check(name+":complete", summary["stage"] == name and summary["status"] == "completed"
                and summary["complete"] is True and summary["passed"] is True and summary["failure"] is None)
    audit.check(name+":no_unfinished_work", work["stage"] == name and work["in_flight"] is None)
    audit.check(name+":counter_copies", summary["work"] == work["work"] == owner["native_work"])
    audit.check(name+":reconstructed_counters", work["work"] == expected_work,
                {"observed": work["work"], "expected": expected_work})
    audit.check(name+":owner_completion", owner["exit_code"] == 0 and owner["completion_gate"] is True
                and owner["native_work_complete"] is True and owner["unknown_work_after_last_receipt"] is False)
    audit.check(name+":invocation_copy", invocation["arguments"] == owner["argv"][1:])
    for kind, filename in (("work_receipt", "WORK.json"), ("summary_receipt", "SUMMARY.json")):
        saved = audit.read(directory / filename)
        receipt = owner[kind]
        audit.check(name+":"+kind+":identity", receipt["available"] is True
                    and receipt["sha256"] == sha(saved) and receipt["bytes"] == len(saved))
        audit.check(name+":"+kind+":content", receipt["value"] == audit.json(directory / filename))
    clocks = {"native_before_summary": summary["elapsed_seconds_before_summary_write"],
              "native_after_summary": timing["elapsed_seconds_after_summary_write"],
              "native_before_work_receipt": work["elapsed_seconds_before_receipt_write"],
              "process_wall": owner["wall_seconds"], "process_cpu": owner["cpu_seconds"]}
    audit.check(name+":clocks_finite_nonnegative", all(isinstance(x, (int, float)) and math.isfinite(x) and x >= 0 for x in clocks.values()))
    audit.check(name+":nested_clock_order", clocks["native_before_work_receipt"] <= clocks["native_before_summary"]+1e-8
                and clocks["native_before_summary"] <= clocks["native_after_summary"]+1e-8
                and clocks["native_after_summary"] <= clocks["process_wall"]+1e-6)
    for stream in ("stdout", "stderr"):
        data = audit.read(audit.execution / f"{name}.{stream}")
        audit.check(name+":"+stream+":identity", owner[stream]["sha256"] == sha(data) and owner[stream]["bytes"] == len(data))
    return summary["details"], clocks


def paired(audit, before, after, name, rows):
    audit.check(name+":paired_samples_labels", np.array_equal(before["samples"], after["samples"])
                and np.array_equal(before["labels"], after["labels"]))
    correct0 = before["prediction"] == before["labels"]
    correct1 = after["prediction"] == after["labels"]
    changed = before["prediction"] != after["prediction"]
    for i, sample in enumerate(before["samples"]):
        rows.append({"comparison": name, "sample": int(sample), "label": int(before["labels"][i]),
            "before_prediction": int(before["prediction"][i]), "after_prediction": int(after["prediction"][i]),
            "before_ce": float(before["ce"][i]), "after_ce": float(after["ce"][i]),
            "ce_change": float(after["ce"][i]-before["ce"][i])})
    return {"examples": len(changed), "prediction_changes": int(np.sum(changed)),
            "correct_to_wrong": int(np.sum(correct0 & ~correct1)),
            "wrong_to_correct": int(np.sum(~correct0 & correct1)),
            "wrong_to_wrong_changed": int(np.sum(changed & ~correct0 & ~correct1)),
            "correct_change": int(np.sum(correct1)-np.sum(correct0)),
            "mean_ce_change": after["metric"]["mean_ce"]-before["metric"]["mean_ce"]}


def scientific_records(audit, execution, protocol, paired_rows):
    owners = {item["phase"]: item for item in execution["phases"]}
    audit.check("workflow:phase_order", [x["phase"] for x in execution["phases"]] == list(PHASES))
    audit.check("workflow:owner_completed", execution["status"] == "completed" and execution["unknown_native_phases"] == [])
    for name in PHASES:
        invocation = audit.json(audit.execution / name / "INVOCATION.json")
        audit.check(name+":profile", invocation["profile"] == protocol["profile"])
    inputs = audit.execution / "inputs"
    anchor = audit.parameters(inputs / "initializer.f64le")
    fit_labels = fixture_labels(audit, inputs / "fit_inputs.bin", 5999)
    dev_labels = fixture_labels(audit, inputs / "development_inputs.bin", 1495)
    preflight, preflight_clocks = stage(audit, "preflight", counter_template(1, 128, 1), owners["preflight"])
    audit.check("preflight:qualification_summary", preflight["checks"] == 64 and preflight["failures"] == 0)
    audit.check("preflight:initializer_bytes", audit.read(audit.execution / "preflight" / "INITIALIZER.f64le") == audit.read(inputs / "initializer.f64le"))
    audit.check("preflight:marker", audit.read(audit.execution / "preflight" / "PASSED") == b"hepta.reflected.effective32.preflight.v1:64:passed\n")
    shared, initial_clocks = stage(audit, "initial", counter_template(omitted=1751), owners["initial"])
    initial_dir = audit.execution / "initial"
    initial_parameters = audit.parameters(initial_dir / "INITIAL.f64le")
    audit.check("initial:initializer_bits", np.array_equal(bits(anchor), bits(initial_parameters)))
    audit.close("initial:effective", audit.json(initial_dir / "INITIAL_EFFECTIVE.json"), effective(anchor), atol=2e-14, rtol=2e-14)
    panels = {"fit": ([(37*i+17) % 1000 for i in range(256)], fit_labels),
              "development": (list(range(1495)), dev_labels)}
    endpoints = {"initial": {}}
    for panel, (indices, labels) in panels.items():
        values = predictions(audit, initial_dir / ("INITIAL_"+panel.upper()+".csv"), anchor, indices, labels)
        check_metric(audit, "initial:"+panel, shared[panel], values["metric"])
        endpoints["initial"][panel] = values
    result = {"initial": {"metrics": shared, "timing": initial_clocks},
              "preflight_timing": preflight_clocks, "arms": {}, "paired": {}}
    for arm in ARMS:
        directory = audit.execution / arm
        final, counts, rounds = arm_rounds(audit, directory, arm, anchor, fit_labels)
        details, clocks = stage(audit, arm, counts, owners[arm])
        audit.check(arm+":fixed_endpoint", details["arm"] == arm and details["rounds"] == 24)
        changed = int(np.sum(bits(final) != bits(anchor)))
        audit.check(arm+":changed_count", details["changed_raw_parameters"] == changed and changed <= 32)
        frozen(audit, arm+":final", anchor, final)
        endpoints[arm] = {}
        for panel, (indices, labels) in panels.items():
            values = predictions(audit, directory / ("FINAL_"+panel.upper()+".csv"), final, indices, labels)
            check_metric(audit, arm+":"+panel, details["final_"+panel], values["metric"])
            endpoints[arm][panel] = values
        training_seconds = float(details["training_seconds_including_round_artifacts"])
        audit.check(arm+":training_clock_scope", math.isfinite(training_seconds) and training_seconds >= 0
                    and sum(x["timing"]["round_seconds_before_record_write"] for x in rounds) <= training_seconds+1e-6
                    and training_seconds <= clocks["native_before_summary"]+1e-6)
        result["arms"][arm] = {"details": details, "timing": clocks, "reconstructed_work": counts, "rounds": rounds}
    for left, right in [("initial", arm) for arm in ARMS]+[("bp_search", "direct_search"), ("bp_search", "plain_bp"), ("direct_search", "plain_bp")]:
        for panel in panels:
            name = panel+":"+left+"->"+right
            result["paired"][name] = paired(audit, endpoints[left][panel], endpoints[right][panel], name, paired_rows)
    for name in ("initial", *ARMS):
        actual = {str(p.resolve()) for p in (audit.execution / name).rglob("*.csv")}
        audit.check(name+":all_prediction_CSVs_checked", actual.issubset(audit.comparison_prediction_paths))
    return result


def direct_receipts_and_alignment(audit):
    totals = {}

    def add(values, prefix=""):
        for key, value in values.items():
            name = prefix+key
            if isinstance(value, dict):
                add(value, name+".")
            elif isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                totals[name] = totals.get(name, 0)+value
            elif isinstance(value, list) and value and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in value):
                if name.endswith("collocation_rows_per_cell") and len(value) != 4:
                    raise ValueError("collocation counter must preserve four cells")
                previous = totals.get(name, [0]*len(value))
                if not isinstance(previous, list) or len(previous) != len(value):
                    raise ValueError("operation counter vector shape changed: " + name)
                totals[name] = [x+y for x, y in zip(previous, value)]
            else:
                raise ValueError("invalid operation counter: " + name)

    for index in range(24):
        record = audit.json(audit.execution / "direct_search" / f"round_{index:02}" / "DIRECT_WORK.json")
        add(record["operations"])
        audit.check(f"direct:{index}:no_instrumented_body_derivative_or_extra_forward",
                    record["operations"]["body_vjp_calls"] == record["operations"]["body_jvp_calls"] == record["operations"]["additional_task_forwards"] == 0)
    gradient = audit.json(audit.execution / "bp_search" / "round_00" / "GRADIENT.json")
    direction = audit.json(audit.execution / "direct_search" / "round_00" / "DIRECTION.json")
    alignment = {"available": direction["usable"], "scope": "Posthoc saved round0 gradient only; never sent to Direct; finite-precision diagnostic, not an interval sign proof"}
    if direction["usable"]:
        g = shaped(gradient["effective_mean32"], (4, 8)).ravel()
        d = shaped(direction["uncapped"], (4, 8)).ravel()
        capped = shaped(direction["capped"], (4, 8)).ravel()
        product = float(np.linalg.norm(g)*np.linalg.norm(d))
        alignment.update(gradient_dot_uncapped=float(np.dot(g, d)), gradient_dot_capped=float(np.dot(g, capped)),
                         cosine=None if product == 0 else float(np.dot(g, d)/product))
    return {"sum_of_saved_operations": totals,
            "scope": "Copied-counter consistency and arithmetic aggregation here; separate Direct audit checks internal algebra and rows",
            "round0_alignment": alignment}


def timing_summary(audit, execution, identity, archive):
    phase_wall = sum(x["wall_seconds"] for x in execution["phases"])
    phase_cpu = sum(x["cpu_seconds"] for x in execution["phases"])
    audit.close("time:phase_wall_sum", execution["phase_wall_sum"], phase_wall, atol=1e-9, rtol=1e-12)
    audit.close("time:phase_cpu_sum", execution["phase_cpu_sum"], phase_cpu, atol=1e-9, rtol=1e-12)
    audit.check("time:owner_contains_phases", execution["owner_wall_seconds_before_archive"]+1e-6 >= phase_wall)
    result = {"phase_process_wall_sum": phase_wall, "phase_process_cpu_sum": phase_cpu,
              "owner_wall_before_archive": execution["owner_wall_seconds_before_archive"],
              "owner_own_cpu_before_archive": execution["owner_cpu_seconds_before_archive"],
              "archive_wall_seconds": None, "owner_wall_through_archive": None,
              "scope": "Nested native/training/process/owner intervals are not summed; archive unknown without external identity"}
    if identity is not None:
        record = audit.json(identity)
        audit.check("archive:external_identity", record["sha256"] == archive["sha256"] and record["bytes"] == archive["bytes"]
                    and record["artifact_complete"] is True and record["scientific_status"] == "completed")
        audit.check("archive:scientific_retries_zero", record["scientific_retries"] == 0)
        audit.check("time:archive_scope", record["archive_wall_seconds"] >= 0
                    and record["owner_wall_through_archive"]+1e-6 >= execution["owner_wall_seconds_before_archive"]+record["archive_wall_seconds"])
        result.update(archive_wall_seconds=record["archive_wall_seconds"], owner_wall_through_archive=record["owner_wall_through_archive"])
    return result


def write_csv(path, rows, fields):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, ensure_ascii=False, allow_nan=False)
                             if isinstance(value, (dict, list)) else value for key, value in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--result-identity", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    execution, output = args.execution.resolve(), args.output.resolve()
    if output == execution or execution in output.parents:
        raise ValueError("audit output must be outside immutable execution evidence")
    output.mkdir(parents=True, exist_ok=False)
    audit = Audit(execution)
    report = {"schema": "hepta.reflected-comparison.saved-records-audit.v1", "complete": False,
              "scope": "Saved readout/CE, selection, coordinates, checkpoints and receipts; no network replay",
              "separate_audit": "Direct target/row/solver algebra and preflight FD arithmetic",
              "audit_timing_origin": "After module imports and argument parsing; excludes Python/NumPy startup",
              "execution": str(execution), "source_identities": {}, "results": {}}
    paired_rows = []
    try:
        for name in (Path(__file__).name, "audit_comparison_values.py", "audit_comparison_rounds.py", "audit_direct_common.py"):
            data = audit.read(Path(__file__).with_name(name))
            report["source_identities"][name] = {"sha256": sha(data), "bytes": len(data)}
        expected_sha = args.archive_sha256.lower()
        if len(expected_sha) != 64 or any(ch not in "0123456789abcdef" for ch in expected_sha):
            raise ValueError("expected archive SHA256 must be64 hex characters")
        report["archive"] = bind_evidence(audit, args.archive, expected_sha)
        owner = audit.json(execution / "EXECUTION.json")
        report["execution_status"] = owner.get("status")
        report["prefix_receipts"] = [{key: phase.get(key) for key in (
            "phase", "status", "process_started", "exit_code", "native_work", "native_work_complete",
            "unknown_work_after_last_receipt", "wall_seconds", "cpu_seconds", "work_receipt")}
            for phase in owner.get("phases", [])]
        protocol = provenance(audit, owner)
        report["results"]["science"] = scientific_records(audit, owner, protocol, paired_rows)
        report["results"]["direct_receipts"] = direct_receipts_and_alignment(audit)
        report["results"]["timing"] = timing_summary(audit, owner, args.result_identity, report["archive"])
        report["complete"] = True
    except BaseException as error:
        report["error"] = {"type": type(error).__name__, "message": str(error)}
        audit.check("audit_execution_exception", False, report["error"])
    try:
        audit.unchanged_inputs()
    except BaseException as error:
        report["complete"] = False
        audit.check("input_recheck_exception", False, {"type": type(error).__name__, "message": str(error)})
    failures = [check for check in audit.checks if not check["passed"]]
    report.update(checks=len(audit.checks), inconsistencies=len(failures), failures=failures,
                  passed=report["complete"] and not failures, operations=audit.operations,
                  input_identities=audit.inputs,
                  wall_seconds_before_outputs=time.monotonic()-started,
                  cpu_seconds_before_outputs=time.process_time()-cpu)
    write_csv(output / "CHECKS.csv", audit.checks,
              ["check", "passed", "maximum_absolute_error", "maximum_tolerance_ratio", "detail"])
    write_csv(output / "PAIRED.csv", paired_rows, ["comparison", "sample", "label", "before_prediction",
              "after_prediction", "before_ce", "after_ce", "ce_change"])
    (output / "RESULTS.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    lines = ["# Saved comparison records audit", "", f"Complete: {report['complete']}; passed: {report['passed']}.",
             f"Checks: {len(audit.checks)}; inconsistencies: {len(failures)}.", "",
             "No model forward, model finite difference, VJP/JVP or training was executed.",
             "Direct algebra and preflight FD arithmetic are covered by their separate audit.", ""]
    science = report["results"].get("science")
    if science:
        lines += ["| Arm | Fit CE | Fit correct | Development CE | Development correct | Process wall s |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"]
        for arm, record in science["arms"].items():
            detail = record["details"]
            fit, dev = detail["final_fit"], detail["final_development"]
            lines.append(f"| {arm} | {fit['mean_ce']:.12g} | {fit['correct']}/256 | {dev['mean_ce']:.12g} | {dev['correct']}/1495 | {record['timing']['process_wall']:.9g} |")
        lines += ["", "Development was previously exposed. Shared search and plain BP have different query counts."]
    lines += ["", "Search checkpoints are compared bitwise with their saved selected candidate arrays.",
              "Plain updates have no separate candidate array: frozen, unchanged and linear-coordinate bits are checked,",
              "and gain inverse encoding receives explicit numeric/ULP diagnostics across libm implementations.",
              "Nested timing intervals are not added twice; absent external archive timing stays unknown.", ""]
    (output / "REPORT.md").write_text("\n".join(lines))
    timing = {"wall_seconds_through_reports": time.monotonic()-started, "cpu_seconds_through_reports": time.process_time()-cpu,
              "scope": "Offline audit from after imports and argument parsing through reports; excludes startup and this final receipt write; not model-training cost"}
    (output / "TIMING.json").write_text(json.dumps(timing, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"passed": report["passed"], "checks": len(audit.checks), "inconsistencies": len(failures)}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
