#!/usr/bin/env python3
"""Audit the sealed reflected-network artifacts without running a model or FD.

Usage: python audit_saved_results.py --bundle /path/to/reflected_network_v1
       --output-dir /path/to/audit-output [--repo-root /path/to/checkout]

Only the audit JSON is written. All experiment inputs and outputs stay read-only.
Each FD/evaluation row is one composite check; each SGD update is one vector
check. The count is an inventory of distinct comparisons, not a sample size.
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import sys
import time
import zipfile

RESULT_SHA = "94472892e6683380c82bc417c800b60b46fc2dcfd6655386feb2acaa89803dcd"
PARENT_SHA = "486d98bbe201bde852eed52388190f3ada192add8aa5d7e8bf4d422adb67273c"
PREFIX = Path("tools/hcsn/reflected_network_20261221")
LIMIT = 5e-6


def digest(value):
    return hashlib.sha256(value).hexdigest()


def sha(path):
    return digest(path.read_bytes())


def read_json(path):
    return json.loads(path.read_text())


def rows(path):
    return list(csv.DictReader(io.StringIO(path.read_text())))


def tsv(path):
    return dict(line.split("\t", 1) for line in path.read_text().splitlines())


def packed(values):
    return struct.pack("<" + str(len(values)) + "d", *values)


def parameters(path):
    value = path.read_bytes()
    if len(value) != 1328:
        raise ValueError("invalid parameter length: " + path.name)
    return list(struct.unpack("<166d", value))


def close(a, b, tolerance=2e-12):
    return math.isfinite(a) and math.isfinite(b) and abs(a-b) <= tolerance*(1+abs(a)+abs(b))


def norm(values):
    return math.sqrt(sum(x*x for x in values))


def loss(logits, label):
    high = max(logits)
    weights = [math.exp(x-high) for x in logits]
    total = sum(weights)
    return math.log(total) - (logits[label] - high), [x/total-(i == label) for i, x in enumerate(weights)]


class Audit:
    def __init__(self):
        self.counts = collections.Counter()
        self.failures = []

    def check(self, group, name, condition):
        self.counts[group] += 1
        if not condition:
            self.failures.append({"group": group, "check": name})


def audit(bundle, repo):
    started, cpu = time.perf_counter(), time.process_time()
    a = Audit()
    e = bundle / "execution"
    q, p, source = e / "qualification", e / "pilot", e / PREFIX
    before = {str(x.relative_to(e)): sha(x) for x in e.rglob("*") if x.is_file()}
    execution = read_json(e / "EXECUTION.json")
    identity = read_json(bundle / "RAW_RESULT_IDENTITY.json")
    frozen = read_json(e / "FROZEN_EXPECTED.json")
    protocol = read_json(source / "EXECUTION_PROTOCOL.json")
    core = read_json(source / "PROTOCOL.json")
    initializer_source = read_json(source / "fixtures/SOURCE.json")
    a.check("identity", "result ZIP pin/size", sha(bundle / "RESULTS.zip") == identity["sha256"] == RESULT_SHA and (bundle / "RESULTS.zip").stat().st_size == identity["bytes"] == 1541073)
    manifest = []
    with zipfile.ZipFile(bundle / "RESULTS.zip") as archive:
        expected = set(before) - {"verify_network", "pilot_network"}
        a.check("identity", "archive complete member inventory", len(archive.namelist()) == len(expected) == 76 and set(archive.namelist()) == expected)
        for name in archive.namelist():
            value = archive.read(name)
            a.check("identity", "result member " + name, value == (e / name).read_bytes())
            manifest.append({"path": name, "bytes": len(value), "sha256": digest(value)})
    a.check("identity", "input ZIP binding", sha(bundle / "INPUT.zip") == execution["input_zip_sha256"] and (bundle / "INPUT.zip").stat().st_size == execution["input_zip_bytes"])
    with zipfile.ZipFile(bundle / "INPUT.zip") as archive:
        a.check("identity", "input member count", len(archive.namelist()) == len(set(archive.namelist())) == 28)
        for name in archive.namelist():
            a.check("identity", "input member " + name, archive.read(name) == (e / name).read_bytes())
    a.check("identity", "frozen source receipt", frozen == read_json(bundle / "FROZEN_EXPECTED.json") and frozen["source_commit"] == execution["source_commit"])
    current_source = []
    for item in frozen["files"]:
        a.check("identity", "frozen file " + item["path"], sha(e / item["path"]) == item["sha256"])
        if repo and "source" not in item:
            path = repo / item["path"]
            current_source.append({"path": item["path"], "matches": path.is_file() and sha(path) == item["sha256"]})
    a.check("identity", "runner source identity", sha(e / "run_local_bundle.py") == execution["runner_sha256"] == sha(bundle / "run_local_bundle.py"))
    a.check("identity", "binary manifest binding", execution["binaries"] == identity["excluded_reconstructable_binaries"])
    for name, receipt in execution["binaries"].items():
        path = e / name
        a.check("identity", "retained binary " + name, sha(path) == receipt["sha256"] and path.stat().st_size == receipt["bytes"])
    a.check("identity", "parent scalar/law archive", sha(e / "parent_boundary/RAW_RESULTS.zip") == PARENT_SHA)
    with zipfile.ZipFile(e / "parent_boundary/RAW_RESULTS.zip") as archive:
        parent = json.loads(archive.read("validation/RESULTS.json"))
        parent_execution = json.loads(archive.read("EXECUTION.json"))
        a.check("identity", "parent qualification prerequisite", parent["passed"] and len(parent["checks"]) == 1422 and all(x["passed"] for x in parent["checks"]))

    initial = parameters(source / "fixtures/initializer.f64le")
    a.check("initializer", "explicit initializer identity", sha(source / "fixtures/initializer.f64le") == protocol["initializer"]["sha256"] == initializer_source["initializer_sha256"] and all(math.isfinite(x) for x in initial))
    raw = read_json(source / "fixtures/raw_parameters.json")
    a.check("initializer", "numeric warm-start source", sha(source / "fixtures/raw_parameters.json") == initializer_source["source_inspect_sha256"] and packed(raw["parameters"]) == packed(initial))
    a.check("initializer", "pilot exact initial bytes", (p / "INITIAL.parameters.f64le").read_bytes() == packed(initial))
    old_model = None
    if repo:
        path = repo / "codex-rs/hepta-neuron/fixtures/hcsn_qvi/trained_raw.hcsnq"
        if path.is_file():
            old_model = {"sha256": sha(path), "bytes": path.stat().st_size, "parameter_tail_matches": path.read_bytes()[-1328:] == packed(initial)}
            a.check("initializer", "old raw checkpoint identity and numeric tail", old_model["sha256"] == initializer_source["input_files"]["original_raw"]["sha256"] and old_model["bytes"] == 1526 and old_model["parameter_tail_matches"])
    labels = {}
    for mode, count in [("fit", 5999), ("development", 1495)]:
        value = (e / "inputs" / (mode + "_inputs.bin")).read_bytes()
        shape = struct.unpack(">III", value[8:20])
        label = list(value[20+count*160:])
        a.check("inputs", mode + " pin, shape, labels and finite encoded features", digest(value) == protocol["data"][mode + "_sha256"] and value[:8] == b"HCSNI01\0" and shape == (count, 8, 10) and len(value) == 20+count*161 and len(label) == count and all(x < 10 for x in label) and all(math.isfinite(x[0]) for x in struct.iter_unpack("<f", value[20:20+count*160])))
        labels[mode] = label

    qs, ps = tsv(q / "SUMMARY.tsv"), tsv(p / "SUMMARY.tsv")
    a.check("summaries", "executor qualification summary", qs == execution["qualification_summary"] and qs["passed"] == "true")
    a.check("summaries", "executor pilot summary", ps == execution["pilot_summary"] and ps["status"] == "completed_fixed_endpoint")
    gradrows = rows(q / "GRADIENT.csv")
    gradient = {(x["block"], int(x["index"])): float(x["value"]) for x in gradrows}
    expected_gradient = {("parameter", i) for i in range(166)} | {("input", i) for i in range(400)}
    a.check("qualification", "saved 166+400 gradient coverage", len(gradrows) == len(gradient) == 566 and set(gradient) == expected_gradient and all(math.isfinite(x) for x in gradient.values()))
    checkrows = rows(q / "CHECKS.csv")
    expected_keys = {(kind, i, step) for kind, count, steps in [("full_parameter", 166, [1e-5, 1e-6]), ("full_input", 400, [1e-6])] for i in range(count) for step in steps}
    expected_keys |= {("b3_initial", i, step) for i in range(68, 76) for step in [1e-5, 1e-6]} | {("mixed", 0, step) for step in [1e-5, 1e-6]}
    keys = [(x["block"], int(x["index"]), float(x["fd_step"])) for x in checkrows]
    a.check("qualification", "whole-network registered row inventory", len(keys) == len(set(keys)) == 750 and set(keys) == expected_keys)
    whole_max, whole_by_block, consistent_analytic = 0.0, {}, {}
    for row, key in zip(checkrows, keys):
        analytic, fd, saved = (float(row[k]) for k in ["analytic", "finite_difference", "scaled_error"])
        calculated = abs(analytic-fd)/(1+abs(analytic)+abs(fd))
        expected = gradient.get(({"full_parameter": "parameter", "full_input": "input"}.get(key[0]), key[1]), analytic)
        same_step = consistent_analytic.setdefault(key[:2], analytic)
        a.check("whole_FD_rows", str(key), math.isfinite(analytic) and math.isfinite(fd) and calculated <= LIMIT and close(calculated, saved, 1e-16) and row["passed"] == "true" and analytic == expected == same_step)
        whole_max = max(whole_max, calculated)
        whole_by_block[key[0]] = max(whole_by_block.get(key[0], 0.0), calculated)
    a.check("qualification", "whole maximum and pass counts", close(whole_max, float(qs["maximum_scaled_error"]), 1e-16) and qs["comparisons"] == "750" and qs["failed"] == "0")
    a.check("qualification", "causal final input gradients zero", all(gradient["input", i] == 0 for i in range(395, 400)))
    local = read_json(q / "LOCAL_RESULT.json")
    a.check("qualification", "local result receipt identity", local == read_json(q / "local_checks_summary.json"))
    lr = rows(q / "local_checks.csv")
    local_keys = [(x["kind"], int(x["cell"]), int(x["channel"]), int(x["direction"]), float(x["step"])) for x in lr]
    expected_local = {("law", -1, -1, d, h) for d in range(3) for h in [1e-5, 1e-6]} | {("phase", c, ch, d, h) for c in range(8) for ch in range(2) for d in range(4) for h in [1e-5, 1e-6]}
    a.check("qualification", "local registered row inventory", len(local_keys) == len(set(local_keys)) == 134 and set(local_keys) == expected_local)
    local_max, local_by_kind, local_analytic = 0.0, {}, {}
    for row, key in zip(lr, local_keys):
        analytic, fd, saved = (float(row[k]) for k in ["analytic", "finite_difference", "scaled_error"])
        calculated = abs(analytic-fd)/(1+max(abs(analytic), abs(fd)))
        a.check("local_FD_rows", str(key), math.isfinite(analytic) and math.isfinite(fd) and calculated <= LIMIT and close(calculated, saved, 1e-16) and row["passed"] == "true" and analytic == local_analytic.setdefault(key[:-1], analytic))
        local_max = max(local_max, calculated)
        local_by_kind[key[0]] = max(local_by_kind.get(key[0], 0.0), calculated)
    a.check("qualification", "local pass/max/invariants summary", local["passed"] and local["completed"] and local["counts_passed"] and local["invariants_passed"] and local["failure"] is None and local["checks"] == 134 and local["failures"] == local["nonfinite_checks"] == 0 and close(local_max, local["maximum_scaled_error"], 1e-16) and local["maximum_direction_mass"] <= 1e-14 and local["minimum_input_probability"] > 0 and local["minimum_input_top_mass"] >= .35 and local["maximum_input_mass_error"] <= 1e-12)

    final = parameters(p / "FINAL.parameters.f64le")
    evaluations, evaluated = {}, {}
    for stage, parameter in [("INITIAL", initial), ("FINAL", final)]:
        for mode in ["FIT", "DEVELOPMENT"]:
            name = stage + "_" + mode
            panel = [(37*i+17) % 1000 for i in range(256)] if mode == "FIT" else list(range(1495))
            table = rows(p / (name + ".csv"))
            a.check("evaluations", name + " exact panel", [int(x["sample"]) for x in table] == panel)
            values, correct, max_ce, max_head, max_scaled_head = [], 0, 0.0, 0.0, 0.0
            detail = []
            for row in table:
                index, label, prediction = int(row["sample"]), int(row["label"]), int(row["prediction"])
                feature = [float(row["f"+str(j)]) for j in range(8)]
                logits = [float(row["l"+str(j)]) for j in range(10)]
                ce, seed = loss(logits, label)
                recomputed = []
                for out in range(10):
                    value = parameter[156+out]
                    for j in range(8):
                        value += feature[j]*parameter[76+10*j+out]
                    recomputed.append(value)
                logit_error = max(abs(x-y) for x, y in zip(logits, recomputed))
                scaled = max(abs(x-y)/(1+abs(x)+abs(y)) for x, y in zip(logits, recomputed))
                ce_error = abs(ce-float(row["ce"]))
                calculated_prediction = max(range(10), key=lambda i: logits[i])
                a.check("evaluation_rows", name + ":" + str(index), label == labels[mode.lower()][index] and all(math.isfinite(x) for x in feature+logits) and all(abs(x) <= 1+1e-12 for x in feature) and scaled <= 1e-12 and close(ce, float(row["ce"]), 1e-12) and prediction == calculated_prediction)
                values.append(ce)
                correct += prediction == label
                max_ce, max_head, max_scaled_head = max(max_ce, ce_error), max(max_head, logit_error), max(max_scaled_head, scaled)
                detail.append({"sample": index, "label": label, "prediction": prediction, "ce": ce, "features": feature, "logits": logits, "seed": seed})
            mean = math.fsum(values)/len(values)
            key = name.lower()
            a.check("evaluations", name + " summary mean and correct", close(mean, float(ps[key+"_ce"]), 1e-13) and correct == int(ps[key+"_correct"]))
            evaluations[key] = {"examples": len(values), "mean_ce": mean, "correct": correct, "accuracy": correct/len(values), "maximum_saved_ce_error": max_ce, "maximum_readout_absolute_error": max_head, "maximum_readout_scaled_error": max_scaled_head}
            evaluated[key] = detail
    first_case = evaluated["initial_fit"][0]
    head_gradient = [first_case["features"][j]*first_case["seed"][c] for j in range(8) for c in range(10)] + first_case["seed"]
    a.check("qualification", "qualification CE/head gradient matches independently saved pilot sample", int(qs["sample_index"]) == first_case["sample"] == 17 and int(qs["label"]) == first_case["label"] and close(float(qs["initial_ce"]), first_case["ce"], 1e-14) and all(close(gradient["parameter", 76+j], x, 1e-13) for j, x in enumerate(head_gradient)))

    trace, gr = rows(p / "TRAINING_TRACE.csv"), rows(p / "GRADIENTS.csv")
    gradients = {(int(x["update"]), int(x["parameter"])): float(x["gradient"]) for x in gr}
    a.check("updates", "complete gradient ledger", len(gr) == len(gradients) == 24*166 and set(gradients) == {(u, j) for u in range(24) for j in range(166)} and all(math.isfinite(x) for x in gradients.values()))
    a.check("updates", "24 ordered trace rows", [int(x["update"]) for x in trace] == list(range(24)))
    prior, prior_elapsed, prior_mass, update_detail = initial, 0.0, 0.0, []
    all_samples = []
    for update, row in enumerate(trace):
        gradient_values = [gradients[update, j] for j in range(166)]
        next_values = parameters(p / ("UPDATE_%02d.parameters.f64le" % update))
        reconstructed = [x-.01*g for x, g in zip(prior, gradient_values)]
        samples = [(37*(32*update+j)+17) % 1000 for j in range(32)]
        all_samples.extend(samples)
        change = [x-y for x, y in zip(prior, next_values)]
        elapsed, mass = float(row["elapsed_train_seconds"]), float(row["maximum_mass_error"])
        error = max(abs(x-y) for x, y in zip(next_values, reconstructed))
        bitwise = packed(next_values) == packed(reconstructed)
        a.check("SGD_update_vectors", "update " + str(update), bitwise and all(math.isfinite(x) for x in next_values) and close(norm(gradient_values), float(row["gradient_l2"]), 1e-13) and close(norm(change), float(row["parameter_change_l2"]), 1e-13) and int(row["first_source_index"]) == samples[0] and int(row["last_source_index"]) == samples[-1] and int(row["reverse_steps"]) == (update+1)*32*80 and prior_elapsed <= elapsed <= float(ps["training_seconds"]) and prior_mass <= mass <= 1e-10 and math.isfinite(float(row["mean_batch_ce"])) and float(row["mean_batch_ce"]) >= 0)
        update_detail.append({"update": update, "parameter_sha256": sha(p / ("UPDATE_%02d.parameters.f64le" % update)), "exact_SGD_bytes": bitwise, "maximum_reconstruction_error": error, "gradient_l2": norm(gradient_values), "parameter_change_l2": norm(change), "parameter_l2": norm(next_values), "maximum_recorded_mass_error": mass, "mean_recorded_batch_ce": float(row["mean_batch_ce"]), "elapsed_training_seconds": elapsed})
        prior, prior_elapsed, prior_mass = next_values, elapsed, mass
    a.check("updates", "fixed endpoint retained", packed(final) == packed(prior))
    a.check("updates", "training panel is distinct original fit subset", len(all_samples) == len(set(all_samples)) == 768 and min(all_samples) >= 0 and max(all_samples) < 1000 and {x["sample"] for x in evaluated["initial_fit"]}.issubset(all_samples))
    batch0 = evaluated["initial_fit"][:32]
    mean_head = [0.0]*90
    for item in batch0:
        values = [item["features"][j]*item["seed"][c] for j in range(8) for c in range(10)] + item["seed"]
        mean_head = [x+y/32 for x, y in zip(mean_head, values)]
    a.check("updates", "first batch loss and 90 head gradients independently recomputed", close(sum(x["ce"]/32 for x in batch0), float(trace[0]["mean_batch_ce"]), 1e-13) and all(close(gradients[0, 76+j], x, 1e-13) for j, x in enumerate(mean_head)))
    delta = [x-y for x, y in zip(final, initial)]
    block_changes = []
    for name, (lo, hi) in core["parameter_layout_half_open"].items():
        changed = sum(packed([initial[j]]) != packed([final[j]]) for j in range(lo, hi))
        block_changes.append({"block": name, "range": [lo, hi], "changed": changed, "delta_l2": norm(delta[lo:hi]), "initial_l2": norm(initial[lo:hi]), "final_l2": norm(final[lo:hi])})
    a.check("updates", "all76 body and90 head changed", sum(x["changed"] for x in block_changes if x["range"][1] <= 76) == int(ps["body_parameters_changed"]) == 76 and sum(x["changed"] for x in block_changes if x["range"][0] >= 76) == int(ps["head_parameters_changed"]) == 90)
    a.check("summaries", "mass extrema receipt consistent", float(ps["maximum_training_mass_error"]) == prior_mass and 0 <= float(ps["maximum_evaluation_mass_error"]) <= 1e-10)
    changes = {}
    for mode in ["fit", "development"]:
        pairs = zip(evaluated["initial_"+mode], evaluated["final_"+mode])
        changed = [{"sample": old["sample"], "label": old["label"], "initial_prediction": old["prediction"], "final_prediction": new["prediction"], "initial_correct": old["prediction"] == old["label"], "final_correct": new["prediction"] == new["label"]} for old, new in pairs if old["prediction"] != new["prediction"]]
        before_metric, after_metric = evaluations["initial_"+mode], evaluations["final_"+mode]
        changes[mode] = {"ce_change": after_metric["mean_ce"]-before_metric["mean_ce"], "correct_change": after_metric["correct"]-before_metric["correct"], "accuracy_change_percentage_points": 100*(after_metric["accuracy"]-before_metric["accuracy"]), "wrong_to_correct": sum(not x["initial_correct"] and x["final_correct"] for x in changed), "correct_to_wrong": sum(x["initial_correct"] and not x["final_correct"] for x in changed), "changed_predictions": changed}
        a.check("evaluations", mode + " paired correct-change reconciliation", changes[mode]["wrong_to_correct"]-changes[mode]["correct_to_wrong"] == changes[mode]["correct_change"])

    work = {"qualification": {"whole_FD_comparisons": len(checkrows), "local_FD_comparisons": len(lr), "omitted_network_forwards": 2*len(checkrows)+3, "retained_network_forwards": 2, "VJP_calls": 2, "reverse_steps": 80+16, "training_updates": 0}, "pilot": {"updates": len(trace), "batch_size": 32, "training_examples": len(all_samples), "retained_training_forwards": 768, "VJP_calls": 768, "reverse_steps": 24*32*80, "omitted_evaluation_forwards": sum(x["examples"] for x in evaluations.values()), "development_evaluations": 2}}
    for key, value in work["qualification"].items():
        field = {"whole_FD_comparisons": "comparisons", "VJP_calls": "vjp_calls"}.get(key, key)
        if field in qs:
            a.check("work", "qualification " + key, int(qs[field]) == value)
    for key, value in work["pilot"].items():
        field = "vjp_calls" if key == "VJP_calls" else key
        if field in ps:
            a.check("work", "pilot " + key, int(ps[field]) == value)
    local_work = {"law_forward_attempts": 13, "law_forward_successes": 13, "law_pullback_attempts": 1, "law_pullback_successes": 1, "phase_observation_attempts": 256, "phase_observation_successes": 256, "phase_pullback_attempts": 16, "phase_pullback_successes": 16}
    a.check("work", "local work derived from saved row schedule", all(local[k] == v for k, v in local_work.items()) and 2*sum(x[0] == "law" for x in local_keys)+1 == 13 and 2*sum(x[0] == "phase" for x in local_keys) == 256)
    work["local"] = local_work
    work["total_network"] = {"omitted_forwards": 5005, "retained_forwards": 770, "VJP_calls": 770, "reverse_steps": 61536, "forwards": 5775}
    work["audit"] = {"model_forwards": 0, "VJP_calls": 0, "FD_evaluations": 0, "training_updates": 0}
    a.check("work", "declared fixed optimizer and no selection", ps["learning_rate"] == "0.01" and ps["optimized_parameters"] == "166" and ps["selection"] == "none; final fixed24-update checkpoint retained regardless of development")
    a.check("summaries", "recorded trace/saturation gates", qs["trace_modes_identical"] == qs["saturation_passed"] == qs["local_passed"] == "true")
    phases = execution["phases"]
    a.check("costs", "complete successful phase schedule", execution["status"] == "completed" and identity["all_phases_succeeded"] and [x["phase"] for x in phases] == protocol["execution"]["phase_order"] and all(x["exit_code"] == 0 and x["status"] == "returned" for x in phases))
    for phase in phases:
        a.check("costs", phase["phase"] + " stream identity and nonnegative costs", all(sha(e / (phase["phase"]+"."+stream)) == phase[stream+"_sha256"] for stream in ["stdout", "stderr"]) and phase["wall_seconds"] >= 0 and phase["cpu_seconds"] >= 0)
    formatting = read_json(e / "FORMAT.json")
    a.check("costs", "format receipt", formatting == read_json(bundle / "FORMAT.json") and all(x["exit_code"] == 0 for x in formatting))
    phase_wall = sum(x["wall_seconds"] for x in phases)
    a.check("costs", "nonoverlapping and nested clock scopes", float(ps["training_seconds"]) <= float(ps["native_seconds_before_summary_write"]) <= phases[3]["wall_seconds"] and float(qs["native_seconds_before_metadata_write"]) <= phases[1]["wall_seconds"] and phase_wall <= execution["executor_wall_seconds_before_archive"] <= identity["executor_wall_seconds_through_archive"] and 0 <= identity["archive_wall_seconds"] <= identity["executor_wall_seconds_through_archive"]-execution["executor_wall_seconds_before_archive"])
    for name, value in before.items():
        a.check("evidence_preservation", name, sha(e / name) == value)
    limits = ["No model, native program, VJP, finite-difference evaluation or training was rerun; this is saved-data arithmetic and provenance checking.", "FD rows retain analytic values and final central-difference estimates, but not the plus/minus logits or scalar objectives. The audit recomputes their scaled errors and gates, not the model differences themselves.", "The saved qualification parameter/input gradient is cross-checked against all corresponding FD rows. Its 90 head coordinates are independently reconstructed from the saved pilot sample17 features/logits. The B3/mixed full cotangents are not separately retained.", "All24 SGD parameter vectors are reconstructed bitwise from saved gradients. Except for batch0 CE and its90 head gradients, batch losses/gradients cannot be independently regenerated without new model execution.", "Mass extrema, retained/omitted primal bitwise identity and saturation legality are native recorded summaries; full states and trajectories for those claims are not retained.", "The initializer is a numeric warm start from an already trained absorbing profile. This is neither from-scratch training nor semantic compatibility with that original profile.", "The 1495-example development set was already exposed. This single fixed24-update pilot is not independent generalization, an architecture comparison, or a matched time-to-quality experiment.", "The implementation uses analytic field derivatives evaluated along a numerical primal, with the finite Taylor-branch caveat in the frozen TRAINABILITY.md. Qualification does not establish an exact global C2 theorem for the literal branch program."]
    return {"schema": "hcsn.reflected-network.saved-results-audit.v1", "consistency_passed": not a.failures, "checks": sum(a.counts.values()), "check_groups": dict(a.counts), "check_count_meaning": "One composite check per distinct FD/evaluation row; one full166-coordinate vector check per SGD update; separate provenance/schedule/summary comparisons. This is not an independent statistical sample count.", "unexpected_inconsistencies": a.failures, "result_archive": identity, "archive_manifest": manifest, "frozen_source": frozen, "current_checkout_source_observations": current_source, "initializer_source": initializer_source, "old_checkpoint_optional_check": old_model, "source_commit": execution["source_commit"], "whole_network_qualification": {"summary": qs, "recomputed_maximum_scaled_error": whole_max, "maximum_by_block": whole_by_block, "saved_gradient_coordinates": 566, "final_time_input_gradient_zero": True}, "local_qualification": {"summary": local, "recomputed_maximum_scaled_error": local_max, "maximum_by_kind": local_by_kind}, "evaluations": evaluations, "paired_changes": changes, "training": {"summary": ps, "initial_parameter_sha256": digest(packed(initial)), "final_parameter_sha256": digest(packed(final)), "initial_parameter_l2": norm(initial), "final_parameter_l2": norm(final), "total_parameter_delta_l2": norm(delta), "parameter_blocks": block_changes, "steps": update_detail, "training_sample_indices": all_samples, "all3984_SGD_coordinates_reconstructed_exactly": all(x["exact_SGD_bytes"] for x in update_detail)}, "work": work, "costs": {"phases": phases, "phase_wall_sum": phase_wall, "phase_cpu_sum": sum(x["cpu_seconds"] for x in phases), "executor_wall_before_archive": execution["executor_wall_seconds_before_archive"], "executor_wall_through_archive": identity["executor_wall_seconds_through_archive"], "archive_wall_seconds": identity["archive_wall_seconds"], "formatting_outside_executor": formatting, "formatting_wall_sum": sum(x["wall_seconds"] for x in formatting), "nested_training_wall_seconds": float(ps["training_seconds"]), "parent_qualification_reused_not_rerun": {"archive_sha256": PARENT_SHA, "phases": parent_execution["phases"], "current_repeated_parent_work": 0}, "initial_model_training_cost": None, "unmeasured_preparation_transport_wall": None, "nested_timers_not_added_twice": True}, "scope_limits": limits, "original_execution_unchanged": all(sha(e / name) == value for name, value in before.items()), "audit_execution": {"script_sha256": sha(Path(__file__)), "wall_seconds_before_report_write": time.perf_counter()-started, "cpu_seconds_before_report_write": time.process_time()-cpu, "python": sys.version}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repo-root", type=Path)
    args = parser.parse_args()
    bundle, output = args.bundle.resolve(), args.output_dir.resolve()
    if output == bundle or bundle in output.parents:
        raise ValueError("audit output must be outside immutable bundle")
    target = output / "SAVED_RESULTS_AUDIT.json"
    if target.exists() or target.is_symlink():
        raise FileExistsError("audit report already exists")
    report = audit(bundle, args.repo_root.resolve() if args.repo_root else None)
    output.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+"\n")
    print(json.dumps({"checks": report["checks"], "check_groups": report["check_groups"], "inconsistencies": report["unexpected_inconsistencies"], "evaluations": report["evaluations"], "sha256": sha(target)}, indent=2))
    return 0 if report["consistency_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
