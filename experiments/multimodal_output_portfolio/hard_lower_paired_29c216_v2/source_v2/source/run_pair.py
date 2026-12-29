"""Root-authorized paired normal. One fixed update per independently reset arm."""
from pathlib import Path
import argparse
import json
import os
import resource
import selectors
import shutil
import signal
import struct
import subprocess
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import hl_contract as C
from hl_io import Writer, read, write, stream_pin, source_map, copy_sources, archive_tree, json_bytes, durable_directory, sync_directory
from hl_admission import admit_source, environment


def child(root, source_sha, identity, arm, kind, argv, output_root, controls, *, seconds, final_fork=False):
    """Bounded complete pipes and real process control, with no automatic retry."""
    name = arm + "_" + kind; began = time.monotonic(); proc = None
    errors = []; timed_out = False; launch_error = None
    paths = {s: controls.root / (name + "." + s + ".original") for s in ("stdout", "stderr")}
    request = {"schema": "ndu.mm4.hard-lower.child-request.v1", "arm": arm, "kind": kind,
        "source_manifest_sha256": source_sha, "run_identity": identity, "argv": argv,
        "cwd": str(root), "output_root": str(output_root), "wall_seconds": seconds,
        "inherited_parent_CPU_soft_hard": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "inherited_parent_AS_soft_hard": list(resource.getrlimit(resource.RLIMIT_AS)), "retry": False}
    controls.save(name + ".REQUEST.json", request)
    env = dict(os.environ); env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0",
        "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1"})
    handles = {s: paths[s].open("xb") for s in paths}
    for handle in handles.values(): handle.flush(); os.fsync(handle.fileno())
    sync_directory(controls.root)
    stats = {s: {"seen": 0, "stored": 0, "eof": False, "truncated": False} for s in paths}
    sel = selectors.DefaultSelector(); stopped_at = None
    def kill(reason):
        nonlocal stopped_at
        if proc is not None and proc.poll() is None:
            try: os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError: pass
        if stopped_at is None: stopped_at = time.monotonic()
        errors.append(reason)
    try:
        proc = subprocess.Popen(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        controls.save(name + ".START.json", {"pid": proc.pid, "started": True,
            "run_identity": identity, "arm": arm, "kind": kind})
        if final_fork:
            # Only this parent lowers its hard bounds AFTER the last child
            # inherited ceilings sufficient for its own admitted limits.
            resource.setrlimit(resource.RLIMIT_CPU, (C.OUTER_CPU_SOFT, C.OUTER_FINAL_CPU_HARD))
            resource.setrlimit(resource.RLIMIT_AS, (C.OUTER_AS, C.OUTER_AS))
        for stream in ("stdout", "stderr"):
            pipe = getattr(proc, stream); os.set_blocking(pipe.fileno(), False)
            sel.register(pipe, selectors.EVENT_READ, stream)
        while sel.get_map():
            now = time.monotonic()
            if now - began > seconds and stopped_at is None:
                timed_out = True; kill("fixed_child_wall_deadline")
            if stopped_at is not None and now - stopped_at > 5:
                errors.append("pipe_EOF_not_observed_after_bounded_kill_drain"); break
            for key, _ in sel.select(0.1):
                stream = key.data
                try: data = os.read(key.fileobj.fileno(), 65536)
                except BlockingIOError: continue
                if not data:
                    stats[stream]["eof"] = True; sel.unregister(key.fileobj); key.fileobj.close(); continue
                item = stats[stream]; item["seen"] += len(data)
                remaining = max(0, C.CHILD_LOG_CAP - item["stored"])
                kept = data[:remaining]
                handles[stream].write(kept); handles[stream].flush(); os.fsync(handles[stream].fileno())
                item["stored"] += len(kept)
                if len(kept) != len(data):
                    item["truncated"] = True
                    if stopped_at is None: kill("child_" + stream + "_fixed_log_cap")
            if proc.poll() is not None and stopped_at is None:
                # A descendant retaining a pipe cannot keep the outer alive.
                stopped_at = time.monotonic()
        if proc.poll() is None: kill("child_pipe_closed_before_terminal")
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: kill("child_terminal_wait_exceeded")
    except BaseException as exc:
        launch_error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        kill("child_control_exception")
        if proc is not None:
            try: proc.wait(timeout=5)
            except BaseException as wait_error: errors.append("wait_after_exception:" + repr(wait_error))
    finally:
        sel.close()
        for handle in handles.values(): handle.flush(); os.fsync(handle.fileno()); handle.close()
    for stream in paths:
        pin = controls.adopt_existing(paths[stream].name, C.CHILD_LOG_CAP)
        stats[stream]["file"] = {"path": str(paths[stream]), **pin}
    result = {"schema": "ndu.mm4.hard-lower.child-control.v1", "arm": arm, "kind": kind,
        "source_manifest_sha256": source_sha, "run_identity": identity, "output_root": str(output_root),
        "request": request, "pid": None if proc is None else proc.pid,
        "returncode": None if proc is None else proc.returncode, "timed_out": timed_out,
        "launch_error": launch_error, "errors": errors, "streams": stats,
        "wall_seconds": time.monotonic() - began, "no_retry": True}
    result["complete_streams"] = all(v["eof"] and not v["truncated"] and v["seen"] == v["stored"] for v in stats.values())
    result["passed"] = (proc is not None and proc.returncode == 0 and not timed_out
        and launch_error is None and not errors and result["complete_streams"])
    pin = controls.save(name + ".CONTROL.json", result)
    return result, {"path": str(controls.root / (name + ".CONTROL.json")), **pin}


def admitted_readback(path, child_result, identity, source_sha, arm):
    raw, pin = read(path); value = json.loads(raw)
    if (not child_result["passed"] or value.get("passed") is not True
            or value["arm"] != arm or value["run_identity"] != identity
            or value["source_manifest_sha256"] != source_sha or value["math_passed"] is not True
            or value["all_typed_graphs_validated"] is not True or value["whole_archive_readback"] is not True):
        raise ValueError("Same source, math and independently completed full return/archive readback")
    archive = value["archive"]
    if stream_pin(archive["path"], C.ARM_ARCHIVE_CAP) != {k: archive[k] for k in ("bytes", "sha256")}:
        raise ValueError("The complete arm archive remains the reader's actual original")
    return value, {"path": str(path), **pin}


def pair_comparison(output, identity, source_sha, controls):
    values = {arm: json.loads(read(output / (arm + "_math") / "RESULT.json")[0]) for arm in C.ARMS}
    j, d = values["joint"], values["direct"]
    checks = {"same_run": j["run_identity"] == d["run_identity"] == identity,
        "same_source": j["source_manifest_sha256"] == d["source_manifest_sha256"] == source_sha,
        "same_complete_before_words": j["before_words"] == d["before_words"],
        "same_before_owner_control": (j["before_owner"], j["before_control"]) == (d["before_owner"], d["before_control"]),
        "same_lower_definition": j["terminal_definition_identity"] == d["terminal_definition_identity"],
        "same_cohort": j["cohort_identity"] == d["cohort_identity"],
        "same_actual_fee_contracts": j["fee_contracts"] == d["fee_contracts"],
        "same_target_law": j["target_cache"]["target_law_identity"] == d["target_cache"]["target_law_identity"],
        "fixed_mask15": d["fixed_Direct_training_mask"] == 15,
        "fixed_step": j["scope"]["same_fixed_step"] == d["scope"]["same_fixed_step"] == "1/16",
        "Direct_controls_frozen": d["scope"]["Direct_control_blocks_functionally_inactive_and_frozen"] is True}
    payloads = {arm: json.loads(read(output / (arm + "_math") / "BEFORE_STATIC_PAYLOADS.json")[0]) for arm in C.ARMS}
    checks["all128_before_static_payload_bytes_same"] = payloads["joint"] == payloads["direct"] and len(payloads["joint"]) == 128
    checks["same_before_static15_CE_word"] = struct.pack("<d", j["hard_before"]["constant_static_values"][15]) == struct.pack("<d", d["hard_before"]["fixed_static15_value"])
    report = {"schema": "ndu.mm4.hard-lower.matched-pair-comparison.v1", "checks": checks,
        "joint_hard_before": j["hard_before"], "joint_hard_after": j["hard_after"],
        "direct_hard_before": d["hard_before"], "direct_hard_after": d["hard_after"],
        "joint_lower_before_after": [j["before_lower"], j["after_lower"]],
        "direct_lower_before_after": [d["before_lower"], d["after_lower"]],
        "joint_recursive_minus_Direct_static15": j["hard_after"]["recursive_NDU"] - d["hard_after"]["fixed_static15_value"],
        "same_external_CE_joint_minus_Direct_static15": j["hard_after"]["external_CE"] - d["hard_after"]["fixed_static15_value"],
        "same_static15_joint_minus_Direct_static15": j["hard_after"]["constant_static_values"][15] - d["hard_after"]["fixed_static15_value"],
        "lower_objectives_have_different_fixed_control_graphs": True,
        "no_after_model_selection_or_automatic_adoption": True,
        "all_negative_hard_results_are_valid_observations": True,
        "previously_exposed_development_only": True, "heldout_or_generalization_claim": False}
    controls.save("PAIR_COMPARISON.before_check.json", report)
    if not all(checks.values()): raise ValueError("Same-start same-law independent Direct admission failed")
    return report


def main(a):
    began = time.monotonic(); root = Path(a.root); output = Path(a.output)
    durable_directory(output); controls_root = output / "control"; durable_directory(controls_root)
    controls = Writer(controls_root, cap=64 << 20)
    resource.setrlimit(resource.RLIMIT_CPU, (C.OUTER_CPU_SOFT, C.OUTER_INHERITED_CPU_HARD))
    resource.setrlimit(resource.RLIMIT_AS, (C.OUTER_AS, C.CHILD_AS))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (C.ARM_ARCHIVE_CAP, C.ARM_ARCHIVE_CAP))
    primary = None; cleanup = []; results = {}; matched = None; archive = None
    source_before = None; current_process = None
    try:
        admitted = admit_source(root, a.source_sha, a.binding, a.binding_sha)
        if Path(admitted["root_binding"]["output_root"]) != output:
            raise ValueError("One root-owned actual output path, not a second attempt")
        controls.save("ADMISSION.json", admitted)
        binding_raw, _ = read(a.binding)
        controls.raw("ROOT_RUN_BINDING.original.json", binding_raw)
        pub = admitted["root_binding"]["publication"]
        root_review_raw, _ = read(pub["root_review"]["path"])
        controls.raw("ROOT_SOURCE_REVIEW.original.json", root_review_raw)
        env = environment(root); controls.save("ENVIRONMENT_BEFORE.json", env)
        source_before = copy_sources(root, a.source_sha, controls)
        controls.save("SOURCE_BEFORE.json", source_before)
        disk = shutil.disk_usage(output)
        controls.save("DISK_ADMISSION.before_check.json", {"total": disk.total, "used": disk.used,
            "free": disk.free, "required_free": C.FREE_DISK, "limits": C.limits()})
        if disk.free < C.FREE_DISK: raise ValueError("Actual12GiB free-space gate before any model")
        python = env["lock"]["python"]["path"]
        for arm in C.ARMS:
            if time.monotonic() - began >= C.OUTER_WALL - 60:
                raise TimeoutError("No next scientific arm without remaining outer budget")
            math_root, reader_root = output / (arm + "_math"), output / (arm + "_readback")
            args = [python, "-I", "-B", "-u", str(root / "source/run_arm.py"), "--root", str(root),
                "--source-sha", a.source_sha, "--binding", a.binding, "--binding-sha", a.binding_sha,
                "--output", str(math_root), "--arm", arm]
            if arm == "direct":
                previous = results["joint"]; export = output / "joint_math/FROZEN_LOWER_EXPORT.json"
                export_pin = stream_pin(export, C.FILE_CAP)
                if previous["readback"]["files"]["FROZEN_LOWER_EXPORT.json"] != export_pin:
                    raise ValueError("Frozen pre-update definition is the admitted Joint original")
                args += ["--joint-export", str(export), "--joint-export-sha", export_pin["sha256"],
                    "--joint-readback", previous["readback_pin"]["path"],
                    "--joint-readback-sha", previous["readback_pin"]["sha256"]]
            available = C.OUTER_WALL - (time.monotonic() - began) - 45
            if available < 1: raise TimeoutError("No remaining child allowance")
            math, math_control = child(root, a.source_sha, a.binding_sha, arm, "math", args,
                math_root, controls, seconds=min(C.MATH_WALL + 35, available))
            results[arm] = {"math": math, "math_control": math_control, "reader_started": False}
            # A reader runs even after failed math, to preserve its exact prefix.
            # No candidate retry or proposal change is possible here.
            available = C.OUTER_WALL - (time.monotonic() - began) - 35
            if available < 1: raise TimeoutError("No remaining prefix-readback allowance")
            args = [python, "-I", "-B", "-u", str(root / "source/finish_arm.py"), "--root", str(root),
                "--source-sha", a.source_sha, "--math-root", str(math_root), "--arm", arm,
                "--run-identity", a.binding_sha, "--output", str(reader_root),
                "--child-control", math_control["path"], "--child-control-sha", math_control["sha256"]]
            reader, reader_control = child(root, a.source_sha, a.binding_sha, arm, "readback", args,
                reader_root, controls, seconds=min(C.READBACK_WALL + 10, available),
                final_fork=(arm == "direct"))
            results[arm].update({"reader_started": True, "reader": reader, "reader_control": reader_control})
            raw_readback = reader_root / "READBACK_RESULT.json"
            if raw_readback.exists():
                raw, raw_pin = read(raw_readback)
                controls.raw(arm + ".READBACK_RETURN.unadmitted.original.json", raw)
                results[arm]["readback_return_unadmitted"] = json.loads(raw)
                results[arm]["readback_return_pin"] = {"path": str(raw_readback), **raw_pin}
            if not math["passed"]:
                raise RuntimeError("Original " + arm + " math failed; retain readback, do not start next arm")
            proof, proof_pin = admitted_readback(reader_root / "READBACK_RESULT.json", reader,
                a.binding_sha, a.source_sha, arm)
            results[arm].update({"readback": proof, "readback_pin": proof_pin})
            controls.raw(arm + ".READBACK_RESULT.original.json", read(proof_pin["path"])[0])
            controls.raw(arm + ".RESULT.original.json", read(math_root / "RESULT.json")[0])
        matched = pair_comparison(output, a.binding_sha, a.source_sha, controls)
        controls.save("PAIR_COMPARISON.json", matched)
    except BaseException as exc:
        primary = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (C.OUTER_CPU_SOFT, C.OUTER_FINAL_CPU_HARD))
        resource.setrlimit(resource.RLIMIT_AS, (C.OUTER_AS, C.OUTER_AS))
        source_after = source_map(root, a.source_sha)
        controls.save("SOURCE_AFTER.json", source_after)
        if source_before is not None and source_before != source_after: raise ValueError("Frozen source changed")
    except BaseException as exc: cleanup.append({"stage": "source_and_parent_close", "error": repr(exc)})
    passed_before_archive = primary is None and not cleanup and matched is not None and len(results) == 2
    result = {"schema": "ndu.mm4.hard-lower.paired-result.v1", "passed": passed_before_archive,
        "source_manifest_sha256": a.source_sha, "run_identity": a.binding_sha,
        "profile": C.PROFILE, "normal_key": C.NORMAL_KEY, "original_error": primary,
        "cleanup_errors": cleanup, "arms": results, "paired_comparison": matched,
        "not_started_arms": [arm for arm in C.ARMS if arm not in results],
        "same_before_independent_one_step": True, "automatic_adoption": False,
        "N7_or_holdout_access": False, "original_successful_pure8_not_rerun": True,
        "wall_seconds_before_control_archive": time.monotonic() - began,
        "resources_parent": list(resource.getrusage(resource.RUSAGE_SELF)),
        "resources_all_children": list(resource.getrusage(resource.RUSAGE_CHILDREN)),
        "per_process_limits_not_a_single_aggregate_CPU_measurement": True,
        "actual_math_archives_remain_separate_complete_artifacts": True,
        "control_archive_gate_still_required": True}
    controls.save("RESULT.before_archive.json", result)
    try:
        archive = archive_tree(controls_root, output / "CONTROL.original.zip", cap=128 << 20)
        write(output / "CONTROL_ARCHIVE_READBACK.json", json_bytes(archive))
    except BaseException as exc:
        cleanup.append({"stage": "complete_control_archive", "type": type(exc).__name__,
                        "message": str(exc), "traceback": traceback.format_exc()})
    passed = passed_before_archive and archive is not None and not cleanup
    receipt = {"schema": "ndu.mm4.hard-lower.paired-receipt.v1", "passed": passed,
        "source_manifest_sha256": a.source_sha, "run_identity": a.binding_sha,
        "original_error": primary, "cleanup_errors": cleanup,
        "control_archive": None if archive is None else archive["archive"],
        "arm_archives": {arm: {"reported_archive": value["readback_return_unadmitted"]["archive"],
            "completed_arm_admission": "readback" in value}
            for arm, value in results.items() if "readback_return_unadmitted" in value},
        "existing_output_files_never_deleted_on_failure": True,
        "wall_seconds": time.monotonic() - began, "negative_gain_does_not_make_execution_fail": True,
        "no_scientific_retry": True, "normal_exit_zero_requires_all_archives": True}
    write(output / "RECEIPT.json", json_bytes(receipt))
    print(json.dumps({"passed": passed, "output": str(output), "error": primary,
                      "cleanup_errors": cleanup, "arm_archives": receipt["arm_archives"]}, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("root", "source-sha", "binding", "binding-sha", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    raise SystemExit(main(args))
