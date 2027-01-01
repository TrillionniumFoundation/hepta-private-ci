"""One bounded saved-data analysis, subordinate to a reviewed external timeout.

Only two new continuous projections and their original-row dual checks run. The\n42 prior fixtures and full feature/margin audit are not rerun.\nNo subprocess/model/SDK is created. Runtime, source, input and Root admission are
checked before importing any task arithmetic module. A final success requires
the external owner's real exit observation; a file alone is not sufficient.
"""
import time
ENTRY = time.monotonic()
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import types
import zipfile
import io

EXECUTION_ID = "wsp-bd719729-stage-a-remaining-projection-once-v2"
SOURCE_MODULES = ("bounded_io", "saved_stage_a_audit", "exact_affine_planner", "planner_checks", "resume_inputs")
MAX_TOTAL = 16 << 20
OUT = None
WRITTEN = {}
MATH = None

def require(value, message):
    if not value:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def desc(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}

def no_duplicate_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "DUPLICATE_KEY")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("NONFINITE_JSON_" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)

def plain_wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n").encode()

def stable(path, maximum=4 << 20):
    path = Path(path)
    require(path.is_absolute() and all(not p.is_symlink() for p in (path, *path.parents)), "ABSOLUTE_NONLINK_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= maximum, "REGULAR_BOUNDED_INPUT")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(maximum + 1)
        after, named = os.fstat(fd), path.lstat()
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
        require(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k) == getattr(named, k) for k in keys), "STABLE_COMPLETE_READ")
        return raw
    finally:
        os.close(fd)

def create(path, raw):
    require(type(raw) is bytes and len(raw) <= 4 << 20, "ARTIFACT_SIZE")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as f:
            require(f.write(raw) == len(raw), "COMPLETE_WRITE")
            f.flush()
            os.fsync(f.fileno())
    finally:
        os.close(fd)
    dfd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)
    require(stable(path) == raw, "CREATE_READBACK")

def persist(name, value):
    require(OUT is not None and Path(name).name == name and name not in WRITTEN, "CREATE_ONLY_FLAT_RESULT")
    raw = MATH.wire(value) if MATH is not None else plain_wire(value)
    require(len(WRITTEN) < 96 and sum(x["bytes"] for x in WRITTEN.values()) + len(raw) <= MAX_TOTAL,
            "BOUNDED_RESULT_TREE")
    create(OUT / name, raw)
    WRITTEN[name] = desc(raw)
    return WRITTEN[name]

def hard_trigger(signum, _frame):
    # CPython signal delivery is not an independent OS wall-clock watchdog.
    # Frozen external timeout remains necessary; saved prefixes are not deleted.
    os._exit(124 if signum == signal.SIGALRM else 152)

def set_limits():
    for kind, soft, hard in ((resource.RLIMIT_CPU, 40, 42), (resource.RLIMIT_AS, 512 << 20, 512 << 20),
                             (resource.RLIMIT_FSIZE, 4 << 20, 4 << 20), (resource.RLIMIT_CORE, 0, 0),
                             (resource.RLIMIT_NOFILE, 64, 64)):
        prior = resource.getrlimit(kind)
        require(prior[1] == resource.RLIM_INFINITY or hard <= prior[1], "EXISTING_HARD_LIMIT_SUFFICIENT")
        resource.setrlimit(kind, (soft, hard))
    affinity = os.sched_getaffinity(0)
    require(affinity, "CPU_AFFINITY_PRESENT")
    os.sched_setaffinity(0, {min(affinity)})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))

def bind(config_path):
    raw_config = stable(config_path, 65536)
    config = no_duplicate_json(raw_config)
    require(config["schema"] == "hepta.stage-a-remaining-projection.config.v2" and config["execution_id"] == EXECUTION_ID,
            "FROZEN_CONFIG_IDENTITY")
    root = Path(config["source_root"])
    freeze_raw = stable(root / "SOURCE_FREEZE.json", 131072)
    freeze = no_duplicate_json(freeze_raw)
    require(sha(freeze_raw) == config["source_freeze_sha256"] and freeze["execution_id"] == EXECUTION_ID,
            "CONFIG_FREEZE_IDENTITY")
    require(freeze["schema"] == "hepta.stage-a-remaining-projection.source-freeze.v2", "FREEZE_SCHEMA")
    source_raw = {}
    for name, expected in freeze["files"].items():
        require(type(name) is str and not Path(name).is_absolute() and ".." not in Path(name).parts, "RELATIVE_SOURCE_FILE")
        body = stable(root / name, 256 << 10)
        require(desc(body) == expected, "FROZEN_SOURCE_BYTE_IDENTITY_" + name)
        source_raw[name] = body
    require(desc(stable(Path(__file__).resolve(), 256 << 10)) == freeze["files"]["source/run_once.py"], "ACTUAL_ENTRY_IS_FROZEN_SOURCE")
    protocol = no_duplicate_json(source_raw["PROTOCOL.json"])
    require(protocol["execution_id"] == EXECUTION_ID and protocol["resources"] == {
        "cpu_count": 1, "address_space_bytes": 536870912, "cpu_soft_seconds": 40, "cpu_hard_seconds": 42,
        "work_seconds_from_entry": 40, "success_seconds_from_entry": 48, "python_alarm_seconds_from_entry": 49,
        "external_timeout_seconds": 55, "external_kill_after_seconds": 1, "outer_provider_limit_seconds": 60}, "EXACT_FIXED_RESOURCES")
    review_raw, admission_raw = stable(config["review_path"], 131072), stable(config["admission_path"], 131072)
    review, admission = no_duplicate_json(review_raw), no_duplicate_json(admission_raw)
    require(sha(review_raw) == config["review_sha256"]
            and review["schema"] == "hepta.stage-a-remaining-projection.source-review.v2"
            and review["review_pass"] is True
            and review["source_freeze_sha256"] == sha(freeze_raw), "INDEPENDENT_SOURCE_REVIEW")
    require(admission["schema"] == "hepta.stage-a-remaining-projection.root-admission.v2"
            and admission["execution_id"] == EXECUTION_ID
            and admission["source_freeze_sha256"] == sha(freeze_raw)
            and admission["source_review_sha256"] == sha(review_raw)
            and admission["remaining_projection_admitted"] is True, "ROOT_LIMITED_ANALYSIS_AUTHORITY")
    for key in ("model_execution", "new_samples", "actual_word_proposal", "checkpoint_materialization", "production_adoption", "automatic_retry"):
        require(admission[key] is False, "LIMITED_SCOPE_" + key)
    python = Path(sys.executable).resolve()
    runtime = {"path": str(python), **desc(stable(python, 32 << 20)), "version": sys.version}
    require(runtime == config["runtime"] == admission["runtime"], "ROOT_FROZEN_ACTUAL_INTERPRETER")
    require(sys.implementation.name == "cpython" and sys.version_info >= (3, 12) and sys.flags.isolated == 1
            and sys.flags.no_site == 1 and sys.flags.dont_write_bytecode == 1 and sys.flags.optimize == 0
            and sys.byteorder == "little", "ISOLATED_STDLIB_RUNTIME")
    require(config["original_zip"] == admission["original_zip"] and config["external_timeout"] == admission["external_timeout"]
            == {"seconds": 55, "kill_after_seconds": 1, "provider_seconds": 60}, "ROOT_EXTERNAL_OWNER_SCOPE")
    require(config["source_root"] == admission["source_root"] and config["output_root"] == admission["output_root"],
            "ROOT_OWNED_SOURCE_AND_OUTPUT_NAMESPACE")
    archive = stable(config["original_zip"]["path"])
    require(desc(archive) == {"bytes": 748086, "sha256": "6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"}
            == {k: config["original_zip"][k] for k in ("bytes", "sha256")}, "ROOT_ORIGINAL_ZIP")
    extra = []
    expected = {
        "failed_bundle": {"bytes": 838699, "sha256": "6a77e678b0504aba0296d989b7303fd9e4dd2359308337a61843a76f91fcf705"},
        "prior_external": {"bytes": 918, "sha256": "8229eb9e4c68330b0fd95f1dc9759bd7a6e754f0570a2895d56264ce0b804387"}}
    for key in ("failed_bundle", "prior_external"):
        require(config[key] == admission[key], "ROOT_BOUND_PRIOR_EVIDENCE_" + key)
        body = stable(config[key]["path"])
        require(desc(body) == expected[key] == {k: config[key][k] for k in ("bytes", "sha256")},
                "EXACT_PRIOR_EVIDENCE_" + key)
        extra.append(body)
    return config, raw_config, root, source_raw, freeze_raw, review_raw, admission_raw, runtime, archive, *extra

def install_task_module(name, body, root):
    require(name not in sys.modules, "FRESH_TASK_MODULE_NAMESPACE")
    module = types.ModuleType(name)
    module.__file__ = str(root / "source" / (name + ".py"))
    sys.modules[name] = module
    code = compile(body, module.__file__, "exec", dont_inherit=True)
    exec(code, module.__dict__)
    return module

def assert_no_forbidden_modules():
    forbidden = {"numpy", "scipy", "torch", "jax", "tensorflow", "hepta", "heptaruntime"}
    require(not any(name.split(".")[0] in forbidden for name in sys.modules), "NO_MODEL_NUMERIC_LIBRARY_SDK_IMPORT")

def package(config_raw, source_raw, freeze_raw, review_raw, admission_raw, archive, failed, external, phase_status):
    entries = [("original/TWO_PARAMETER_STAGE_A_COMPLETE.private.zip", archive),
               ("prior/StageA_Projection_Failed_v1_Complete.private.zip", failed),
               ("prior/ROOT_EXTERNAL_OBSERVATION.private.json", external),
               ("binding/RUN_CONFIG.private.json", config_raw), ("binding/SOURCE_FREEZE.json", freeze_raw),
               ("binding/SOURCE_REVIEW.json", review_raw), ("binding/ROOT_ADMISSION.private.json", admission_raw)]
    entries.extend(("frozen/" + name, body) for name, body in sorted(source_raw.items()))
    present = sorted(OUT.iterdir())
    require(len(present) <= 96 and all(p.is_file() and not p.is_symlink() for p in present),
            "WHOLE_ACTUAL_RAW_NAMESPACE")
    require(set(WRITTEN) <= {p.name for p in present}, "NO_DURABLE_FILE_DISAPPEARED")
    for path in present:
        body = stable(path)
        if path.name in WRITTEN:
            require(desc(body) == WRITTEN[path.name], "COMPLETE_SAVED_RESULT_SHA")
        entries.append(("actual/" + path.name, body))
    manifest = {"schema": "hepta.stage-a-remaining-projection.complete-manifest.v2", "execution_id": EXECUTION_ID,
                "phase_status": phase_status, "files": [{"path": n, **desc(b)} for n, b in entries],
                "manifest_excludes_itself": True, "external_terminal_not_inside_archive": True,
                "original_provider_failure_not_upgraded": True,
                "prior_v1_external_failure_preserved": True,
                "raw_partial_files_also_preserved": sorted(p.name for p in present if p.name not in WRITTEN)}
    entries.append(("COMPLETE_MANIFEST.private.json", plain_wire(manifest)))
    require(len(entries) <= 128 and sum(len(b) for _, b in entries) <= MAX_TOTAL, "WHOLE_PACKAGE_UNCOMPRESSED_CAP")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=False) as z:
        for name, body in entries:
            info = zipfile.ZipInfo(name, (2027, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, body)
    blob = stream.getvalue()
    require(len(blob) < (4 << 20) - 65536, "PACKAGE_AND_SUMMARY_PROFILE_CAP")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        require(z.testzip() is None and len(z.infolist()) == len(entries), "FINAL_PACKAGE_CRC")
        for name, body in entries:
            require(z.read(name) == body, "FINAL_PACKAGE_EXACT_READBACK")
    create(OUT.parent / "STAGE_A_REMAINING_PROJECTION_COMPLETE.private.zip", blob)
    return {"archive": desc(blob), "members": len(entries), "uncompressed_bytes": sum(len(b) for _, b in entries)}

def main():
    global OUT, MATH
    signal.signal(signal.SIGALRM, hard_trigger)
    signal.signal(signal.SIGXCPU, hard_trigger)
    signal.setitimer(signal.ITIMER_REAL, max(0.001, 49 - (time.monotonic() - ENTRY)))
    set_limits()
    sys.set_int_max_str_digits(100000)
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    bindings = None
    status, error, exit_code = "FAILED_BEFORE_ANALYSIS", None, 1
    try:
        bindings = bind(Path(args.config))
        config, config_raw, root, source_raw, freeze_raw, review_raw, admission_raw, runtime, archive, failed, external = bindings
        assert_no_forbidden_modules()
        OUT = Path(config["output_root"])
        require(OUT.is_absolute() and OUT.name == "actual_once" and not OUT.exists()
                and OUT.parent.is_dir() and all(not p.is_symlink() for p in (OUT.parent, *OUT.parent.parents)),
                "EXCLUSIVE_NEW_OUTPUT_NAMESPACE")
        shm = Path("/dev/shm").resolve()
        require(shm in OUT.parent.resolve().parents and OUT.parent.stat().st_dev == shm.stat().st_dev,
                "NEW_OUTPUT_MUST_BE_ON_DEV_SHM")
        space = os.statvfs(OUT.parent)
        require(space.f_bavail * space.f_frsize >= 64 << 20, "AT_LEAST_64_MIB_FREE_BEFORE_INTENT")
        OUT.mkdir(mode=0o700)
        persist("INTENT.private.json", {"execution_id": EXECUTION_ID, "automatic_retry": False,
                "source_freeze_sha256": sha(freeze_raw), "original_archive": desc(archive),
                "prior_failed_archive": desc(failed), "prior_external_observation": desc(external),
                "prior_v1_failure_is_not_retried": True, "fresh_limited_projection_execution": True,
                "entry_monotonic": ENTRY, "work_deadline_monotonic": ENTRY + 40,
                "success_deadline_monotonic": ENTRY + 48, "arithmetic_modules_loaded": 0,
                "input_numeric_decodes": 0, "runtime": runtime})
        require(time.monotonic() < ENTRY + 40, "ADMISSION_INSIDE_WORK_BUDGET")
        for name in SOURCE_MODULES:
            module = install_task_module(name, source_raw["source/" + name + ".py"], root)
            if name == "bounded_io":
                MATH = module
                MATH.WORK_DEADLINE = ENTRY + 40
            MATH.count("task_modules_compiled_and_loaded")
        persist("ACTUAL_ENVIRONMENT.private.json", {"runtime": runtime, "isolated_no_site": True,
                "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0),
                "rlimits": {n: list(resource.getrlimit(k)) for n, k in
                            (("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS), ("FSIZE", resource.RLIMIT_FSIZE))},
                "full_runtime_image_identity_claimed": False,
                "task_module_loads": dict(MATH.COUNTS), "stdlib_startup_internal_RNG_not_exhaustively_counted": True})
        resume, planner, checks = (sys.modules[n] for n in ("resume_inputs", "exact_affine_planner", "planner_checks"))
        rows, inherited = resume.load_remaining(archive, failed, external, persist)
        projections = {}
        for rep in ("hcsn", "ewma"):
            projections[rep] = checks.actual_projection(planner, rep, rows[rep], persist)
        MATH.check_time()
        require(MATH.COUNTS["actual_projection_calls_returned"] == 2, "TWO_FIXED_ACTUAL_PROJECTIONS_COMPLETE")
        for name, body in source_raw.items():
            require(stable(root / name, 256 << 10) == body, "SOURCE_UNCHANGED_AFTER_ANALYSIS")
        require(stable(config["original_zip"]["path"]) == archive, "ORIGINAL_ARCHIVE_UNCHANGED_AFTER")
        require(stable(config["failed_bundle"]["path"]) == failed
                and stable(config["prior_external"]["path"]) == external, "PRIOR_FAILED_EVIDENCE_UNCHANGED_AFTER")
        require(MATH.COUNTS["saved_halfspace_rows_decoded"] == 740
                and MATH.COUNTS["saved_fraction_objects_decoded"] == 2220
                and MATH.COUNTS["independent_point_original_slacks"] == 740,
                "EXACT_NEW_REMAINING_SCOPE")
        require(not any(k in MATH.COUNTS for k in
            ("fixed_fixture_records_durable", "independent_full_margin_rows",
             "original_feature_F64_fraction_decodes", "saved_q_F64_fraction_decodes",
             "current_field_F32_fraction_decodes", "planner_api_nearest_even_half_word_attempted",
             "planner_api_propose_primary_words_attempted", "planner_api_posterior_word_patch_attempted")),
             "NO_RERUN_FIXTURE_FEATURE_OR_ACTUAL_WORD_SCOPE")
        assert_no_forbidden_modules()
        status = "REMAINING_TWO_CONTINUOUS_PROJECTIONS_COMPLETED"
        persist("RESULT.private.json", {"schema": "hepta.stage-a-remaining-projection.result.v2",
                "execution_id": EXECUTION_ID, "status": status, "fixed_fixture_cases_rerun": 0,
                "fixed_fixture_cases_inherited": 42, "full_feature_margin_recomputations": 0,
                "saved_independent_audit_inherited_pass": True, "original_anchor_feasible_both_from_prior_audit": True,
                "prior_external_exit_code": 1, "prior_execution_remains_failed": True,
                "prior_actual_projection_calls_completed": 1, "new_actual_projection_calls_completed": 2,
                "cumulative_actual_projection_calls_completed": 3,
                "old_HCSN_point_not_reconstructed_from_missing_report": True,
                "alpha_zero_conflicts_inherited_both": True, "continuous_projection_checked_both": True,
                "counts": dict(MATH.COUNTS), "stage_a_original": desc(archive),
                "old_external_chain_exit3_preserved": True, "external_release_qualification_not_claimed": True,
                "actual_candidate_selected": False, "actual_weight_word_proposal_calls": 0,
                "actual_checkpoint_writes": 0, "model_score_filter_RNG_new_sample_calls": 0,
                "financial_NDU_or_quality_gain_claimed": False,
                "all_task_source_and_original_input_bytes_unchanged": True, "all_prior_failed_evidence_unchanged": True,
                "elapsed_before_result_fsync": time.monotonic() - ENTRY,
                "success_requires_external_exit0": True})
        exit_code = 0
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        status = "FAILED_ANALYSIS_OR_ADMISSION"
        if OUT is not None and OUT.is_dir() and time.monotonic() < ENTRY + 47:
            try:
                persist("FAILURE.private.json", {"schema": "hepta.stage-a-remaining-projection.failure.v2",
                        "execution_id": EXECUTION_ID, "error": error,
                        "counts_lower_bound": {} if MATH is None else dict(MATH.COUNTS),
                        "unreturned_fraction_operation_count": "UNKNOWN",
                        "no_retry": True, "elapsed_before_failure_fsync": time.monotonic() - ENTRY})
            except BaseException:
                pass
    archive_info = None
    if bindings is not None and OUT is not None and time.monotonic() < ENTRY + 46:
        try:
            _, config_raw, _, source_raw, freeze_raw, review_raw, admission_raw, _, archive, failed, external = bindings
            archive_info = package(config_raw, source_raw, freeze_raw, review_raw, admission_raw, archive, failed, external, status)
        except BaseException as exc:
            exit_code = 1
            error = {"type": type(exc).__name__, "message": str(exc)[:2000]}
            status = "PACKAGE_OR_FINAL_READBACK_FAILED"
    else:
        exit_code = 1
    if archive_info is None:
        exit_code = 1
    terminal = {"schema": "hepta.stage-a-remaining-projection.internal-terminal.v2", "execution_id": EXECUTION_ID,
                "phase_status": status, "intended_exit_code": exit_code, "error": error, "package": archive_info,
                "elapsed_before_terminal_fsync": time.monotonic() - ENTRY,
                "CPython_alarm_is_not_an_OS_watchdog": True, "external_exit_observation_required": True,
                "raw_prefix_must_be_collected_even_without_zip": True,
                "rusage": {"user_cpu": resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                           "system_cpu": resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                           "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    if OUT is not None and OUT.is_dir():
        try:
            create(OUT.parent / "INTERNAL_TERMINAL.private.json", plain_wire(terminal))
        except BaseException:
            exit_code = 1
    if time.monotonic() >= ENTRY + 48:
        exit_code = 1
    print(json.dumps({"execution_id": EXECUTION_ID, "phase_status": status, "intended_exit_code": exit_code,
                      "archive": archive_info, "elapsed_after_terminal_fsync": time.monotonic() - ENTRY,
                      "scientific_model_calls": 0, "external_terminal_required": True}, sort_keys=True), flush=True)
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())
