#!/usr/bin/env python3
"""Audit explicitly requested priority-recovery evidence without running models.

Core retains provider-bound reported JSON only. Primary/finite/full preserve the
original 18-cell validation-selection protocol and numeric tolerances. Missing
unrequested weights or finite arrays remain manifest metadata references.
No .pt file is deserialized and no optimizer-vector replay is claimed.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import sys
import time
import types

import numpy as np

EVIDENCE_SHA = "f25e391d67efa627309bdac2535d6493c0eb7a7fc69b82cb6e1781349609c8ac"


def load_evidence_support():
    path = Path(__file__).resolve().with_name("priority_science_evidence.py")
    with path.open("rb") as stream:
        raw = stream.read(128 * 1024 + 1)
    if len(raw) > 128 * 1024 or hashlib.sha256(raw).hexdigest() != EVIDENCE_SHA:
        raise ValueError("priority evidence support source identity mismatch")
    name = "_ndu_priority_evidence_" + EVIDENCE_SHA[:16]
    if name in sys.modules:
        raise ValueError("priority evidence support module was already injected")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    try:
        exec(compile(raw, str(path), "exec"), module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    return module


support = load_evidence_support()
EvidenceTree, SCOPES = support.EvidenceTree, support.SCOPES
m, METRICS_SOURCE = support.pinned_module("science_metrics.py", support.METRICS_SHA)

SCIENCE = "ndu-generator-step-projection-20261215-v1"
COMMIT = "0258ddd19087b9b55c33b6df80abd253eb3ccf2c"
SOURCE_MANIFEST = "12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7"
OUT = "outputs/step_projection/"
SEEDS, MODES, ARMS = (11, 23, 37), ("hepta", "ordinary"), ("native", "factor", "factor_projected")
APPLY = {"native": "primary", "factor": "mixed", "factor_projected": "projected"}
EPOCHS, CANDIDATES, DIAGNOSTICS = 20, (0, 5, 10, 15, 20), (1, 80, 160, 240, 320)
PINS = {
 "runner": ("run_generator_step_projection.py", 27393, "527c5e06ec502814a62fb5e3fce1537733879acb1e8cde706ff86da6da498f3e"),
 "contract": ("projection_contract.py", 4718, "cd730e1ccc81f5d620b4ebbbc271b3960fc654baffa161419a38f3fa3c7150a2"),
 "base": ("run_neural_portfolio.py", 19981, "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"),
 "helper": ("legacy_generator_repair.py", 47643, "1b9fc429d1c57f712790f743b56057157ff509f80a3160d914ff30f8b6ab2563"),
 "projection": ("step_projection.py", 9698, "65ca4743a3ec350d7e81b32fee4287a89d0a4a7d8471d7afbf40124c3bc360c1"),
 "train": ("train_projection.py", 10949, "0978083012220e1b8ce49a604f721153befa6e1e9d27a9e5f287082c68a2626b"),
 "preflight": ("preflight_projection.py", 7796, "a35571c22bb05be0fc46b079dff6bc5905e8415216ba569b54a1f1bc8a6e42b9"),
 "protocol": ("PROTOCOL.md", 15037, "32c5b7e28e8e4bbf8db328af90fddc97a1634cd8596b2f3568003abd4473c04d"),
}
CAP = 512 * 1024 * 1024
need = m.need


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs(values):
    out = {}
    for key, value in values:
        need(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def parse(raw):
    value = json.loads(raw, object_pairs_hook=pairs,
                       parse_constant=lambda x: (_ for _ in ()).throw(m.AuditError("nonfinite JSON")))
    def visit(v):
        if type(v) is float:
            need(math.isfinite(v), "nonfinite JSON number")
        elif isinstance(v, dict):
            for child in v.values():
                visit(child)
        elif isinstance(v, list):
            for child in v:
                visit(child)
    visit(value)
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def expected_cost():
    updates, requests = 18*320, 18*20*4096
    forward, backward = requests*10512, requests*(17952+5664)
    diagnostic = 18*5*3*256*10512
    evaluation = 18*(5+2)*1024*10512
    baseline = 6*2*1024*10368
    return {
        "training_forward_dense_macs": forward, "training_backward_dense_macs": backward,
        "training_forward_backward_dense_macs": forward+backward,
        "finite_step_diagnostic_forward_macs": diagnostic,
        "candidate_and_selected_evaluation_forward_macs": evaluation,
        "original_heldout_baseline_forward_macs": baseline,
        "all_forward_dense_macs": forward+diagnostic+evaluation+baseline,
        "all_forward_backward_dense_macs": forward+backward+diagnostic+evaluation+baseline,
        "all_linear_calls": updates*19+18*5*3*19+18*7*4*19+6*2*4*18,
        "actual_model_updates": updates, "shadow_adamw_steps": 2*updates,
        "shadow_parameter_update_entries": 2*updates*10396,
        "actual_parameter_assignment_entries": updates*10396, "projection_vectors": updates,
        "projection_dimension": 10396, "runs": 18, "steps_per_run": 320,
    }


def check_cohort(records):
    expected = {(s, mode, arm) for s in SEEDS for mode in MODES for arm in ARMS}
    actual = [(v["seed"], v["mode"], v["arm"]) for v in records]
    need(len(records) == 18 and len(set(actual)) == 18 and set(actual) == expected, "cohort must be exactly 18 cells")
    for v in records:
        need(v["key"] == f"{v['seed']}_{v['mode']}_{v['arm']}", "cohort key mismatch")
        need(v.get("complete") is True and v.get("selection_complete") is True, "incomplete cell")
    return expected


def select_candidate(candidates):
    need(all(type(v["epoch"]) is int for v in candidates) and
         [v["epoch"] for v in candidates] == list(CANDIDATES), "candidate schedule mismatch")
    for v in candidates:
        u = v["summary"]["utility"]
        need(isinstance(u, (float, int)) and not isinstance(u, bool) and math.isfinite(u), "invalid select score")
    return max(candidates, key=lambda v: (v["summary"]["utility"], -v["epoch"]))


def event_order(events, selection_sha):
    need(all(type(v.get("seconds")) in (int, float) and math.isfinite(v["seconds"]) for v in events),
         "invalid event clock")
    need(all(a["seconds"] <= b["seconds"] for a, b in zip(events, events[1:])), "event clocks reversed")
    singleton = {}
    for name in ("all_training_complete", "measurement_dictionary_created_after_all_training", "selection_frozen"):
        ids = [i for i, v in enumerate(events) if v["name"] == name]
        need(len(ids) == 1, "missing or repeated event: " + name)
        singleton[name] = ids[0]
    finished = [(i, (v["seed"], v["mode"], v["arm"])) for i, v in enumerate(events)
                if v["name"] == "training_finished"]
    expected = {(s, mode, arm) for s in SEEDS for mode in MODES for arm in ARMS}
    need(len(finished) == 18 and {v for _, v in finished} == expected, "training event cohort")
    a, b, c = [singleton[k] for k in singleton]
    heldouts = [(i, v["split"]) for i, v in enumerate(events) if v["name"] == "heldout_data_constructed"]
    need(max(i for i, _ in finished) < a < b < c and len(heldouts) == 2
         and {v for _, v in heldouts} == {"test", "ood"} and c < min(i for i, _ in heldouts),
         "heldout created before whole-cohort selection freeze")
    need(events[c].get("sha256") == selection_sha, "selection event hash differs from frozen artifact")
    return {"training_finish_events": 18, "selection_precedes_both_heldouts": True,
            "selection_event_hash_matches_frozen_artifact": True}


def check_ledger(row, forward, training_forward, backward, calls):
    need(row["forward_dense_macs"] == forward and row["training_forward_dense_macs"] == training_forward
         and row["actual_reached_backward_dense_macs"] == backward
         and row["training_dense_macs"] == training_forward+backward and row["linear_calls"] == calls,
         "hook ledger mismatch")
    layers = list(row["layers"].values())
    need(sum(v["forward_macs"] for v in layers) == forward
         and sum(v["forward_calls"] for v in layers) == calls
         and sum(v["input_gradient_macs"]+v["weight_gradient_macs"] for v in layers) == backward,
         "layer ledger does not sum to reported work")


def audit_trace(rows, arm):
    need(len(rows) == 320, "training trace must have 320 rows")
    before, after, cosines, derived_step_cos = [], [], [], []
    corrections, fallbacks, activated = 0, 0, 0
    groups = {k: {"cosines": [], "mixed_extra_linearized_loss": []}
              for k in ("encoder_fuse", "core", "heads", "auxiliary")}
    for i, v in enumerate(rows, 1):
        need(all(type(v[k]) is int for k in ("step", "epoch", "batch")), "trace integer fields")
        need((v["step"], v["epoch"], v["batch"], v["applied"]) ==
             (i, (i-1)//16+1, (i-1)%16, APPLY[arm]), "step/epoch/batch/application mismatch")
        scalars = ("native_gradient_norm", "auxiliary_gradient_norm", "native_auxiliary_gradient_dot",
                   "native_auxiliary_gradient_cosine", "mixed_extra_linearized_loss",
                   "projected_extra_linearized_loss", "primary_linearized_loss", "mixed_linearized_loss",
                   "projected_linearized_loss", "primary_step_norm", "mixed_step_norm",
                   "mixed_extra_step_norm", "projection_coefficient", "primary_loss", "mean_utility")
        need(all(type(v[k]) in (int, float) and math.isfinite(v[k]) for k in scalars), "nonfinite trace")
        g, h = v["native_gradient_norm"], v["auxiliary_gradient_norm"]
        b, a = v["mixed_extra_linearized_loss"], v["projected_extra_linearized_loss"]
        need(g >= 0 and h >= 0 and a <= 0, "reported projected step violates half-space")
        need(type(v["projected"]) is bool and v["projected"] == (b > 0)
             and type(v["zero_native_gradient"]) is bool and v["zero_native_gradient"] == (g == 0),
             "projection activation flags")
        need(type(v["roundoff_corrections"]) is int and 0 <= v["roundoff_corrections"] <= 2
             and type(v["roundoff_fallback"]) is bool, "roundoff guard fields")
        need(type(v["cosine_defined"]) is bool and v["cosine_defined"] == (g > 0 and h > 0), "cosine definition flag")
        m.close(v["projection_coefficient"], max(b, 0)/(g*g) if g > 0 else 0, "projection coefficient",
                atol=1e-12, rtol=1e-10)
        for kind, extra in (("mixed", b), ("projected", a)):
            m.close(v[kind+"_linearized_loss"]-v["primary_linearized_loss"], extra, "linearized displacement identity",
                    atol=1e-12, rtol=1e-9)
        m.close(v["primary_loss"]+v["mean_utility"], 1., "native objective complement",
                atol=2e-6, rtol=0)
        for kind in ("primary", "mixed"):
            norm = v[kind+"_preclip_norm"]
            need(math.isfinite(norm) and norm >= 0, "preclip norm")
            m.close(v[kind+"_clip_coefficient"], min(1., 1./(norm+1e-6)), "clip coefficient")
        if v["cosine_defined"]:
            m.close(v["native_auxiliary_gradient_cosine"], v["native_auxiliary_gradient_dot"]/(g*h),
                    "gradient cosine", atol=1e-12, rtol=1e-9)
            cosines.append(v["native_auxiliary_gradient_cosine"])
        else:
            need(v["native_auxiliary_gradient_dot"] == 0 and v["native_auxiliary_gradient_cosine"] == 0,
                 "undefined cosine must have zero dot")
        need(set(v["groups"]) == set(groups), "gradient group set")
        group_g2 = group_h2 = group_dot = group_before = 0.
        for name, z in v["groups"].items():
            gg, hh = z["native_gradient_norm"], z["auxiliary_gradient_norm"]
            need(gg >= 0 and hh >= 0 and all(math.isfinite(float(x)) for x in z.values()), "group nonfinite/norm")
            group_g2 += gg*gg; group_h2 += hh*hh
            group_dot += z["gradient_dot"]; group_before += z["mixed_extra_linearized_loss"]
            if gg > 0 and hh > 0:
                groups[name]["cosines"].append(z["gradient_dot"]/(gg*hh))
            groups[name]["mixed_extra_linearized_loss"].append(z["mixed_extra_linearized_loss"])
        m.close([group_g2, group_h2, group_dot, group_before],
                [g*g, h*h, v["native_auxiliary_gradient_dot"], b], "group contributions",
                atol=1e-11, rtol=1e-8)
        need(v["groups"]["heads"]["auxiliary_gradient_norm"] == 0
             and v["groups"]["auxiliary"]["native_gradient_norm"] == 0, "declared gradient active set")
        p, q, d = v["primary_step_norm"], v["mixed_step_norm"], v["mixed_extra_step_norm"]
        need(min(p, q, d) >= 0, "step norms")
        if p > 0 and q > 0:
            value = (p*p+q*q-d*d)/(2*p*q)
            need(-1-1e-7 <= value <= 1+1e-7, "norm-derived step cosine infeasible")
            derived_step_cos.append(value)
        if v["roundoff_fallback"]:
            need(a == 0, "fallback-to-primary residual")
        before.append(b); after.append(a)
        corrections += v["roundoff_corrections"]; fallbacks += int(v["roundoff_fallback"])
        activated += int(v["projected"])

    def stats(values):
        return {"n": len(values), "min": min(values), "mean": float(np.mean(values)), "max": max(values)} if values else {"n": 0}
    return {
        "rows_checked": len(rows), "actual_updates_reported": 320, "shadow_steps_expected": 640,
        "reported_halfspace_violations": 0, "projection_activated_batches": activated,
        "roundoff_corrections_total": corrections, "roundoff_fallback_batches": fallbacks,
        "mixed_extra_linearized_loss": stats(before), "projected_extra_linearized_loss": stats(after),
        "native_auxiliary_gradient_cosine": stats(cosines),
        "primary_mixed_step_cosine_derived_only_from_reported_norms": stats(derived_step_cos),
        "groups": {k: {"gradient_cosine_derived_from_reported_group_dot_norms": stats(v["cosines"]),
                       "mixed_extra_linearized_loss": stats(v["mixed_extra_linearized_loss"])} for k, v in groups.items()},
        "independent_parameter_vector_replay": False,
        "group_parameter_step_cosines_available": False,
        "scope": "All recorded scalar identities checked; actual vectors and shadow moments reside only in .pt witnesses.",
    }


def audit(root, transport_report, transport_sha, *, scope, transport_id, wrapper_sha,
          anchors, inventory_path, base_manifest_path):
    started = time.perf_counter()
    out = {
        "schema": "hepta-priority-step-projection-science-audit-v1", "scope_audit_complete": False,
        "requested_scope": scope, "independent_metrics_verified": False,
        "finite_diagnostics_verified": False, "old_protocol_evidence_complete": False,
        "all167_original_scientific_file_bytes_rehashed": False, "science_arrays_examined": False,
        "science_array_read_attempted": False,
        "science_arrays_examined_semantics": "First NPZ loaded successfully; failed attempts are separately recorded.",
        "scientific_request_id": SCIENCE, "frozen_commit": COMMIT,
        "primary_endpoint_protocol": "original independent-selection chosen epoch; earliest exact tie",
        "final_epoch_sensitivity": {"epoch": 20, "available_cells": [], "missing_cells": []},
        "cells": [], "baselines": [], "paired_contrasts": [], "failure": None,
        "torch_pickle_deserialization_performed": False, "scientific_source_executed": False,
        "optimizer_vector_replay_performed": False, "runtime_release_verified_by_this_audit": False,
        "numerical_tolerances": {"atol": m.ATOL, "rtol": m.RTOL},
    }
    try:
        tree = EvidenceTree(root, transport_report, transport_sha, scope=scope, transport_id=transport_id,
                            wrapper_sha=wrapper_sha, anchors=anchors, inventory_path=inventory_path,
                            base_manifest_path=base_manifest_path)
        tree.metrics = m
        tree.source_observations.update({"science_metrics.py": METRICS_SOURCE,
            "audit_priority_step_projection.py": tree.observe_source(Path(__file__))})
        out["transport_provenance"] = tree.provenance
        if scope == "core":
            out["core_reported_metadata"] = tree.core_report()
            tree.finish()
            out.update(scope_audit_complete=True, inputs_rehashed_after_audit=len(tree.used),
                       auditor_source_files=tree.source_observations)
            out["audit_elapsed_seconds"] = time.perf_counter()-started
            out["auditor_environment"] = {"python": sys.version.split()[0], "numpy": np.__version__}
            return out
        need(sha(tree.read("cloud_step_projection_bundle.py")) == wrapper_sha, "new wrapper source mismatch")
        source_raw = tree.read("sources/source_manifest.json")
        need(sha(source_raw) == SOURCE_MANIFEST, "source manifest identity")
        sources = parse(source_raw)
        need(set(sources["sources"]) == set(PINS), "source roles")
        for role, (name, size, digest) in PINS.items():
            need(sources["sources"][role]["file"] == name and sources["sources"][role]["bytes"] == size
                 and sources["sources"][role]["sha256"] == digest, "source manifest pin")
            raw = tree.read("sources/"+name)
            need(len(raw) == size and sha(raw) == digest, "frozen scientific source mismatch")
        result = tree.js(OUT+"result.json")
        manifest = tree.js(OUT+"artifact-manifest.json")
        need(result["protocol"] == "generator-step-projection-v1" and result["complete"] is True
             and manifest["complete"] is True and manifest["request_id"] == SCIENCE
             and not result.get("unhashed_artifact_names") and not manifest.get("unhashed_artifact_names"),
             "original science is incomplete")
        tree.bind_scientific_manifest(manifest)
        need(result["sources"] == sources and result["source_manifest_sha256"] == SOURCE_MANIFEST,
             "result source binding")
        contract = result["contract"]
        need(sha(canonical(contract)) == result["contract_sha256"], "contract hash")
        for name, expected in (("base_seeds", list(SEEDS)), ("modes", list(MODES)), ("arms", list(ARMS)),
                               ("applied_candidate", APPLY), ("epochs", 20), ("batch", 256),
                               ("candidate_epochs", list(CANDIDATES)), ("finite_step_diagnostic_steps", list(DIAGNOSTICS)),
                               ("shadow_mixed_lambda", .25), ("clip_norm", 1.)):
            need(contract[name] == expected, "contract field: "+name)
        cost = expected_cost()
        need(contract["planned_cost"] == result["planned_cost"] == cost, "planned work")
        need(all(type(value) is int and value == cost[name] for name, value in result["actual_cost"].items()),
             "actual aggregate work")
        required_actual = set(cost) - {"training_forward_backward_dense_macs", "finite_step_diagnostic_forward_macs",
                                     "candidate_and_selected_evaluation_forward_macs", "original_heldout_baseline_forward_macs"}
        need(set(result["actual_cost"]) == required_actual, "actual work field set")
        executed = result["all_executed_hook_cost"]
        need(executed == {"forward_dense_macs": cost["all_forward_dense_macs"],
                          "backward_dense_macs": cost["training_backward_dense_macs"],
                          "linear_calls": cost["all_linear_calls"]}, "all executed hooks")
        need(result["test_evaluated"] is True and result["test_generated"] is True and result["ood_generated"] is True,
             "heldout completion")
        need(result["old_heldout_arrays_opened"] is False and result["dictionary_used_for_generation"] is False
             and result["critic_reused"] is False, "frozen no-reuse flags")
        check_cohort(result["runs"])
        out["event_checks"] = event_order(result["events"], result["selection_freeze"]["sha256"])
        runtime = result["runtime"]
        need("T4" in runtime["device"] and runtime["dtype"] == "float32" and runtime["tf32"] is False
             and runtime["threads"] == 1 and runtime["deterministic"] is True, "frozen runtime contract")
        need(0 <= result["scientific_elapsed_seconds"] <= result["source_elapsed_seconds"] <= 480,
             "source completion time bound")
        out["runtime_reported"] = runtime
        out["time_and_memory_reported"] = {k: result.get(k) for k in
            ("source_elapsed_seconds", "scientific_elapsed_seconds", "cpu_process_seconds",
             "finalization_elapsed_seconds", "peak_cuda_allocated_bytes", "peak_cuda_reserved_bytes")}
        out["actual_work_reported_and_arithmetically_checked"] = result["actual_cost"]
        preflight = tree.js(tree.reference(result["engineering_preflight"]))
        need(preflight["complete"] is True, "engineering preflight not complete")
        out["science_array_read_attempted"] = True
        dictionary_arrays = tree.npz(result["semantic_templates"])
        out["science_arrays_examined"] = True
        dictionary = m.check_dictionary(dictionary_arrays)
        data, targets, factors = {}, {}, {}
        for split, n in (("train", 4096), ("select", 1024), ("test", 1024), ("ood", 1024)):
            data[split] = tree.npz(result["data_artifacts"][split])
            targets[split], factors[split] = m.check_data(data[split], dictionary, split, n)
        permutations = tree.npz(result["permutations"])
        need(set(permutations) == {"seed_"+str(s) for s in SEEDS}, "permutation cohort")
        for array in permutations.values():
            need(array.shape == (20, 4096) and array.dtype.kind in "iu", "permutation shape/type")
            for row in array:
                m.exact(np.sort(row), np.arange(4096), "invalid batch permutation")
        freeze = tree.js(tree.reference(result["selection_freeze"]))
        need(freeze["all_training_complete"] is True and freeze["test_or_ood_generated"] is False
             and freeze["contract_sha256"] == result["contract_sha256"]
             and freeze["source_manifest_sha256"] == SOURCE_MANIFEST, "selection freeze contract")
        choices = {v["key"]: v for v in freeze["choices"]}
        need(len(freeze["choices"]) == len(choices) == 18
             and set(choices) == {v["key"] for v in result["runs"]}, "selection freeze cohort")
        out["selection_freeze_evidence"] = result["selection_freeze"]
        initial, heldout_values = {}, {}
        for record in result["runs"]:
            key, seed, mode, arm = record["key"], record["seed"], record["mode"], record["arm"]
            cell = {"key": key, "seed": seed, "mode": mode, "arm": arm,
                    "requested_scope": scope, "audit_complete": False}
            out["cells"].append(cell)
            need(record["actual_updates"] == record["actual_updates_completed"] == 320
                 and record["shadow_adamw_steps"] == 640 and record["trainable_parameters"] == 10396
                 and record["applied_candidate"] == APPLY[arm], "trajectory update counts")
            need(record["first_batch_reached_cost"] ==
                 {"forward_dense_macs": 256*10512, "training_dense_macs": 256*34128, "linear_calls": 19},
                 "first reached batch ledger")
            check_ledger(record["hook_ledger"], (81920+3840)*10512, 81920*10512,
                         81920*(17952+5664), (320+15)*19)
            names = record["trainable_names"]
            need(len(names) == len(set(names)) and set(record["gradient_masks"]) == set(names), "gradient name set")
            for name, mask in record["gradient_masks"].items():
                need(mask["native_non_none"] is True
                     and mask["auxiliary_non_none"] == (not name.startswith("generator.heads.")),
                     "gradient connectivity mask")
            for field in ("trace", "selection_evidence"):
                tree.reference(record[field])
            for field, prefix in (("weights", "weights"), ("witnesses", "step_witnesses")):
                need(record[field]["file"] == f"{prefix}_{key}.pt", "wrong cell checkpoint/witness reference")
                if scope == "full":
                    cell[field+"_bytes"] = tree.hash_reference(record[field])
                else:
                    tree.reference(record[field], required=False)
            need(record["finite_step_raw"]["file"] == f"finite_step_raw_{key}.npz"
                 and result["finite_step_diagnostics"][key]["evidence"]["file"] == f"finite_step_decoded_{key}.npz",
                 "wrong cell finite diagnostic reference")
            if scope == "primary":
                tree.reference(record["finite_step_raw"], required=False)
                tree.reference(result["finite_step_diagnostics"][key]["evidence"], required=False)
            trace = tree.js(tree.reference(record["trace"]))
            need(trace["complete"] is True, "incomplete training trace")
            cell["training_trace"] = audit_trace(trace["rows"], arm)
            cell["training_trace_evidence"] = record["trace"]
            cell["elapsed_seconds_reported"] = record["elapsed_seconds"]
            candidates = record["selection_candidates"]
            chosen = select_candidate(candidates)
            need(record["selected_epoch"] == chosen["epoch"], "selection not frozen max/earliest")
            selected = tree.npz(record["selection_evidence"])
            selection_reports = []
            for candidate in candidates:
                epoch = candidate["epoch"]
                values = m.subset(selected, "epoch_"+str(epoch))
                measured, _ = m.audit_outputs(values, targets["select"], factors["select"], dictionary)
                m.compare_summary(candidate["summary"], measured["saved_output_metrics_recomputed"], "select summary")
                check_ledger(candidate["execution"], 1024*10512, 0, 0, 4*19)
                selection_reports.append({"epoch": epoch, **measured})
                if epoch == 0:
                    identity = (seed, mode)
                    sample = {k: values[k] for k in ("root_z", "aux_logits", "prediction_0", "prediction_1",
                                                    "prediction_2", "prediction_3")}
                    if identity in initial:
                        for name in sample:
                            m.exact(sample[name], initial[identity][name], "arms differ at epoch zero")
                    else:
                        initial[identity] = sample
            choice = choices[key]
            need(choice["epoch"] == chosen["epoch"]
                 and choice["scores"] == [{"epoch": v["epoch"], "utility": v["summary"]["utility"]} for v in candidates]
                 and choice["generator_sha256"] == chosen["generator_sha256"]
                 and choice["auxiliary_sha256"] == chosen["auxiliary_sha256"]
                 and choice["weights_sha256"] == record["weights"]["sha256"], "freeze/candidate binding")
            final = next(v for v in candidates if v["epoch"] == 20)
            need(final["generator_sha256"] == record["final_generator_sha256"]
                 and final["auxiliary_sha256"] == record["final_auxiliary_sha256"], "final-epoch state metadata")
            cell.update(selected_epoch=chosen["epoch"], selection_candidates=selection_reports,
                        heldout={}, final_epoch_20_heldout_available=(chosen["epoch"] == 20))
            for split in ("test", "ood"):
                info = record["evaluation"][split]
                measured, values = m.audit_outputs(tree.npz(info["evidence"]), targets[split], factors[split], dictionary)
                m.compare_summary(info["summary"], measured["saved_output_metrics_recomputed"], "heldout summary")
                check_ledger(info["execution"], 1024*10512, 0, 0, 4*19)
                cell["heldout"][split] = {"evaluated_epoch": chosen["epoch"], "evidence": info["evidence"], **measured}
                heldout_values[(seed, mode, arm, split)] = {
                    k: values[k] for k in ("utility", "all4correct", "all4agree", "modality_correct",
                                          "modality_factor_correct", "aux_factor_correct")}
            (out["final_epoch_sensitivity"]["available_cells"] if chosen["epoch"] == 20
             else out["final_epoch_sensitivity"]["missing_cells"]).append(key)
            if scope in ("finite", "full"):
                raw = tree.npz(record["finite_step_raw"])
                decoded = tree.npz(result["finite_step_diagnostics"][key]["evidence"])
                recorded_diagnostics = result["finite_step_diagnostics"][key]["rows"]
                need([v["step"] for v in recorded_diagnostics] == list(DIAGNOSTICS), "finite diagnostic schedule")
                finite = []
                for saved in recorded_diagnostics:
                    step = saved["step"]
                    epoch, batch = (step-1)//16, (step-1)%16
                    idx = permutations["seed_"+str(seed)][epoch, batch*256:(batch+1)*256]
                    reports, original_summaries = {}, {}
                    for kind in ("before", "primary", "mixed", "projected"):
                        label = f"s{step:04d}_{kind}"
                        part, measured_part = m.subset(raw, label), m.subset(decoded, label)
                        m.exact(part["indices"], idx, "finite diagnostic batch identity")
                        m.exact(part["factors"], factors["train"][idx], "finite diagnostic truth")
                        for name in set(part) & set(measured_part):
                            m.exact(part[name], measured_part[name], "finite raw/decoded overlap")
                        measured, _ = m.audit_outputs({**part, **measured_part},
                                                     [v[idx] for v in targets["train"]],
                                                     factors["train"][idx], dictionary, full=False)
                        original_summaries[kind] = measured["saved_output_metrics_recomputed"]
                        m.compare_summary(saved["candidates"][kind], original_summaries[kind], "finite summary")
                        reports[kind] = measured
                    deltas, independent_deltas = {}, {}
                    for left, right in (("primary", "before"), ("mixed", "before"), ("projected", "before"),
                                        ("mixed", "primary"), ("projected", "primary"), ("projected", "mixed")):
                        label = left+"_minus_"+right
                        a, b = original_summaries[left], original_summaries[right]
                        delta = {"native_loss": b["utility"]-a["utility"], "all4correct": a["all4correct"]-b["all4correct"]}
                        m.compare_summary(saved["deltas"][label], delta, "finite deltas")
                        deltas[label] = delta
                        a = reports[left]["independent_float64_metrics"]
                        b = reports[right]["independent_float64_metrics"]
                        independent_deltas[label] = {"native_loss": b["utility"]-a["utility"],
                                                      "all4correct": a["all4correct"]-b["all4correct"]}
                    finite.append({"step": step, "candidates": reports,
                                   "saved_float32_measurement_deltas_recomputed": deltas,
                                   "independent_float64_deltas": independent_deltas})
                cell["finite_step_diagnostics"] = finite
                cell["finite_step_summary"] = {
                    "diagnostic_batches": 5,
                    "projected_native_loss_regressions_vs_primary_float64": sum(
                        v["independent_float64_deltas"]["projected_minus_primary"]["native_loss"] > 0 for v in finite),
                    "projected_joint_correctness_regressions_vs_primary_float64": sum(
                        v["independent_float64_deltas"]["projected_minus_primary"]["all4correct"] < 0 for v in finite),
                    "loss_based_backtracking_policy_present": False,
                    "scope": "Observed finite steps on five training batches; these do not guarantee heldout improvement.",
                }
            else:
                cell["finite_step_diagnostics_status"] = {
                    "verified": False, "reason": "outside explicitly requested primary scope",
                    "original_finite_evidence_requirement_waived": False}
            cell["audit_complete"] = True
        for seed in SEEDS:
            for mode in MODES:
                key = f"{seed}_{mode}"
                for split in ("test", "ood"):
                    info = result["original_baselines"][key][split]
                    measured, _ = m.audit_outputs(tree.npz(info["evidence"]), targets[split], factors[split],
                                                 dictionary, auxiliary=False)
                    m.compare_summary(info["summary"], measured["saved_output_metrics_recomputed"], "baseline summary")
                    check_ledger(info["execution"], 1024*10368, 0, 0, 4*18)
                    out["baselines"].append({"seed": seed, "mode": mode, "split": split, **measured})
        paired = tree.npz(result["paired_deltas"])
        actual_contrasts = result["paired_contrasts"]
        expected_contrasts = {(s, mode, split, left+"_minus_"+right)
                              for s in SEEDS for mode in MODES for split in ("test", "ood")
                              for left, right in (("factor", "native"), ("factor_projected", "factor"),
                                                  ("factor_projected", "native"))}
        need(len(actual_contrasts) == len(expected_contrasts) and
             {(v["seed"], v["mode"], v["split"], v["contrast"]) for v in actual_contrasts} == expected_contrasts,
             "paired contrast cohort")
        expected_array_keys = set()
        for saved in actual_contrasts:
            seed, mode, split, contrast = (saved[k] for k in ("seed", "mode", "split", "contrast"))
            left, right = contrast.split("_minus_")
            label = f"{seed}_{mode}_{split}_{contrast}"
            row = {"seed": seed, "mode": mode, "split": split, "contrast": contrast}
            for name, values in heldout_values[(seed, mode, left, split)].items():
                delta = values.astype("float64")-heldout_values[(seed, mode, right, split)][name].astype("float64")
                expected_array_keys.add(label+"__"+name)
                m.exact(paired[label+"__"+name], delta, "paired request array")
                mean = delta.mean(0)
                m.close(saved[name+"_delta"], mean, "paired summary", atol=1e-12, rtol=1e-12)
                row[name+"_delta"] = float(mean) if mean.ndim == 0 else mean.tolist()
            out["paired_contrasts"].append(row)
        need(set(paired) == expected_array_keys, "unexpected paired array")
        out["final_epoch_sensitivity"].update(
            complete=(not out["final_epoch_sensitivity"]["missing_cells"]),
            limitation="Missing epoch-20 heldout outputs require a separately labelled posthoc evaluation; original selected-epoch completion is unaffected.")
        tree.finish()
        out["inputs_rehashed_after_audit"] = len(tree.used)
        out["independent_limits"] = [
            "AdamW candidate vectors, moment histories, actual assignment equality and stored step-vector identities were not replayed because they are stored only in .pt witnesses.",
            "Scalar trace consistency and recorded half-space signs are checked; they are not an independent vector reconstruction.",
            "Group gradient cosines are derivable from stored group dot products and norms; group parameter-step cosines are not stored.",
            "The OOD support hole a=b=3 was already known; fresh samples do not create an unseen benchmark.",
            "Three seeds are training replication units. Requests, arms and neuron modes are paired and are not independent trained-model replications.",
            "Projection direction is not isolated from step shrinkage without a norm-matched control.",
        ]
        out.update(scope_audit_complete=True, independent_metrics_verified=True,
                   finite_diagnostics_verified=scope in ("finite", "full"),
                   old_protocol_evidence_complete=(scope == "full"),
                   all167_original_scientific_file_bytes_rehashed=(scope == "full"))
        out["metadata_reference_only"] = tree.metadata_only
        out["auditor_source_files"] = tree.source_observations
        out["scope_file_counts"] = {"requested": len(tree.science.tiers[scope]),
            "rehashed": len(set(tree.science.tiers[scope]) & set(tree.used)),
            "original_scientific_full": 167}
        out["scope_limit"] = ("All requested bytes were rehashed; full .pt vector/optimizer replay is still absent."
                              if scope == "full" else
                              "Unrequested tiers remain metadata references. The original full evidence requirement is not waived.")
    except Exception as exc:
        out["failure"] = {"type": type(exc).__name__, "message": str(exc)}
    out["audit_elapsed_seconds"] = time.perf_counter()-started
    out["auditor_environment"] = {"python": sys.version.split()[0], "numpy": np.__version__}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True)
    parser.add_argument("--transport-report", required=True)
    parser.add_argument("--transport-report-sha256", required=True)
    parser.add_argument("--scope", choices=SCOPES, required=True)
    parser.add_argument("--transport-request-id", required=True)
    parser.add_argument("--wrapper-sha256", required=True)
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--base-manifest", required=True)
    for role in ("execute", "terminal", "manifest"):
        parser.add_argument("--"+role, required=True)
        parser.add_argument("--"+role+"-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    need(not output.exists() and output.absolute() == output.resolve(), "audit output must be new")
    anchors = {role: (getattr(args, role), getattr(args, role+"_sha256"))
               for role in ("execute", "terminal", "manifest")}
    report = audit(args.root, args.transport_report, args.transport_report_sha256,
                   scope=args.scope, transport_id=args.transport_request_id,
                   wrapper_sha=args.wrapper_sha256, anchors=anchors,
                   inventory_path=args.inventory, base_manifest_path=args.base_manifest)
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"scope_audit_complete": report["scope_audit_complete"],
                      "scope": report["requested_scope"], "cells": len(report["cells"]),
                      "independent_metrics_verified": report["independent_metrics_verified"],
                      "finite_diagnostics_verified": report["finite_diagnostics_verified"],
                      "old_protocol_evidence_complete": report["old_protocol_evidence_complete"],
                      "failure": report["failure"], "output": str(output)}, sort_keys=True))
    return 0 if report["scope_audit_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
