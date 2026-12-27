"""One exact affine segment proposal and direct-rational RN32 posterior.
Prior endpoints and all original gates are immutable; no solver or model call.
"""

import ctypes

import gzip

import hashlib

import json

import os

from pathlib import Path

import resource

import struct

import sys

import time

import traceback

import segment_binding
import segment_plan

import freeze_segment_candidate

import load_shared_problem as common

import exact_shared_final

import runtime_guard

KEY = "wsp601614-q147-anchor-segment-rn32-original46686-20261220-v1"

CPU0 = time.process_time()

WALL0 = time.monotonic()

OUTPUT = None

COUNTS = {"training_steps": 0, "solver_calls": 0, "native_target_calls": 0,
          "Actor_calls": 0, "body_H_recomputations": 0, "belief_clip_sigmoid_calls": 0,
          "DP_calls": 0, "new_labels": 0, "witness_selection_calls": 0,
          "candidate_checkpoints_created": 0, "common_compiler_calls": 0,
          "new_B_dot_products": 0, "native_projection_postcheck_calls": 0,
          "Aq_training_products": 0, "AT_gradient_products": 0}

LAST = {"stage": "module_loaded", "ordinal": 0}

STAGES = {}

def need(ok, message):
    common.need(ok, message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write_bytes(path, raw):
    need(type(raw) is bytes and len(raw) <= 4 << 20, "bounded immutable output")
    parent = Path(path).parent
    existing = [item for item in parent.iterdir() if item.is_file()]
    need(len(existing) < 40 and sum(item.stat().st_size for item in existing) + len(raw) <= 12 << 20,
         "raw retained scientific files fit12MiB before archival; no compression assumption")
    slack = Path(path).name.startswith("ENDPOINT_ORIGINAL_SLACKS.") and Path(path).name.endswith(".rationals")
    same = [item for item in existing if (item.name.startswith("ENDPOINT_ORIGINAL_SLACKS.") and item.name.endswith(".rationals")) == slack]
    need(sum(item.stat().st_size for item in same) + len(raw) <= ((10 << 20) if slack else ((2 << 20)-(64 << 10))),
         "separate10MiB slack and(2MiB-64KiB) other-output bounds; entry closing reserve")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": Path(path).name, **pin(raw)}

def save(name, value, compressed=False):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    return write_bytes(OUTPUT / name, gzip.compress(raw, mtime=0) if compressed else raw)

def budget(stage, ordinal=0):
    LAST.update(stage=stage, ordinal=ordinal)
    need(time.process_time() < 40 and time.monotonic() - WALL0 < 55,
         "unchanged internal whole-process CPU40/entry-wall55 bound")

class Stage:
    def __init__(self, name):
        self.name = name
    def __enter__(self):
        self.started = time.process_time(), time.monotonic()
        return self
    def __exit__(self, kind, value, trace):
        STAGES[self.name] = {"CPU_seconds": time.process_time() - self.started[0],
                            "wall_seconds": time.monotonic() - self.started[1],
                            "completed_block": kind is None}
        return False

def profile(np):
    import threadpoolctl
    pools = threadpoolctl.threadpool_info()
    need(pools and all(item["num_threads"] == 1 for item in pools), "actual single-thread BLAS")
    need(len(list(Path("/proc/self/task").iterdir())) == 1, "one actual process thread")
    libm = ctypes.CDLL("libm.so.6")
    libm.fegetround.argtypes = []
    libm.fegetround.restype = ctypes.c_int
    rounding_mode = libm.fegetround()
    common.add(COUNTS, "fegetround_observations")
    need(rounding_mode == 0, "actual FE_TONEAREST")
    core = np._core if hasattr(np, "_core") else np.core
    paths = {str(Path(sys.executable).resolve()), str(Path(np.__file__).resolve()),
             str(Path(core._multiarray_umath.__file__).resolve())}
    paths.update(str(Path(item["filepath"]).resolve()) for item in pools)
    pins = [{"path": name, **pin(Path(name).read_bytes())} for name in sorted(paths)]
    # Metadata only: avoids platform.platform's optional subprocess fallback.
    return {"Python": sys.version, "NumPy": np.__version__, "uname": list(os.uname()),
            "runtime_file_pins": pins, "threadpools": pools, "actual_threads": 1,
            "fegetround": rounding_mode, "byteorder": sys.byteorder,
            "float64_bytes": struct.calcsize("<d"),
            "same_profile_as_historical_training_claimed": False,
            "actual_Actor_or_NumPy_exp_error_qualification_claimed": False}

def forbid_extra_science():
    forbidden = {"native_sweep", "run_native_q147", "exact_projection_check", "dual_reference",
                 "native_multisweep", "run_native_q147_continuation", "compact_codec",
                 "train_same_rows_adam", "q147_shared_adam_worker", "compile_same_q147_rows",
                 "compile_only_worker", "original_compiler", "native_endpoint_worker", "freeze_native_endpoint", "scipy", "torch", "jax", "tensorflow"}
    need(not any(name.split(".", 1)[0] in forbidden for name in sys.modules),
         "no optimizer, native caller, compiler or model framework inherited")
    attempts = []
    def audit(event, args):
        if event == "import" and args and str(args[0]).split(".", 1)[0] in forbidden:
            attempts.append("forbidden_science_import:" + str(args[0]))
            raise PermissionError("endpoint consumer cannot rerun planning or training")
    sys.addaudithook(audit)
    return attempts

def verify_sources(protocol):
    directory = Path(__file__).resolve().parent
    modules = {"anchor_segment_worker", "segment_binding", "segment_plan", "freeze_segment_candidate",
               "rational_f32", "exact_f32_round", "exact_shared_final", "load_shared_problem",
               "runtime_guard", "shared_q147_codec", "shared_rows"}
    expected = {name + ".py" for name in modules} | {"METHOD_FOR_REVIEW_ZH.md"}
    need({item["name"] for item in protocol["source_files"]} == expected
         and len(protocol["source_files"]) == len(expected), "closed reviewed source bundle")
    for item in protocol["source_files"]:
        path = directory / item["name"]
        need(path.is_file() and not path.is_symlink()
             and pin(path.read_bytes()) == {k: item[k] for k in ("bytes", "sha256")},
             "complete original source: " + item["name"])
    for name in modules:
        need(name in sys.modules and Path(sys.modules[name].__file__).resolve() == directory / (name + ".py"),
             "only reviewed module origin: " + name)

def read_inputs(root, protocol):
    data = {}
    for item in protocol["data_inputs"]:
        name = item["name"]
        need(Path(name).name == name and name not in data, "unique shared input leaf")
        path = root / name
        need(path.is_file() and not path.is_symlink(), "regular shared input")
        raw = path.read_bytes()
        need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "complete shared input: " + name)
        data[name] = raw
    need(set(data) == set(common.rational_codec.SHARED_NAMES), "all eight original shared files")
    extras = []
    for field, name in (("endpoint_evidence", "SEGMENT_ENDPOINTS.zip"),
                        ("arithmetic_qualification", "RATIONAL_RN32_QUALIFICATION.zip")):
        item = protocol[field]
        need(item["name"] == name, "fixed separate evidence input role")
        path = root / name
        need(path.is_file() and not path.is_symlink(), "regular evidence input")
        raw = path.read_bytes()
        need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "complete evidence input")
        extras.append(raw)
    return data, extras[0], extras[1]

def run(root, protocol, output, entry_wall0):
    global OUTPUT, WALL0
    OUTPUT, WALL0 = Path(output), entry_wall0
    root = Path(root)
    need(protocol["scientific_key"] == KEY and protocol["draft_not_runnable"] is False
         and protocol["matrix_shape"] == [13165, 147]
         and protocol["all_venues_combined_scientific_executions"] == 1
         and protocol["maximum_candidates"] == 1 and protocol["maximum_RN32_coordinates"] == 147
         and protocol["all_original_constraint_checks_including_radius"] == 46686
         and protocol["maximum_final_Q_exact_forms"] == 26330
         and protocol["maximum_final_Q_exact_terms"] == 1290170
         and protocol["maximum_endpoint_Q_exact_forms"] == 52660
         and protocol["maximum_endpoint_Q_exact_terms"] == 2580340
         and protocol["maximum_continuous_proposals"] == 1,
         "one analytic segment and one stored posterior contract")
    need(all(protocol[name] == 0 for name in ("training_steps", "solver_calls", "native_target_calls",
         "Actor_calls", "DP_calls", "body_H_recomputations", "new_labels", "witness_selection_calls",
         "maximum_common_compilations", "native_projection_postcheck_calls"))
         and protocol["automatic_retry"] is False
         and protocol["problem_source"] == "completed_common_shared8"
         and protocol["candidate_selection"] == "unique exact continuous L2 t_cont on v+t(u-v), then direct rational RN32 or verbatim endpoint"
         and protocol["failed_candidate_allows_alternative_t"] is False
         and protocol["reference_objective_cap_is_acceptance_condition"] is False
         and protocol["d_zero_rule"] == "t=1 and preserve original anchor_u words"
         and protocol["interior_exact_zero_rule"] == "+0"
         and protocol["output_raw_cap_bytes"] == 12582912
         and protocol["collect_max_bytes"] == 33554432,
         "no additional point, altered target, retrospective admission, or changed reference cap")
    need(OUTPUT.is_dir() and not any(OUTPUT.iterdir()), "new isolated scientific directory")
    save("INTENT.json", {"scientific_key": KEY, "protocol_sha256": protocol["_original_sha256"],
         "one_exact_segment_plan": True, "maximum_new_checkpoint_files": 1,
         "unchanged_original46686_gate": True, "all_prior_rejections_and_costs_preserved": True,
         "gradient_training_native_and_model_calls": 0})
    result = {"scientific_key": KEY, "scientific_completed": False, "candidate": None,
              "exact_original46686_passed": None, "rounded_original_outer_box_passed": None,
              "original_contract_and_parameter_domain_passed": None,
              "novel_parameter_vector": None, "same_stored_Q147_as_anchor_u": None}
    code, denials, science_denials = 2, [], []
    try:
        with Stage("source_input_runtime_and_saved_endpoint_qualification_binding"):
            limits_before = runtime_guard.limits()
            science_denials = forbid_extra_science()
            guard, denials = runtime_guard.runtime_denials_and_inventory()
            save("RUNTIME_GUARD.json", guard)
            data, endpoint_evidence, qualification_evidence = read_inputs(root, protocol)
            verify_sources(protocol)
            u32, v32, old_failures, binding = segment_binding.bind(
                endpoint_evidence, qualification_evidence, data, protocol, COUNTS, budget)
            save("ORIGINAL_ENDPOINT_AND_ARITHMETIC_BINDING.json", binding)
            result["anchor_u_original_model"] = binding["u_model"]
            result["rejected_v_original_model"] = binding["v_model"]
            result["prior_v_original_failure_count"] = binding["v_prior_original_failure_count"]
            result["historical_native_costs_preserved"] = binding["historical_native_costs_preserved"]
            result["old_anchor_reference_objective_cap_passed"] = binding["old_anchor_reference_objective_cap_passed"]
            budget("before_numpy_import")
            import numpy as np
            before = profile(np)
            save("ACTUAL_NUMERIC_PROFILE_BEFORE.json", before)
        with Stage("same_shared_decode_and_saved_scalar_predicates"):
            compiled = common.load_problem(np, data, protocol, COUNTS, budget)
            need(compiled["report"] == binding["common_report"],
                 "original endpoints and new checker use the same completed common problem")
            save("SHARED_SOURCE_DECODE_RESULT.json", compiled["decoder_report"])
            save("FIXED_CONSTANT_AND_B_TRUST_RESULT.json", compiled["fixed_gate_report"])
            save("ADMITTED_COMMON_COMPILE_RESULT.json", compiled["report"])
        with Stage("both_original_endpoint_slacks_and_unique_exact_segment_plan"):
            planned = segment_plan.plan(compiled, u32, v32, old_failures,
                COUNTS, budget, save, write_bytes, OUTPUT)
            result["continuous_plan"] = planned["report"]
        with Stage("single_direct_rational_RN32_storage_and_parameter_domain"):
            theta, candidate, domain = freeze_segment_candidate.freeze(
                np, compiled, planned, COUNTS, budget, save, write_bytes, OUTPUT)
            result["candidate"] = candidate
            result["rounded_original_outer_box_passed"] = domain["rounded_original_outer_box_passed"]
            result["same_stored_Q147_as_anchor_u"] = domain["same_stored_Q147_as_anchor_u"]
            result["same_stored_Q147_as_rejected_v"] = domain["same_stored_Q147_as_rejected_v"]
            result["novel_parameter_vector"] = (
                not domain["same_stored_Q147_as_anchor_u"] and not domain["same_stored_Q147_as_rejected_v"])
            result["stored_squared_L2_distance_from_R3_q0_exact"] = domain["stored_squared_L2_distance_from_R3_q0_exact"]
        with Stage("single_original46686_exact_posterior"):
            exact = exact_shared_final.check(compiled, theta, COUNTS, budget)
            save("EXACT_ORIGINAL46686_RESULT.json", exact)
            result["exact_original46686_passed"] = exact["passed"]
            result["original_contract_and_parameter_domain_passed"] = (
                exact["passed"] and domain["rounded_original_outer_box_passed"])
            result["original_active_failure_count"] = {
                "old": len(exact["old_failed_indices"]), "new": len(exact["new_failed_indices"])}
            result["upstream_RESULTS_modified"] = False
            result["prior_v_rejected_status_preserved"] = True
        with Stage("final_integrity_and_count_checks"):
            after_data, after_evidence, after_qualification = read_inputs(root, protocol)
            need(after_data == data and after_evidence == endpoint_evidence
                 and after_qualification == qualification_evidence, "all original input bytes unchanged")
            verify_sources(protocol)
            need(runtime_guard.limits() == limits_before, "unchanged resource envelope")
            after = profile(np)
            save("ACTUAL_NUMERIC_PROFILE_AFTER.json", after)
            need(after == before and not denials and not science_denials,
                 "same numeric profile and no forbidden work attempted")
            required = {
                "segment_endpoint_bindings_started": 1, "segment_endpoint_bindings_completed": 1,
                "saved_arithmetic_qualification_bindings": 1,
                "bound_endpoint_finite_F64_head_words": 392,
                "bound_endpoint_original_F32_lift_checks": 294,
                "segment_plans_started": 1, "segment_plans_completed": 1,
                "endpoint_original_F32_words_decoded": 294,
                "endpoint_original_outer_box_checks": 294,
                "endpoint_full196_radius_summands": 392, "endpoint_full196_radius_checks": 2,
                "segment_original_row_pairs": 13165, "segment_active_rhs_storage_bound_checks": 13165,
                "segment_endpoint_active_slack_evaluations": 26330,
                "segment_slack_rationals_encoded": 26330, "segment_slack_parts_written": 4,
                "segment_failed_row_threshold_divisions": 45,
                "segment_original_affine_rows_classified": 13165,
                "segment_exact_direction_coordinates": 147,
                "segment_direction_squared_norm_summands": 147,
                "segment_single_continuous_point_coordinates": 147,
                "segment_selected_t_affine_predicates": 13165,
                "segment_reported_L2_objective_summands": 441,
                "candidate_freeze_intents": 1, "candidate_checkpoint_write_intents": 1,
                "candidate_checkpoints_created": 1, "rational_RN32_neighbour_checks": 147,
                "F32_exact_F64_lifts": 147, "actual_F32_to_F64_lift_word_checks": 147,
                "stored_reloaded_head_word_checks": 196,
                "rounded_original_outer_box_coordinate_checks": 147,
                "actual_rational_rounding_error_coordinates": 147,
                "stored_candidate_L2_objective_summands": 147,
                "shared_problem_load_completed": 1, "shared_integer_decoder_calls": 1,
                "original_rational_values_decoded": 38483,
                "final_exact_candidate_checks_started": 1, "final_exact_candidate_checks_completed": 1,
                "final_original_active_comparisons": 13165,
                "saved_old_constant_predicates_checked": 11094,
                "saved_new_constant_predicates_checked": 6022,
                "saved_fixed_B_trust_predicates_checked": 16404,
                "final_head_radius_checks": 1, "final_head_norm_summands": 196}
            need(all(COUNTS.get(name) == value for name, value in required.items()),
                 "complete fixed segment and single-candidate accounting")
            endpoint = planned["t"] in (0, 1)
            conversions = 0 if endpoint else 147
            need(COUNTS.get("rational_RN32_coordinate_conversion_intents", 0) == conversions
                 and COUNTS.get("rational_RN32_coordinate_conversions", 0) == conversions
                 and COUNTS.get("endpoint_storage_words_preserved", 0) == 147-conversions,
                 "endpoint preservation versus interior direct rational rounding")
            zero_direction = planned["report"]["direction_squared_norm_exact"] == "0"
            need(COUNTS.get("segment_objective_projection_summands", 0) == (0 if zero_direction else 147)
                 and COUNTS.get("segment_closed_form_objective_divisions", 0) == (0 if zero_direction else 1),
                 "fixed degenerate direction rule")
            need(COUNTS.get("segment_endpoint_Q_exact_dot_products", 0) <= 52660
                 and COUNTS.get("segment_endpoint_Q_exact_dot_terms", 0) <= 2580340
                 and COUNTS.get("final_Q_exact_dot_products", 0) <= 26330
                 and COUNTS.get("final_Q_exact_dot_terms", 0) <= 1290170,
                 "finite separately counted exact-form budgets")
            need(all(COUNTS[name] == 0 for name in (
                 "training_steps", "solver_calls", "native_target_calls", "Actor_calls",
                 "body_H_recomputations", "belief_clip_sigmoid_calls", "DP_calls", "new_labels",
                 "witness_selection_calls", "common_compiler_calls", "new_B_dot_products",
                 "native_projection_postcheck_calls", "Aq_training_products", "AT_gradient_products")),
                 "all forbidden scientific counts remain zero")
            budget("single_segment_diagnostic_complete", 46686)
        result["scientific_completed"] = True
        result["status"] = ("ANCHOR_SEGMENT_RATIONAL_RN32_ORIGINAL_CONTRACT_PASSED"
                            if result["original_contract_and_parameter_domain_passed"]
                            else "ANCHOR_SEGMENT_RATIONAL_RN32_ORIGINAL_CONTRACT_REJECTED")
        result["input_source_pins_unchanged"] = True
        code = 0
    except BaseException as error:
        result.update(status="FAILED_WITH_RETAINED_PREFIX", error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    result.update(exit_code=code, counts=dict(COUNTS), stage_costs=STAGES,
        last_observed_stage=dict(LAST), process_CPU_seconds=time.process_time(),
        worker_increment_CPU_seconds=time.process_time()-CPU0, wall_seconds=time.monotonic()-WALL0,
        maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        Python_denial_attempts=denials, extra_science_denial_attempts=science_denials,
        exact_Q_linear_form_evaluation_cost_is_counted=True,
        all25_qualified_functional_cases_repeated=False,
        gradient_training=False, global_L2_or_NDU_optimality_claimed=False,
        actual_Actor_quality_qualified=False, NDU_or_root_value_qualified=False,
        OOS_qualified=False, deployment_eligible=False, automatic_retry=False,
        anchor_reuse_is_not_new_quality_gain=True,
        old_reference_objective_cap_is_current_acceptance_condition=False,
        tightened_inner_membership_or_strict_Slater_claimed=False,
        cost_scope="process CPU includes imports and partial blocks; entry/archive closing and outer costs separate")
    result["retained_outputs"] = [{"path": path.name, **pin(path.read_bytes())}
                                 for path in sorted(OUTPUT.iterdir()) if path.is_file()]
    saved = save("RESULT.json", result)
    print(json.dumps({"scientific_key": KEY, "scientific_completed": result["scientific_completed"],
                      "status": result["status"], "exit_code": code,
                      "counts": COUNTS, "RESULT": saved}, sort_keys=True), flush=True)
    return code
