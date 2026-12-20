"""One bounded local reference run; no cloud environment or attestation emulation."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import types

LOCAL_ID = "ndu-shared-policy-range-normalized-local-reference-v1"
SOURCE_SHA = "1651e6f0f989c1c2706eae03915ffd8e13bd60632cdebcf98a3b6613f2f74520"
BUNDLE_SHA = "74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d"
MODULE = None
OUTPUT = None
COHORT_ENTRIES = 0


class LocalBudget(RuntimeError):
    pass


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def alarm(signum, frame):
    raise LocalBudget("local_entry_alarm58")


def set_limits():
    os.umask(0o077)
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(58)
    limits = {"CPU": (45, 46), "AS": (1 << 30, 1 << 30),
              "FSIZE": (4 << 20, 4 << 20), "NOFILE": (64, 64), "CORE": (0, 0)}
    for name, (soft, hard) in limits.items():
        kind = getattr(resource, "RLIMIT_" + name)
        old_soft, old_hard = resource.getrlimit(kind)
        new_hard = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
        new_soft = min(soft, new_hard)
        if old_soft != resource.RLIM_INFINITY:
            new_soft = min(new_soft, old_soft)
        resource.setrlimit(kind, (new_soft, new_hard))
    available = sorted(os.sched_getaffinity(0))
    need(bool(available), "nonempty_local_affinity")
    os.sched_setaffinity(0, {available[0]})
    old_nice = os.nice(0)
    if old_nice < 15:
        os.nice(15 - old_nice)
    with open("/proc/self/stat", "rb") as handle:
        process_stat = handle.read(8193)
    need(len(process_stat) <= 8192 and b") " in process_stat, "linux_process_birth")
    ticks = int(process_stat.rsplit(b") ", 1)[1].split()[19])
    tick_rate = os.sysconf("SC_CLK_TCK")
    need(ticks > 0 and tick_rate > 0, "valid_process_birth")
    return ticks / tick_rate


def main():
    global MODULE, OUTPUT
    birth = set_limits()
    need(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16),
         "fixed_local_cpython_3_12_16")
    need(sys.platform == "linux" and len(sys.argv) == 3, "local_linux_and_two_pins")
    root = Path(__file__).resolve().parent
    own_path = root / "run_local_reference.py"
    own_raw = own_path.read_bytes()
    contract_path = root / "CONTRACT.json"
    contract_raw = contract_path.read_bytes()
    need(len(own_raw) <= 32768 and digest(own_raw) == sys.argv[1], "local_entry_identity")
    need(len(contract_raw) <= 16384 and digest(contract_raw) == sys.argv[2], "local_contract_identity")
    local_contract = json.loads(contract_raw)
    need(local_contract["local_run_id"] == LOCAL_ID
         and local_contract["source_sha256"] == SOURCE_SHA
         and local_contract["bundle_sha256"] == BUNDLE_SHA
         and local_contract["iterations_per_profile"] == 96
         and local_contract["cohort_evaluation_cap"] == 227
         and local_contract["adam_updates"] == 192
         and local_contract["constraint_units"] == "exact-complete-support-range-normalized"
         and local_contract["normal_colab_attestation_claimed"] is False,
         "local_contract_scope")
    source_path = root / "shared_policy_range_normalized.py"
    source = source_path.read_bytes()
    bundle_path = root.parent / "shared_policy_ndu_training_v1/original_inputs_v2.zip"
    bundle = bundle_path.read_bytes()
    need(len(source) == 59862 and digest(source) == SOURCE_SHA, "fixed_2267_range_normalized_source")
    need(len(bundle) == 670503 and digest(bundle) == BUNDLE_SHA, "fixed_original_bundle")
    need(0 <= time.clock_gettime(time.CLOCK_BOOTTIME) - birth <= 45.0
         and time.process_time() <= 32.0, "whole_process_prefix_budget")
    output = root / "actual_local_normalized"
    need(not output.exists() and not output.is_symlink(), "create_only_local_output_directory")
    output.mkdir(mode=0o700)
    OUTPUT = output
    os.chdir(output)
    module = types.ModuleType("hepta_shared_policy_range_normalized_local_reference")
    module.__file__ = str(source_path)
    sys.modules[module.__name__] = module
    exec(compile(source, str(source_path), "exec"), module.__dict__)
    MODULE = module
    original_cohort = module.cohort
    def bounded_cohort(*args, **kwargs):
        global COHORT_ENTRIES
        if COHORT_ENTRIES >= 227:
            raise LocalBudget("local_cohort_entry_cap227")
        COHORT_ENTRIES += 1
        return original_cohort(*args, **kwargs)
    # Only the call-entry budget guard is rebound; no mathematical body or argument changes.
    module.cohort = bounded_cohort
    # The true Linux process birth is supplied to the mathematical work budget.
    # The module's cloud main and cloud admit_environment are never called.
    module.PROCESS_BIRTH = birth
    module.budget()
    observed_limits = {name: list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
                       for name in ("CPU", "AS", "FSIZE", "NOFILE", "CORE")}
    environment = {
        "profile": "explicit_local_reference_cpu32_wall45_v1", "local_run_id": LOCAL_ID,
        "logical_task": module.TASK, "colab_run_id_not_executed_by_this_entry": module.RUN_ID,
        "source_sha256": SOURCE_SHA, "source_bytes": len(source),
        "entry_sha256": digest(own_raw), "local_contract_sha256": digest(contract_raw),
        "pid": os.getpid(), "parent_pid": os.getppid(), "linux_process_birth_boottime": birth,
        "python": sys.version, "python_executable": sys.executable,
        "python_executable_resolved": str(Path(sys.executable).resolve()),
        "platform": sys.platform, "kernel_release": os.uname().release,
        "observed_rlimits": observed_limits, "affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.nice(0), "input_path": str(bundle_path), "output_path": str(output),
        "normal_colab_environment_gate_called": False, "normal_colab_attestation_claimed": False,
        "aggregate_kernel_or_account_resource_limit_claimed": False,
        "dedicated_cgroup_enforcement_claimed": False,
        "cloud_environment_or_globals_mocked": False, "mathematical_function_bodies_modified": False,
        "cohort_entry_rebound_only_for_hard_count_guard": True, "cohort_entry_cap": 227,
        "work_wall_origin": "actual Linux process birth including entry and module loading",
        "work_cpu_origin": "whole current process CPU including entry and module loading",
        "same_float_words_as_other_python_or_Torch_claimed": False,
        "bundle": {"bytes": len(bundle), "sha256": BUNDLE_SHA},
    }
    module.require(len(environment["affinity"]) == 1 and environment["nice"] >= 15,
                   "actual_local_affinity_and_nice")
    members, contract, theta = module.unpack_originals(bundle)
    problems, admitted = module.admit_problem(members)
    admission = {"schema": module.SCHEMA + ".admission", "complete": True,
                 "environment": environment, "input_contract": contract, "problem": admitted,
                 "modes": list(module.MODES),
                 "all_original_kappa": [[module.pair(v) for v in p["kappa"]] for p in problems],
                 "quality_feasibility": [{"context_for_audit_only": c,
                     "exact_support_rows": p["support_feasible"],
                     "constant_quality": [module.pair(v) if v is not None else None for v in p["constant"]]}
                     for c, p in enumerate(problems)],
                 "method": module.METHOD_SPEC,
                 "dual_step": {"per_request_normalized_residual_step": 4.0,
                               "equivalent_globally_averaged_normalized_L_dual_gradient_step": 32.0,
                               "raw_row_units": "see problem.constraint_scales"},
                 "same_initial_theta_and_zero_duals_for_both_training_profiles": True,
                 "original_model_and_tree_sources_executed": False, "training_started": False}
    module.save("ADMISSION.json", admission)
    check = module.verify_gradient(theta, problems)
    module.save("GRADIENT_CHECK.json", check)
    if not check["passed"]:
        raise ArithmeticError("GRADIENT_CHECK_FAILED_NO_TRAINING")
    zero = [[0.0] * 4 for _ in range(8)]
    actual_laws = [[[module.Fraction(v, 16) for v in row] for row in p["actual_counts"]] for p in problems]
    actual_baseline = module.assess_laws(problems, actual_laws, "saved_actual_677d_original_NN_D16")
    continuous_initial = {}
    for name in module.PROFILE_NAMES:
        continuous_initial[name], _ = module.cohort(theta, zero, name, problems, False)
    trained, trajectories = [], {}
    for name in module.TRAIN_PROFILES:
        result, trajectory = module.train_one(theta, problems, name)
        trained.append(result)
        trajectories[name] = trajectory
    module.save("TRACE.json", {"schema": module.SCHEMA + ".trace", "complete": True,
                "method": module.METHOD_SPEC,
                "duals_and_lagrangian_use_normalized_constraint_units": True,
                "roots_quality_margins_and_feasibility_use_original_raw_units": True,
                "iteration_zero_is_initial_state": True, "trajectories": trajectories,
                "iteration_selection_used_training_only": True,
                "numeric_margin": module.QUALITY_MARGIN,
                "feasibility_rule": contract["fixed_recipe"]["feasibility_rule"]})
    candidates = [module.candidate_assessment(result, problems) for result in trained]
    module.save("CANDIDATES.json", {"schema": module.SCHEMA + ".candidates", "complete": True,
                "method": module.METHOD_SPEC,
                "actual_saved_D16_baseline": actual_baseline,
                "continuous_initial_reference_distinct_from_actual_baseline": continuous_initial,
                "candidates": candidates, "candidate_selection_precedes_integer_assessment": True,
                "integer_assessment_does_not_reselect_iterates": True})
    module.require(module.raw_file(bundle_path, 4 << 20) == bundle, "input_bundle_unchanged_after_work")
    module.require(module.raw_file(source_path, 131072) == source
                   and module.raw_file(own_path, 32768) == own_raw
                   and module.raw_file(contract_path, 16384) == contract_raw,
                   "sources_and_contract_unchanged_after_work")
    module.require(module.COUNTERS["adam_updates"] == 192
                   and module.COUNTERS["dual_row_updates"] == 6144
                   and module.COUNTERS["integer_node_allocations"] == 144
                   and module.COUNTERS["finite_difference_evaluations"] == 16
                   and module.COUNTERS["cohort_evaluations"] == COHORT_ENTRIES == 227,
                   "complete_fixed_training_counts")
    module.budget()
    result = {"schema": module.SCHEMA + ".local-reference-result",
              "status": "COMPLETED_SHARED_POLICY_REFERENCE_TRAINING_LOCAL", "complete": True,
              "logical_task": module.TASK, "local_run_id": LOCAL_ID,
              "method": module.METHOD_SPEC, "constraint_scales": admitted["constraint_scales"],
              "cohort_entry_attempts": COHORT_ENTRIES,
              "source_sha256": SOURCE_SHA, "entry_sha256": digest(own_raw),
              "local_contract_sha256": digest(contract_raw), "bundle_sha256": BUNDLE_SHA,
              "current_checkpoint": module.CHECKPOINT, "floor_checkpoint": module.FLOOR_CHECKPOINT,
              "modes": list(module.MODES), "training_only": True, "development_inputs_used": False,
              "candidates": [{"profile": c["training_profile"], "status": c["selection_status"],
                  "selected_iteration": c["selected_iteration"], "policy_f32_sha256": c["policy_f32_sha256"],
                  "continuous_selected_feasible": c["selected_continuous_numerical_feasible"],
                  "reference_integer_32_floors_pass": c["reference_integer_assessment"]["all_32_exact_quality_floors_pass"],
                  "reference_integer_three_profile_means": c["reference_integer_assessment"]["three_profile_float_means"]}
                  for c in candidates],
              "counters_before_final_publication": dict(module.COUNTERS),
              "cpu_seconds_before_final_publication": time.process_time(),
              "process_wall_seconds_before_final_publication": module.elapsed(),
              "other_output_pins": dict(module.WRITTEN), "input_unchanged_after_work": True,
              "sources_and_contract_unchanged_after_work": True,
              "actual_Torch_or_codec_or_generator_calls": 0, "new_random_trials": 0,
              "old_model_tree_source_imports": 0, "full_checkpoint_created": False,
              "normal_colab_attestation_claimed": False,
              "true_environment_generalization_or_deployment_claimed": False,
              "normal_exit_zero_and_all_five_files_required": True,
              "local_environment": environment}
    module.save("RESULT.json", result)
    module.require(set(module.WRITTEN) == set(module.OUTPUT_NAMES), "complete_five_outputs")
    module.budget()
    signal.alarm(0)
    print(json.dumps({"complete": True, "status": result["status"], "local_run_id": LOCAL_ID,
                      "files": len(module.WRITTEN), "bytes": sum(v["bytes"] for v in module.WRITTEN.values()),
                      "cpu_seconds": time.process_time(), "process_wall_seconds": module.elapsed(),
                      "checks": module.COUNTERS["checks"], "pins": module.WRITTEN}, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        signal.alarm(0)
        resource_failure = isinstance(error, (LocalBudget, MemoryError, OSError))
        if MODULE is not None:
            resource_failure = resource_failure or isinstance(error, MODULE.BudgetLimit)
        failure = {"schema": "hepta.shared-policy.local-reference-failure.v1", "complete": False,
                   "status": "UNKNOWN_RESOURCE_OR_PUBLICATION_PREFIX" if resource_failure else "FAILED_INPUT_OR_NUMERIC_CHECK",
                   "local_run_id": LOCAL_ID, "cohort_entry_attempts": COHORT_ENTRIES,
                   "error_type": type(error).__name__, "reason": str(error)[:240],
                   "completed_output_pins": dict(MODULE.WRITTEN) if MODULE is not None else {},
                   "counters": dict(MODULE.COUNTERS) if MODULE is not None else {},
                   "cpu_seconds": time.process_time(),
                   "process_wall_seconds": MODULE.elapsed() if MODULE is not None else None,
                   "normal_colab_attestation_claimed": False, "retry_or_extra_optimizer_steps": False,
                   "adopted": False}
        if MODULE is not None and OUTPUT is not None and not (OUTPUT / "RESULT.json").exists():
            try:
                MODULE.save("RESULT.json", failure)
            except BaseException:
                pass
        print(json.dumps(failure, sort_keys=True, allow_nan=False), flush=True)
        raise SystemExit(1)
