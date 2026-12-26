"""One fixed Q147 Adam proposal from completed shared inputs.
No common compiler, new target, Actor forward, or value qualification.
"""
import copy
import ctypes
import gzip
import hashlib
import json
import os
import platform
import resource
import struct
import sys
import time
import traceback
import zipfile
from io import BytesIO
from pathlib import Path
from fractions import Fraction as F
import load_shared_problem as common
import exact_shared_final
import train_same_rows_adam as training
import exact_f32_round as rounding
import runtime_guard

KEY = "wsp601614-q147-same939b-adam-20261220-v1"
CPU0 = time.process_time()
WALL0 = time.monotonic()
COUNTS = {"solver_calls": 0, "Actor_calls": 0, "body_H_recomputations": 0,
          "belief_clip_sigmoid_calls": 0, "DP_calls": 0, "new_labels": 0,
          "witness_selection_calls": 0, "candidate_checkpoints_created": 0,
          "common_compiler_calls": 0, "new_B_dot_products": 0}
LAST = {"stage": "module_loaded", "ordinal": 0}
OUTPUT = None
STAGES = {}

def need(ok, why):
    common.need(ok, why)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def write_bytes(path, raw):
    need(len(raw) <= 4 << 20, "per-file official process limit")
    with Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return dict(path=Path(path).name, **pin(raw))

def save(name, value, compressed=False):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False) + "\n").encode()
    return write_bytes(OUTPUT / name, gzip.compress(raw, mtime=0) if compressed else raw)

def budget(stage, ordinal):
    LAST.update(stage=stage, ordinal=ordinal)
    need(time.process_time() < 40 and time.monotonic() - WALL0 < 55,
         "fixed internal CPU40/wall55 budget")
    if stage == "after_adam_update" and ordinal % 100 == 0:
        save("STEP_%04d_COMPLETED.json" % ordinal,
             {"last": dict(LAST), "counts": dict(COUNTS),
              "CPU_seconds": time.process_time() - CPU0,
              "wall_seconds": time.monotonic() - WALL0})
        print(json.dumps({"key": KEY, "completed_updates": ordinal,
                          "counts": COUNTS}, sort_keys=True), flush=True)

def begin():
    return time.process_time(), time.monotonic()

def end(name, start):
    STAGES[name] = {"CPU_seconds": time.process_time() - start[0],
                    "wall_seconds": time.monotonic() - start[1],
                    "completed_block": True}

def check_input_pins(root, protocol):
    names = set(); data = {}
    for item in protocol["data_inputs"]:
        name = item["name"]
        need(Path(name).name == name and name not in names, "unique private input leaf")
        names.add(name)
        path = root / name
        need(path.is_file() and not path.is_symlink(), "regular pinned input")
        raw = path.read_bytes()
        need(pin(raw) == {"bytes": item["bytes"], "sha256": item["sha256"]},
             "complete immutable input " + name)
        data[name] = raw
    need(names == set(common.rational_codec.SHARED_NAMES), "complete same eight shared inputs")
    return data

def profile(np):
    import threadpoolctl
    pools = threadpoolctl.threadpool_info()
    need(pools and all(p["num_threads"] == 1 for p in pools), "actual one-thread BLAS pools")
    need(len(list(Path("/proc/self/task").iterdir())) == 1, "actual one process thread")
    libm = ctypes.CDLL("libm.so.6")
    libm.fegetround.argtypes = []
    libm.fegetround.restype = ctypes.c_int
    result = libm.fegetround()
    common.add(COUNTS, "fegetround_observations")
    need(result == 0, "actual FE_TONEAREST")
    core = np._core if hasattr(np, "_core") else np.core
    paths = {str(Path(sys.executable).resolve()), str(Path(np.__file__).resolve()),
             str(Path(core._multiarray_umath.__file__).resolve())}
    paths.update(str(Path(p["filepath"]).resolve()) for p in pools)
    library_pins = []
    for name in sorted(paths):
        raw = Path(name).read_bytes()
        library_pins.append(dict(path=name, **pin(raw)))
    return {"Python": sys.version, "NumPy": np.__version__, "platform": platform.platform(),
            "actual_runtime_file_pins": library_pins,
            "byteorder": sys.byteorder, "float64_bytes": struct.calcsize("<d"),
            "threadpools": pools, "process_threads": 1, "fegetround": result,
            "old_LP_numerical_platform_equivalence_claimed": False,
            "actual_Actor_or_NumPy_exp_uniform_error_bound_claimed": False}


def non_q_fields(model):
    value = copy.deepcopy(model)
    for j in range(3):
        value["network"]["w2"][j] = [0] * 48
        value["network"]["b2"][j] = 0
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def freeze_once(np, compiled, final_q):
    need(COUNTS["candidate_checkpoints_created"] == 0, "one frozen final candidate")
    budget("before_single_RN32_candidate", 0)
    need(final_q.shape == (147,) and final_q.dtype.str == "<f8"
         and np.isfinite(final_q).all(), "one finite fixed final iterate")
    raw64 = final_q.tobytes()
    words = struct.unpack("<147Q", raw64)
    lifted_words, f32_words, details = [], [], []
    for j, word in enumerate(words):
        original = rounding.word_float64(word)
        need(compiled["inner_lower_exact"][j] <= F(original)
             <= compiled["inner_upper_exact"][j], "final continuous iterate in exact inner box")
        out32 = rounding.round_f64_word_to_f32(word)
        common.add(COUNTS, "RN32_coordinate_conversions")
        need(rounding.verify_nearest_even(word, out32), "independent nearest-even check")
        common.add(COUNTS, "RN32_neighbour_checks")
        out64 = rounding.lift_f32_word_to_f64(out32)
        common.add(COUNTS, "F32_exact_F64_lifts")
        value = F(rounding.word_float64(out64))
        error = abs(value - F(original))
        need(error <= compiled["delta_exact"][j], "original whole-domain RN error bound")
        need(abs(value - compiled["parent_exact"][j]) <= compiled["halfside"],
             "rounded value in original outer box")
        lifted_words.append(out64); f32_words.append(out32)
        details.append({"coordinate": j, "input64_hex": "%016x" % word,
                        "storage32_hex": "%08x" % out32, "lift64_hex": "%016x" % out64,
                        "error_exact": str(error), "bound_exact": str(compiled["delta_exact"][j])})
    raw_lift = struct.pack("<147Q", *lifted_words)
    lifted = np.frombuffer(raw_lift, dtype="<f8").copy()
    need(lifted.tobytes() == raw_lift, "actual NumPy array exact lift words")
    common.add(COUNTS, "actual_lift_word_checks", 147)
    candidate = copy.deepcopy(compiled["model"])
    for j in range(3):
        row = [rounding.word_float64(x) for x in lifted_words[49*j:49*(j+1)]]
        candidate["network"]["w2"][j] = row[:48]
        candidate["network"]["b2"][j] = row[48]
    need(non_q_fields(candidate) == non_q_fields(compiled["model"]),
         "all non-Q fields unchanged, including B49/body/law data")
    model_raw = (json.dumps(candidate, sort_keys=True, separators=(",", ":"),
                            allow_nan=False) + "\n").encode()
    compressed = gzip.compress(model_raw, mtime=0)
    loaded = json.loads(gzip.decompress(compressed))
    actual_head = common.head(np, loaded)
    expected = raw_lift + compiled["theta0"][147:].tobytes()
    need(actual_head.tobytes() == expected, "all196 stored/reloaded head words")
    common.add(COUNTS, "stored_reloaded_head_word_checks", 196)
    model_pin = write_bytes(OUTPUT / "CANDIDATE_MODEL.json.gz", compressed)
    common.add(COUNTS, "candidate_checkpoints_created")
    save("RN32_COORDINATE_DETAILS.json.gz", details, True)
    write_bytes(OUTPUT / "FINAL_INTERMEDIATE_Q147.f64le", raw64)
    write_bytes(OUTPUT / "CANDIDATE_Q147.f32le", struct.pack("<147I", *f32_words))
    save("CANDIDATE_BINDING.json", {
        "candidate": model_pin, "selected_final_iterate": 1000,
        "all_non_Q_fields_unchanged": True, "stored_reloaded_head_word_checks": 196,
        "non_Q_stored_model_fields_changed": False, "policy_values_may_change": True,
        "F32_rounding_is_exact_RN_even": True, "full_model_candidates": 1,
        "actual_Actor_value_or_deployment_qualified": False})
    return actual_head, model_pin


def verify_sources(protocol):
    directory = Path(__file__).resolve().parent
    for item in protocol["source_files"]:
        p = directory / item["name"]
        need(Path(item["name"]).name == item["name"] and p.is_file() and not p.is_symlink(),
             "pinned source leaf")
        need(pin(p.read_bytes()) == {"bytes": item["bytes"], "sha256": item["sha256"]},
             "original reviewed source " + item["name"])

def run(root, protocol, output, entry_wall0):
    global OUTPUT, WALL0
    OUTPUT, WALL0 = Path(output), entry_wall0
    root = Path(root)
    need(protocol["scientific_key"] == KEY and protocol["training_steps"] == 1000
         and protocol["matrix_shape"] == [13165, 147]
         and protocol["all_venues_combined_scientific_executions"] == 1
         and protocol["maximum_candidates"] == 1 and protocol["solver_calls"] == 0
         and protocol["Actor_calls"] == 0 and protocol["DP_calls"] == 0
         and protocol["automatic_retry"] is False
         and protocol["maximum_common_compilations"] == 0
         and protocol["problem_source"] == "completed_common_shared8",
         "frozen one-execution proposal scope")
    need(protocol["optimizer"] == {"name": "Adam", "learning_rate": 0.01,
         "beta1": 0.9, "beta2": 0.999, "epsilon": 1e-8, "weight_decay": 0,
         "full_batch_rows": 13165, "randomness": False, "selected_iterate": 1000},
         "fixed optimizer without tuning or early iterate selection")
    need(OUTPUT.is_dir() and not any(OUTPUT.iterdir()), "fresh scientific output directory")
    save("INTENT.json", {"key": KEY, "input_protocol_sha256": protocol["_original_sha256"],
         "training_steps": 1000, "new_labels": 0, "reselected_witnesses": 0,
         "models_or_solvers_already_started": 0, "Actor_DP_calls": 0})
    result = {"key": KEY, "scientific_completed": False, "training_completed": False,
              "candidate": None, "exact_original_contract_passed": False}
    code, denials = 2, []
    try:
        started = begin()
        limits_before = runtime_guard.limits()
        guard, denials = runtime_guard.runtime_denials_and_inventory()
        save("RUNTIME_GUARD.json", guard)
        data = check_input_pins(root, protocol)
        verify_sources(protocol)
        budget("before_numpy_import", 0)
        import numpy as np
        prof_before = profile(np)
        save("ACTUAL_NUMERIC_PROFILE_BEFORE.json", prof_before)
        end("input_source_and_runtime_validation", started)
        started = begin()
        compiled = common.load_problem(np, data, protocol, COUNTS, budget)
        save("UPSTREAM_COMMON_RESULT_BINDING.json", {k: protocol["admitted_common_result"][k]
             for k in ("bytes", "sha256")})
        save("SHARED_SOURCE_DECODE_RESULT.json", compiled["decoder_report"])
        save("FIXED_CONSTANT_AND_B_TRUST_RESULT.json", compiled["fixed_gate_report"])
        save("ADMITTED_COMMON_COMPILE_RESULT.json", compiled["report"])
        end("shared_decode_and_saved_scalar_predicates", started)
        need(compiled["report"]["R3_inside_same_directed_inner_box"],
             "R3 initializer not in frozen inner box; no replacement initial point")
        started = begin()
        q, history = training.train_same_rows(np, compiled["A"], compiled["rhs"],
             compiled["q0"], compiled["lower"], compiled["upper"], budget, COUNTS)
        result["training_completed"] = True
        save("TRAINING_FIXED_FINAL_HISTORY.json", history)
        end("fixed_1000_update_training", started)
        started = begin()
        theta, candidate_pin = freeze_once(np, compiled, q)
        result["candidate"] = candidate_pin
        end("single_final_RN32_and_storage", started)
        started = begin()
        exact = exact_shared_final.check(compiled, theta, COUNTS, budget)
        save("EXACT_ORIGINAL_CONSTRAINT_RESULT.json", exact)
        result["exact_original_contract_passed"] = exact["passed"]
        result["exact_counts"] = {
            "old": exact["old_comparisons"], "new": exact["new_comparisons"],
            "fixed_B_trust_reused": exact["fixed_B_trust_rows_reused_without_recomputation"],
            "radius": 1, "old_failed": len(exact["old_failed_indices"]),
            "new_failed": len(exact["new_failed_indices"])}
        end("fixed_final_exact_posterior", started)

        check_input_pins(root, protocol)
        verify_sources(protocol)
        need(runtime_guard.limits() == limits_before, "unchanged resource envelope")
        prof_after = profile(np)
        save("ACTUAL_NUMERIC_PROFILE_AFTER.json", prof_after)
        need(prof_before == prof_after, "same observed numerical libraries and thread profile")
        need(COUNTS.get("training_steps_completed", 0) == 1000
             and COUNTS.get("Aq_products", 0) == 1001
             and COUNTS.get("AT_gradient_products", 0) == 1000
             and COUNTS["candidate_checkpoints_created"] == 1
             and COUNTS.get("RN32_coordinate_conversions", 0) == 147
             and COUNTS.get("actual_lift_word_checks", 0) == 147
             and COUNTS.get("stored_reloaded_head_word_checks", 0) == 196
             and COUNTS.get("shared_problem_load_completed", 0) == 1
             and COUNTS.get("shared_integer_decoder_calls", 0) == 1
             and COUNTS.get("original_rational_values_decoded", 0) == 38483
             and COUNTS.get("final_exact_candidate_checks_completed", 0) == 1
             and COUNTS["common_compiler_calls"] == COUNTS["new_B_dot_products"] == 0,
             "complete single-candidate call accounting")
        budget("scientific_complete", 1000)
        result["scientific_completed"] = True
        result["status"] = ("TRAINING_FINAL_POINT_EXACT_CONTRACT_PASSED"
                            if exact["passed"] else "TRAINING_FINAL_POINT_EXACT_CONTRACT_REJECTED")
        result["input_source_pins_unchanged"] = True
        code = 0
    except BaseException as exc:
        result.update(status="FAILED_WITH_RETAINED_PREFIX", error_type=type(exc).__name__,
                      error=str(exc), traceback=traceback.format_exc())
    result.update(exit_code=code, counts=dict(COUNTS), completed_stage_costs=STAGES,
        last_observed_stage=dict(LAST), process_CPU_seconds=time.process_time(),
        worker_increment_CPU_seconds=time.process_time() - CPU0,
        wall_seconds=time.monotonic() - WALL0,
        maxrss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        Python_denial_attempts=denials, gradient_training=True,
        cost_scope="whole-process CPU includes preparation and failed partial blocks; stage costs cover completed blocks only",
        actual_Actor_quality_qualified=False, NDU_or_root_value_qualified=False,
        OOS_qualified=False, deployment_eligible=False, unknown_jobs_touched=False,
        repeated_historical_direct_solver=False, automatic_retry=False,
        hard_budget_matched_prospective_LP_vs_Adam_claimed=False,
        shared_common_compiler_reexecuted=False,
        fixed_common_compilation_cost_reported_separately=True)
    result["retained_outputs"] = [{"path": p.name, **pin(p.read_bytes())}
                                 for p in sorted(OUTPUT.iterdir()) if p.is_file()]
    saved = save("RESULT.json", result)
    print(json.dumps({"key": KEY, "scientific_completed": result["scientific_completed"],
          "status": result["status"], "exit_code": code, "counts": COUNTS,
          "RESULT": saved}, sort_keys=True), flush=True)
    return code
