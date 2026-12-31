#!/usr/bin/env python3
"""Read saved artifacts only. No project import, RNG, model, native or provider call."""
import ast
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "inputs"
BELIEF = "research/hcsn_stem_weight_programming_20261231/evidence/belief-recovery-v2/"
NATIVE = "research/hcsn_stem_weight_programming_20261231/evidence/native/NATIVE_PUBLIC_RESULT.json"
SEMANTIC = "tools/hcsn/semantic_weight_compiler_20261231/artifacts/recovery_run02/results.json"
CHECKS = []


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def gitblob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def read(rel):
    return (INPUT / rel).read_bytes()


def parsed(rel):
    return json.loads(read(rel))


def check(name, passed, detail=None):
    CHECKS.append(dict(name=name, passed=bool(passed), detail=detail))


def fraction(value):
    return Fraction(str(value))


def sign(value):
    return 1 if value > 0 else -1


def decode_npy(raw):
    assert raw[:6] == b"\x93NUMPY"
    version = tuple(raw[6:8])
    assert version in ((1, 0), (2, 0))
    offset = 10 if version == (1, 0) else 12
    length = struct.unpack("<H" if offset == 10 else "<I", raw[8:offset])[0]
    header = ast.literal_eval(raw[offset:offset + length].decode("latin1").strip())
    assert set(header) == {"descr", "fortran_order", "shape"}
    assert header["fortran_order"] is False
    assert all(type(n) is int and 0 <= n <= 4096 for n in header["shape"])
    body = raw[offset + length:]
    width = {"<f4": 4, "|u1": 1}[header["descr"]]
    assert len(body) == math.prod(header["shape"]) * width
    return header, body


def weight_file(name, spec):
    path = INPUT / BELIEF / (name + ".npz")
    order = ("prior", "transition", "emission", "readout")
    arrays = {}
    with zipfile.ZipFile(path) as archive:
        assert sorted(archive.namelist()) == sorted(["metadata.npy"] + [n + ".npy" for n in order])
        assert all(x.file_size <= 4096 for x in archive.infolist())
        meta_header, meta_bytes = decode_npy(archive.read("metadata.npy"))
        assert meta_header["descr"] == "|u1"
        metadata = json.loads(meta_bytes)
        for item in order:
            header, body = decode_npy(archive.read(item + ".npy"))
            assert header["descr"] == "<f4"
            assert all(math.isfinite(x[0]) for x in struct.iter_unpack("<f", body))
            arrays[item] = (header, body)
    h = hashlib.sha256(b"hepta.numeric-belief-weights.v1")
    flat = b""
    for item in order:
        header, body = arrays[item]
        h.update(item.encode() + str((header["shape"], header["descr"])).encode() + body)
        flat += body
    actual = dict(artifact_sha256=sha(path.read_bytes()), raw_f32_sha256=sha(flat), identity=h.hexdigest())
    check("weights." + name, actual == spec and actual["identity"] == metadata["identity"]
          and len(flat) == 672, dict(**actual, parameters=len(flat)//4))
    return arrays, flat


def main():
    manifest = json.loads((ROOT / "FIXED_INPUT_MANIFEST.json").read_bytes())
    historical = json.loads((ROOT / "HISTORICAL_SOURCE_MANIFEST.json").read_bytes())
    mismatches = []
    for item in manifest["files"]:
        raw = read(item["path"])
        if (len(raw), sha(raw), gitblob(raw)) != (item["bytes"], item["sha256"], item["git_blob"]):
            mismatches.append(item["path"])
    check("fixed_git_blob_sha256_readback", not mismatches, dict(files=len(manifest["files"]), mismatches=mismatches))
    result = parsed(BELIEF + "RESULT.json")
    protocol = parsed(BELIEF + "PROTOCOL.json")
    prior_review = parsed(BELIEF + "INDEPENDENT_REVIEW.json")
    provenance = parsed(BELIEF + "BASELINE_PROVENANCE.json")
    baseline_manifest = parsed(BELIEF + "BASELINE_FILES.json")
    native = parsed(NATIVE)
    semantic = parsed(SEMANTIC)
    r5 = parsed("tools/hcsn/nonnegative_posterior_edit_20261230_r5/results/RECOVERY_OBSERVATIONS_V2.json")

    check("protocol_result_byte_binding", sha(read(BELIEF + "PROTOCOL.json")) == result["protocol_sha256"]
          == prior_review["file_sha256"]["PROTOCOL.json"])
    check("result_prior_review_byte_binding", sha(read(BELIEF + "RESULT.json")) == prior_review["file_sha256"]["RESULT.json"])
    check("provenance_sidecar_binding", sha(read(BELIEF + "BASELINE_PROVENANCE.json"))
          == prior_review["source_binding"]["provenance_correction_sidecar"]["sidecar_sha256"])
    check("historical_manifest_binding", sha(read(BELIEF + "BASELINE_FILES.json")) == provenance["manifest_sha256"])
    source_mismatches = []
    for name, expected in protocol["source_hashes"].items():
        if sha(read("tools/hcsn/numeric_belief_20261231/" + name)) != expected:
            source_mismatches.append(name)
    check("numeric_source_identity", not source_mismatches, dict(files=len(protocol["source_hashes"]), mismatches=source_mismatches))
    source_mismatches = []
    for name, expected in native["artifacts"]["source_files"].items():
        raw = read("tools/hcsn/numeric_belief_native_20261231/" + name)
        if (len(raw), sha(raw)) != (expected["bytes"], expected["sha256"]):
            source_mismatches.append(name)
    check("native_source_identity", not source_mismatches, dict(files=len(native["artifacts"]["source_files"]), mismatches=source_mismatches))
    check("semantic_operator_source_identity", all(sha(read(v["path"])) == v["sha256"] for v in semantic["sources"].values()), dict(files=len(semantic["sources"])))

    historic_mismatches = []
    for item in historical["files"]:
        raw = (ROOT / "historical_source" / item["path"]).read_bytes()
        if (sha(raw), gitblob(raw)) != (baseline_manifest["files"][item["path"]], item["git_blob"]):
            historic_mismatches.append(item["path"])
    counts = Counter(Path(p).suffix for p in baseline_manifest["files"])
    check("102_historical_files_pinned_readback", historical["commit"] == baseline_manifest["commit"]
          == protocol["source_commit_for_historical_baselines"] == provenance["historical_commit"]
          and len(historical["files"]) == len(baseline_manifest["files"]) == 102 and not historic_mismatches,
          dict(commit=historical["commit"], files=102, extensions=dict(counts), mismatches=historic_mismatches))
    scaffold = {x["path"]: x["sha256"] for x in provenance["local_import_scaffolding"]}
    expected_py = {p: v for p, v in baseline_manifest["files"].items() if p.endswith(".py")}
    check("98_git_python_plus_2_local_empty_markers", len(expected_py) == 98 and len(scaffold) == 2
          and all(v == sha(b"") for v in scaffold.values())
          and not (set(scaffold) & set(baseline_manifest["files"]))
          and protocol["baseline_source_hashes"] == dict(expected_py, **scaffold))

    records, raw_hashes = {}, {}
    for name in ("INPUTS", "BASELINES", "EPISODES"):
        raw = gzip.decompress(read(BELIEF + name + ".jsonl.gz"))
        raw_hashes[name] = dict(bytes=len(raw), sha256=sha(raw))
        check("raw_hash." + name, sha(raw) == prior_review["file_sha256"][name + ".jsonl"])
        records[name] = [json.loads(line) for line in raw.splitlines()]
    inputs, baselines, episodes = (records[n] for n in ("INPUTS", "BASELINES", "EPISODES"))
    check("raw_lengths_and_input_identity", len(inputs) == len(baselines) == len(episodes) == result["episodes"] == 1536
          and raw_hashes["INPUTS"]["sha256"] == result["input_sha256"])
    scenario_index = {s[0]: (i, s) for i, s in enumerate(protocol["scenarios"])}
    pairs = defaultdict(list)
    totals = defaultdict(Counter)
    issues = []
    repairs = Counter()
    regressions = Counter()
    unknown_differences = []
    unknown_decision_mismatch = []
    actor_keys = set(episodes[0]["scores"])
    historic_calls = 0
    for index, (x, old, row) in enumerate(zip(inputs, baselines, episodes)):
        group, scenario = scenario_index[x["group"]]
        if ({k: row[k] for k in x} != x or len(x["observations"]) != scenario[1]
            or set(x["observations"]) - {"+", "-"}
            or x["seed"] != protocol["seed_base"] + 100000 * group + x["pair"]
            or not 0 <= x["pair"] < protocol["independent_pairs_per_family"]
            or x["mirror"] not in (-1, 1) or x["label"] not in (-1, 1)):
            issues.append([index, "input_projection_or_schedule"])
        if (old["input_sha256"] != sha(x["observations"].encode())
            or any(row["scores"].get(a) != v for a, v in old["scores"].items())):
            issues.append([index, "baseline_binding"])
        if (set(row["scores"]) != actor_keys or not all(math.isfinite(v) for v in row["scores"].values())
            or not all(math.isfinite(v) and v >= 0 for v in row["numeric_next_log_loss"].values())):
            issues.append([index, "score_contract"])
        for actor, score in row["scores"].items():
            totals[x["group"]][actor] += int(sign(score) == x["label"])
        base_ok = sign(row["scores"]["numeric_base"]) == x["label"]
        edit_ok = sign(row["scores"]["numeric_h25"]) == x["label"]
        repairs[x["group"]] += int(edit_ok and not base_ok)
        regressions[x["group"]] += int(base_ok and not edit_ok)
        if sign(row["scores"]["numeric_base"]) != sign(row["scores"]["unknown_bayes"]):
            unknown_decision_mismatch.append(index)
        unknown_differences.append(abs(row["scores"]["numeric_base"] - row["scores"]["unknown_bayes"]))
        historic_calls += old["core_calls"]
        if old["core_calls"] != 2 * (len(x["observations"]) + 1):
            issues.append([index, "historical_core_call_schedule"])
        pairs[(x["group"], x["pair"])].append(x)
    mirror_issues = []
    for key, values in pairs.items():
        by_mirror = {v["mirror"]: v for v in values}
        if len(values) != 2 or set(by_mirror) != {-1, 1}:
            mirror_issues.append(key)
            continue
        a, b = by_mirror[1], by_mirror[-1]
        if (a["seed"] != b["seed"] or a["label"] != -b["label"]
            or a["observations"].translate(str.maketrans("+-", "-+")) != b["observations"]):
            mirror_issues.append(key)
    check("all_saved_episode_and_baseline_bindings", not issues, dict(records=len(episodes), issues=issues))
    check("exact_mirror_pairs_and_independent_seed_count", not mirror_issues and len(pairs) == 768
          and len({x["seed"] for x in inputs}) == 768
          and all(sum(k[0] == g for k in pairs) == 128 for g in scenario_index), dict(pairs=len(pairs), issues=mirror_issues))
    check("all_actor_family_counts", {g: dict(v) for g, v in totals.items()} == result["counts_by_family"],
          dict(families=len(totals), actors=len(actor_keys), actor_family_cells=len(totals)*len(actor_keys)))
    check("18_recorded_historical_count_references", all(
        [totals[g][n] for n in ("hcsn_fast", "numeric_base", "numeric_h25")] == expected
        for g, expected in protocol["original_counts_from_observed_tool_output"].items()))
    rows, gates = [], {}
    for name in ("numeric_base", "numeric_h25"):
        deltas = {g: Fraction(100 * (t[name] - t["hcsn_fast"]), 256) for g, t in totals.items()}
        check("declared_deltas." + name, all(v == fraction(result["changes_pp_vs_hcsn_fast"][name][g]) for g, v in deltas.items()))
        gates[name] = all(v >= (5 if g.startswith("static") else -2) for g, v in deltas.items())
        for g, v in deltas.items():
            rows.append(dict(candidate=name, family=g, successful=totals[g][name], baseline_successful=totals[g]["hcsn_fast"],
                             denominator=256, delta_pp=str(v), gate_minimum_pp=5 if g.startswith("static") else -2,
                             family_gate_passed=v >= (5 if g.startswith("static") else -2)))
    check("original_finite_quality_gates_preserved", gates == result["finite_quality_gate"] == {"numeric_base": False, "numeric_h25": False})
    check("hazard_edit_repairs_regressions", sum(repairs.values()) == prior_review["hazard_edit"]["repairs_records"] == 8
          and sum(regressions.values()) == prior_review["hazard_edit"]["regressions_records"] == 8)
    check("unknown_bayes_decision_equality_only", not unknown_decision_mismatch
          and max(unknown_differences) == result["old_vs_q16_maximum_score_difference"]
          == prior_review["base_vs_unknown_bayes"]["maximum_absolute_score_difference"],
          dict(decisions=len(episodes), max_score_difference=max(unknown_differences)))
    scheduled_numeric = sum(2 * len(x["observations"]) for x in inputs) + sum(
        len(x["observations"]) for i, x in enumerate(inputs) if i % 64 == 0)
    check("saved_logical_call_accounting", historic_calls == result["historical_forward_calls"] == 248832
          and scheduled_numeric == result["numeric_forward_calls"] == 247680
          and sum(i % 64 == 0 for i in range(len(inputs))) == result["division_checked_episodes"] == 24)
    check("recovery_scope_not_new_samples_or_adoption", result["new_independent_samples"] == protocol["new_independent_samples"] == 0
          and result["recovery_validation"] is True and protocol["original_raw_files_recovered"] is False
          and result["production_adoption"] is False and result["gradient_steps"] == result["optimizer_steps"] == 0)
    check("elapsed_contains_baseline", 0 <= result["baseline_seconds"] <= result["elapsed_seconds"])

    base_arrays, base_flat = weight_file("numeric_base", protocol["models"]["numeric_base"])
    edit_arrays, edit_flat = weight_file("numeric_h25", protocol["models"]["numeric_h25"])
    changed = [i for i in range(len(base_flat)//4) if base_flat[4*i:4*i+4] != edit_flat[4*i:4*i+4]]
    check("actual_weight_edit_scope", changed == native["f32_edit"]["changed_word_indices"]
          == [36,37,38,39,52,53,54,55,68,69,70,71]
          and all(base_arrays[n][1] == edit_arrays[n][1] for n in ("prior","emission","readout")))
    check("native_and_task_model_identity_binding",
          native["f32_edit"]["base_model_id"] == protocol["models"]["numeric_base"]["identity"]
          and native["f32_edit"]["candidate_model_id"] == protocol["models"]["numeric_h25"]["identity"]
          and native["f32_edit"]["base_payload_sha256"] == sha(base_flat)
          and native["f32_edit"]["candidate_payload_sha256"] == sha(edit_flat))
    groups = native["calls"]["groups"]
    check("native_summary_call_arithmetic", sum(g["owned_native_calls"] for g in groups)
          == native["calls"]["total_new_owned_native_calls"] == 95
          and groups[0]["owned_native_calls"] == 60
          and groups[1]["p321_calls"] + groups[1]["q30_forward_calls"] == groups[1]["owned_native_calls"] == 35
          and native["calls"]["additional_frozen_admission_cases"] == 9
          and native["calls"]["admission_cases_included_in_owned_count"] is False)
    precision = native["finite_precision_check"]
    check("native_reported_finite_precision_gate", precision["integer_reference_mismatches"] == 0
          and fraction(precision["max_f64_abs_error"]) <= fraction(precision["f64_max_abs_error_gate"])
          and precision["latent_sign_disagreements"] == 0
          and precision["max_mass_deficit_units"] <= 2*12-1)
    check("native_summary_binding_and_release", native["state_binding"]["q30_owned_call_count_before_and_after_binding_rejections"] == [32,32]
          and native["state_binding"]["raw_kernel_contains_model_hash"] is False
          and native["state_binding"]["hashes_are_not_authentication"] is True
          and native["leases"]["all_closed"] is True and native["leases"]["checked_count"] == 3
          and all(x["closed"] and x["active_count"] == x["blocked_count"] == 0 for x in native["leases"]["checks"]))
    check("native_recovery_does_not_inherit_old_qualification", native["recovery"]["original_temporary_artifacts_lost"]
          and not native["recovery"]["prior_438_call_pass_inherited"]
          and not native["recovery"]["prior_35_call_artifacts_recreated"]
          and native["artifacts"]["q30_image_matches_historical_hash"] is False)

    semantic_issues, semantic_intervals, semantic_error_display_shortfalls = [], 0, []
    for case in semantic["cases"]:
        for index, key in enumerate(("x", "mu", "sigma", "delay")):
            if struct.pack(">f", case["stored_weights"][key]).hex() != case["f32_hex_bits"][index]:
                semantic_issues.append([case["name"], "f32_bits", key])
        for c in case["checks"]:
            if "stored_f32_target_abs_error" in c and fraction(c["stored_f32_target_abs_error"]) > fraction(c["budget"]):
                semantic_issues.append([case["name"], "f32_budget", c["kind"]])
            if "quadrature_vs_formula_abs" in c and fraction(c["quadrature_vs_formula_abs"]) > fraction(semantic["quadrature_vs_formula_tolerance"]):
                semantic_issues.append([case["name"], "recorded_quadrature", c["kind"]])
            if "status" in c and c["status"] != "passed":
                semantic_issues.append([case["name"], "stored_check_status", c["kind"]])
        for c in case["post_load_interval_checks"]:
            semantic_intervals += 1
            lo, hi, target, budget = (fraction(c[k]) for k in ("actual_lower","actual_upper","target","budget_lower"))
            error = max(abs(lo-target), abs(hi-target))
            if not (lo <= hi and error <= budget and fraction(c["error_upper"]) <= budget):
                semantic_issues.append([case["name"], "saved_interval_budget", c["quantity"]])
            if fraction(c["error_upper"]) < error:
                semantic_error_display_shortfalls.append(dict(case=case["name"], quantity=c["quantity"],
                    difference=str(error-fraction(c["error_upper"])), gate_still_passed=error <= budget))
        if case["repository_evaluation"]["status"] != "accepted":
            semantic_issues.append([case["name"], "repository_status"])
        for metric, c in case["repository_evaluation"]["mean_and_flux_reference_errors"].items():
            if fraction(c["actual_abs_error"]) > fraction(c["reported_upper"]):
                semantic_issues.append([case["name"], "recorded_mean_flux_bound", metric])
    check("semantic_saved_f32_and_interval_budget_consistency", not semantic_issues,
          dict(cases=len(semantic["cases"]), intervals=semantic_intervals, issues=semantic_issues))
    check("semantic_saved_accept_reject_counts", semantic["accepted_cases"] == len(semantic["cases"]) == 6
          and semantic["rejected_target_cases"] == len(semantic["rejections"]) == 18
          and all(c["status"] == "rejected" for c in semantic["rejections"])
          and semantic["f32_roundtrip_cases"] == 6)
    check("semantic_no_training_or_new_sample_claim", semantic["data_fitting_steps"] == semantic["backpropagation_steps"]
          == semantic["gpu_calls"] == 0 and semantic["panel_repetitions_are_independent_samples"] is False)
    check("r5_saved_unknown_not_succeeded_or_released", r5["scientific_outcome"] == "unknown"
          and r5["scientific_lp_calls"] is None and not r5["scientific_archive_observed"]
          and not r5["resource_release_confirmed"] and r5["scientific_submit_calls"] == 1
          and r5["scientific_replays"] == 0 and not r5["cancel"]["cloud_execution_stopped"]
          and r5["cancel"]["cancel_intent_persisted"]
          and not r5["post_cancel_original_inspection"]["cloud_execution_stopped"])

    output = dict(
        schema="hepta.stem-recovery-published-record-recheck.v1",
        fixed_source_ref=manifest["fixed_ref"],
        audit_scope="Saved bytes, exact identities, JSONL reaggregation and finite reported-budget arithmetic only.",
        audit_model_forward_calls=0, audit_native_calls=0, audit_rng_draws=0, audit_training_calls=0,
        audit_provider_calls=0, new_independent_samples=0,
        status="passed_saved_record_checks" if all(x["passed"] for x in CHECKS) else "failed_saved_record_checks",
        checks=CHECKS,
        source_scope=dict(fixed_files=len(manifest["files"]), numeric_sources=6, native_sources=13,
                          semantic_operator_sources=2, historical_files=102, historical_extensions=dict(counts),
                          local_import_markers=2, strict_all_100_python_files_historical=False),
        original_record_hashes=raw_hashes,
        task_rows=rows,
        aggregate_successes={name:sum(t[name] for t in totals.values())
                            for name in ("hcsn_fast","numeric_base","numeric_h25","unknown_bayes")},
        edit_changes=dict(repairs_by_family=dict(repairs), regressions_by_family=dict(regressions),
                          total_repairs=sum(repairs.values()), total_regressions=sum(regressions.values())),
        original_logical_call_counts=dict(historical_hcsn_core=historic_calls,numeric_transition=scheduled_numeric,
                                          divided_rechecks=24,
                                          caution="These are source-defined logical counts, not all primitive/filter operations."),
        original_elapsed_seconds=dict(baseline=result["baseline_seconds"],whole_recovery=result["elapsed_seconds"],
                                      semantic_recovery=semantic["elapsed_seconds"],
                                      baseline_is_part_of_whole=True, native_elapsed_not_in_public_summary=True),
        native_original_report=dict(owned_calls=95, qualification_calls=60, integration_calls=35,
                                    additional_admission_cases_not_execution_count=9,
                                    raw_call_log_read=False, executable_image_bytes_read=False,
                                    reported_max_f64_abs_error=precision["max_f64_abs_error"]),
        semantic_decimal_display_observation=semantic_error_display_shortfalls,
        r5_status=dict(fixed_source=r5["source_commit"], scientific_outcome="unknown",scientific_lp_calls=None,
                       scientific_resubmissions=0, cancel_intent_recorded=True, stopped_confirmed=False,
                       resource_release_confirmed=False, fresh_provider_observation_by_this_audit=False),
        limitations=[
            "This audit did not rerun models, interval/quadrature proofs, HIA compilation or native execution.",
            "Same-seed recovery adds zero independent samples. 1536 records are 768 mirrored pairs, 128 pairs per family.",
            "The 18 historical reference counts derive from the preserved observed-output reference; lost historical raw files are not recreated originals.",
            "Divided posterior traces are absent; the 24-case bit-identity flag is not independently re-established here.",
            "The native public summary is consistent with its published source and model bytes; its private raw calls and machine-code images were not fetched.",
            "Protocol before-run flags do not supply an independently audited immutable timestamp.",
            "R5 recovery observations are historical saved control records, not a fresh provider status observation.",
        ])
    destination = ROOT / "research/cell_system_review_20261231/STEM_RECOVERY_PUBLISHED_RECHECK.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(output,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    print(json.dumps(dict(status=output["status"],checks=len(CHECKS),
                          failures=[x["name"] for x in CHECKS if not x["passed"]],
                          semantic_display_observations=len(semantic_error_display_shortfalls),
                          result_sha256=sha(destination.read_bytes())),ensure_ascii=False))
    return 0 if all(x["passed"] for x in CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())

