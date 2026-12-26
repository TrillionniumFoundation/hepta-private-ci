"""One separate native final-point RN32/original-contract diagnostic.
The upstream native planner is immutable. No optimizer or native call occurs.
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
import endpoint_binding
import freeze_native_endpoint
import load_shared_problem as common
import exact_shared_final
import runtime_guard

KEY = "wsp601614-q147-cumulative8-rn32-original46686-20261220-v1"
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
    need(len(existing) < 32 and sum(item.stat().st_size for item in existing) + len(raw) <= 3 << 20,
         "raw retained scientific files fit3MiB before archival; no compression assumption")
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

def verify_sources(protocol):
    directory = Path(__file__).resolve().parent
    expected = {"native_endpoint_worker.py", "endpoint_binding.py", "freeze_native_endpoint.py",
                "exact_f32_round.py", "exact_shared_final.py", "load_shared_problem.py",
                "runtime_guard.py", "shared_q147_codec.py", "shared_rows.py",
                "METHOD_FOR_REVIEW_ZH.md"}
    need({item["name"] for item in protocol["source_files"]} == expected
         and len(protocol["source_files"]) == len(expected), "closed reviewed source bundle")
    for item in protocol["source_files"]:
        path = directory / item["name"]
        need(path.is_file() and not path.is_symlink()
             and pin(path.read_bytes()) == {k: item[k] for k in ("bytes", "sha256")},
             "complete original source: " + item["name"])
    for name in ("native_endpoint_worker", "endpoint_binding", "freeze_native_endpoint",
                 "load_shared_problem", "exact_shared_final", "exact_f32_round",
                 "shared_rows", "shared_q147_codec", "runtime_guard"):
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
    item = protocol["endpoint_evidence_input"]
    need(item["name"] == "ENDPOINT_EVIDENCE.zip", "fixed separate original endpoint evidence role")
    path = root / item["name"]
    need(path.is_file() and not path.is_symlink(), "regular endpoint evidence input")
    native = path.read_bytes()
    need(pin(native) == {k: item[k] for k in ("bytes", "sha256")}, "complete endpoint evidence")
    return data, native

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
                 "compile_only_worker", "original_compiler", "scipy", "torch", "jax", "tensorflow"}
    need(not any(name.split(".", 1)[0] in forbidden for name in sys.modules),
         "no optimizer, native caller, compiler or model framework inherited")
    attempts = []
    def audit(event, args):
        if event == "import" and args and str(args[0]).split(".", 1)[0] in forbidden:
            attempts.append("forbidden_science_import:" + str(args[0]))
            raise PermissionError("endpoint consumer cannot rerun planning or training")
    sys.addaudithook(audit)
    return attempts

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
         and protocol["maximum_final_Q_exact_terms"] == 1290170,
         "one fixed endpoint diagnostic contract")
    need(all(protocol[name] == 0 for name in ("training_steps", "solver_calls", "native_target_calls",
         "Actor_calls", "DP_calls", "body_H_recomputations", "new_labels", "witness_selection_calls",
         "maximum_common_compilations", "native_projection_postcheck_calls"))
         and protocol["automatic_retry"] is False
         and protocol["problem_source"] == "completed_common_shared8"
         and protocol["candidate_selection"] == "reproduced_native_outputs/215.bin absolute Q147; one RN32; no alternate point"
         and protocol["allow_original_gate_diagnostic_when_native_inner_failed"] is True,
         "no extra proposal or retroactive native-plan admission")
    need(OUTPUT.is_dir() and not any(OUTPUT.iterdir()), "new isolated scientific directory")
    save("INTENT.json", {"scientific_key": KEY, "protocol_sha256": protocol["_original_sha256"],
         "one_original_native_final_point": True, "maximum_new_candidates": 1,
         "upstream_native_contract_unchanged": True, "all_proposer_training_model_calls": 0})
    result = {"scientific_key": KEY, "scientific_completed": False, "candidate": None,
              "exact_original46686_passed": None, "rounded_original_outer_box_passed": None,
              "original_contract_and_parameter_domain_passed": None}
    code, denials, science_denials = 2, [], []
    try:
        with Stage("source_input_runtime_and_upstream_endpoint_binding"):
            limits_before = runtime_guard.limits()
            science_denials = forbid_extra_science()
            guard, denials = runtime_guard.runtime_denials_and_inventory()
            save("RUNTIME_GUARD.json", guard)
            data, native_evidence = read_inputs(root, protocol)
            verify_sources(protocol)
            endpoint, binding, seed_state = endpoint_binding.bind(native_evidence, protocol, COUNTS, budget)
            save("ORIGINAL_NATIVE_ENDPOINT_BINDING.json", binding)
            result["upstream_execution_identity"] = binding["actual_reproduction_execution_key"]
            result["upstream_historical_template_identity"] = binding["native_scientific_key"]
            result["upstream_separate_execution_costs"] = binding["historical_and_reproduction_costs"]
            budget("before_numpy_import")
            import numpy as np
            before = profile(np)
            save("ACTUAL_NUMERIC_PROFILE_BEFORE.json", before)
        with Stage("same_shared_decode_and_saved_scalar_predicates"):
            compiled = common.load_problem(np, data, protocol, COUNTS, budget)
            need(compiled["report"] == binding["upstream_common_report"],
                 "native proposer and endpoint checker consume the same complete common report")
            original_v = compiled["q0"].tobytes()
            wire = binding["original_wire_bindings"]
            need(wire["objective_v_sha256"] == pin(original_v)["sha256"]
                 and wire["initial_state_sha256"] == pin(original_v + seed_state)["sha256"],
                 "same R3 objective and inherited complete first-round x/lambda state")
            save("SHARED_SOURCE_DECODE_RESULT.json", compiled["decoder_report"])
            save("FIXED_CONSTANT_AND_B_TRUST_RESULT.json", compiled["fixed_gate_report"])
            save("ADMITTED_COMMON_COMPILE_RESULT.json", compiled["report"])
        with Stage("single_final_RN32_storage_and_parameter_domain_diagnostics"):
            theta, candidate, domain = freeze_native_endpoint.freeze(
                np, compiled, endpoint, COUNTS, budget, save, write_bytes, OUTPUT)
            result["candidate"] = candidate
            result["rounded_original_outer_box_passed"] = domain["rounded_original_outer_box_passed"]
        with Stage("single_original46686_exact_posterior"):
            exact = exact_shared_final.check(compiled, theta, COUNTS, budget)
            save("EXACT_ORIGINAL46686_RESULT.json", exact)
            result["exact_original46686_passed"] = exact["passed"]
            result["original_contract_and_parameter_domain_passed"] = (
                exact["passed"] and domain["rounded_original_outer_box_passed"])
            result["upstream_native_continuous_domain_admitted"] = binding["native_continuous_posterior"]["same_linear_domain_and_radius_admitted"]
            result["upstream_native_RESULT_modified"] = False
            result["native_inner_failure_can_coexist_with_a_completed_original_gate_diagnostic"] = True
        with Stage("final_integrity_and_count_checks"):
            after_data, after_native = read_inputs(root, protocol)
            need(after_data == data and after_native == native_evidence, "all original input bytes unchanged")
            verify_sources(protocol)
            need(runtime_guard.limits() == limits_before, "unchanged resource envelope")
            after = profile(np)
            save("ACTUAL_NUMERIC_PROFILE_AFTER.json", after)
            need(after == before and not denials and not science_denials,
                 "same numeric profile and no forbidden work attempted")
            required = {"native_endpoint_bindings_started": 1, "native_endpoint_bindings_completed": 1,
                        "candidate_freeze_intents": 1, "candidate_checkpoint_write_intents": 1,
                        "candidate_checkpoints_created": 1, "RN32_coordinate_conversion_intents": 147,
                        "RN32_coordinate_conversions": 147, "RN32_neighbour_checks": 147,
                        "F32_exact_F64_lifts": 147, "actual_F32_to_F64_lift_word_checks": 147,
                        "stored_reloaded_head_word_checks": 196, "shared_problem_load_completed": 1,
                        "shared_integer_decoder_calls": 1, "original_rational_values_decoded": 38483,
                        "final_exact_candidate_checks_started": 1, "final_exact_candidate_checks_completed": 1,
                        "final_original_active_comparisons": 13165,
                        "saved_old_constant_predicates_checked": 11094,
                        "saved_new_constant_predicates_checked": 6022,
                        "saved_fixed_B_trust_predicates_checked": 16404,
                        "final_head_radius_checks": 1, "final_head_norm_summands": 196}
            need(all(COUNTS.get(name) == value for name, value in required.items()),
                 "complete exact same-candidate accounting")
            need(COUNTS.get("final_Q_exact_dot_products", 0) <= 26330
                 and COUNTS.get("final_Q_exact_dot_terms", 0) <= 1290170,
                 "finite original exact form budget")
            budget("diagnostic_complete", 46686)
        result["scientific_completed"] = True
        result["status"] = ("NATIVE_FINAL_RN32_ORIGINAL_CONTRACT_PASSED"
                            if result["original_contract_and_parameter_domain_passed"]
                            else "NATIVE_FINAL_RN32_ORIGINAL_CONTRACT_REJECTED")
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
        native_original_inner_postcheck_reexecuted=False, gradient_training=False,
        actual_Actor_quality_qualified=False, NDU_or_root_value_qualified=False,
        OOS_qualified=False, deployment_eligible=False, automatic_retry=False,
        native_execution_is_not_retroactively_qualified_by_this_result=True,
        cost_scope="process CPU includes imports and partial blocks; entry/archive closing and outer costs separate")
    result["retained_outputs"] = [{"path": path.name, **pin(path.read_bytes())}
                                 for path in sorted(OUTPUT.iterdir()) if path.is_file()]
    saved = save("RESULT.json", result)
    print(json.dumps({"scientific_key": KEY, "scientific_completed": result["scientific_completed"],
                      "status": result["status"], "exit_code": code,
                      "counts": COUNTS, "RESULT": saved}, sort_keys=True), flush=True)
    return code
