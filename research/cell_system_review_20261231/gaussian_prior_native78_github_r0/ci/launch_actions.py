"""Original held cgroup/pidfd qualification; stages never retry or overlap."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

START = time.monotonic()
C = None
WORK = None
OBSERVATIONS = []


def bootstrap():
    capsule = Path(sys.argv[1]).resolve()
    raw = (capsule / "CONTROL_MANIFEST_R1.json").read_bytes()
    if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("reviewed control manifest")
    manifest = json.loads(raw)
    for name in ("ci_common.py", "held_service.py"):
        code = (capsule / "ci" / name).read_bytes()
        wanted = manifest["files"]["ci/" + name]
        if len(code) != wanted["bytes"] or hashlib.sha256(code).hexdigest() != wanted["sha256"]:
            raise ValueError("controller source pin before import")
    sys.path.insert(0, str(capsule / "ci"))
    import ci_common
    import held_service
    return capsule, ci_common, held_service


def run_one(held, stage, protocol, protocol_pin, binding, extra=()):
    phase_work = WORK / "services" / stage
    phase_work.mkdir(parents=True, mode=0o700)
    (phase_work / "control").mkdir(mode=0o700)
    held.C, held.WORK = C, phase_work
    held.STATE = {"schema": "hepta.prior-migration.original-service.r1",
                  "actions": binding["actions"], "tools": binding["control_tools"],
                  "environment": binding["native_process_environment"],
                  "invocation": None, "stage": stage}
    held.PIDFD, held.CGFD, held.STOP_ATTEMPTED = None, None, False
    try:
        held.run_service(stage, protocol, protocol_pin, binding, extra)
    finally:
        C.save(phase_work / "ORIGINAL_CONTROL.private.json", held.STATE, 4 << 20)
        OBSERVATIONS.append({"stage": stage, "control":
                             C.pin(C.read(phase_work / "ORIGINAL_CONTROL.private.json", 4 << 20))})
    C.need(held.STATE.get("systemd_scope_closed") is True and
           not held.STATE.get("service_cleanup_error"), "original service closed")
    output = WORK / "stages" / stage
    result_raw = C.read(output / "raw/RESULT.json", 4 << 20)
    closed = C.strict(C.read(output / "CLOSED.json", 4 << 20))
    stdout = C.read(phase_work / "control/NATIVE_STDOUT.txt", 1 << 20)
    stderr = C.read(phase_work / "control/NATIVE_STDERR.txt", 1 << 20)
    result = C.strict(result_raw)
    C.need(stderr == b"" and result["status"] == "passed" and result["stage"] == stage and
           closed["result"] == C.pin(result_raw) == C.strict(stdout)["result"] and
           C.pin(C.read(output / "STAGE_RAW.zip", 66 << 20)) == closed["archive"]["archive"] and
           not (output / "FAILURE.json").exists(), "complete result/archive/no failure with outer0")
    return result, closed, held.STATE


def main():
    global C, WORK
    capsule, C, held = bootstrap()
    actions = C.context()
    phase = actions["phase"]
    wall = 290 if phase == "reference" else 590
    C.limits(45, 50, wall)
    manifest_raw, unused = C.verify_capsule(capsule, sys.argv[2])
    WORK = C.work_path(actions)
    C.need(WORK.is_dir(), "original preparation exists")
    control = WORK / "control"
    C.write_new(control / "DISPATCH_ONCE", b"sole original phase request\n")
    binding_raw = C.read(control / "PREEXECUTION_BINDING.private.json")
    binding = C.strict(binding_raw)
    C.need(C.strict(C.read(control / "PREPARATION_CLOSED.json"))["binding"] == C.pin(binding_raw) and
           binding["source_manifest"] == C.pin(manifest_raw) and binding["actions"] == actions and
           binding["official_calls_so_far"] == binding["reference_calls_so_far"] ==
           binding["native_calls_so_far"] == 0, "actual prepared immutable binding")
    root = WORK / "frozen"
    protocol_raw = C.read(root / "PROTOCOL_R1.private.json", 4 << 20)
    protocol_pin = C.pin(protocol_raw)
    C.need(protocol_pin == binding["protocol"], "exact runtime protocol")
    protocol = C.strict(protocol_raw)
    C.need(protocol["execution_identity"] == actions and protocol["work"] == str(WORK) and
           protocol["frozen_root"] == str(root), "original execution scope")
    if phase == "reference":
        result, closed, state = run_one(held, "reference", protocol, protocol_pin, binding)
        C.need(result["standard_evaluations"] == 51 and result["success"] == 13 and
               result["core_refusal"] == 38 and result["native_calls"] == 0,
               "reference-only counts; native remains blocked")
    else:
        result, closed, state = run_one(held, "compile", protocol, protocol_pin, binding)
        C.need(result["native_calls"] == 0, "compile stage never invokes native")
        artifact = WORK / "stages/compile/raw/PRIOR_MIGRATION.so"
        dependency = {
            "schema": "hepta.prior-migration.compile-closure.r1", "protocol": protocol_pin,
            "original_service_exit_zero": True, "original_group_closed": True,
            "original_service_invocation": state["invocation"],
            "compile_result": closed["result"], "compile_archive": closed["archive"]["archive"],
            "artifact_path": str(artifact), "artifact": result["artifact"]}
        C.need(C.pin(C.read(artifact, 8 << 20)) == dependency["artifact"], "same compiled artifact")
        dependency_path = control / "COMPILE_HANDOFF.private.json"
        dependency_pin = C.save(dependency_path, dependency)
        result, closed, state = run_one(
            held, "native", protocol, protocol_pin, binding,
            (str(dependency_path), dependency_pin["sha256"]))
        C.need(result["native_calls"]["entered"] == result["native_calls"]["completed"] == 78,
               "all frozen native calls")
        request = {"work": str(WORK), "frozen_root": str(root), "protocol": protocol_pin,
                   "output": str(WORK / "saved_reader"), "native_closed": C.pin(
                       C.read(WORK / "stages/native/CLOSED.json", 4 << 20))}
        request_path = control / "SAVED_REVIEW_REQUEST.private.json"
        request_pin = C.save(request_path, request)
        command = [binding["control_tools"]["timeout"]["path"], "--signal=TERM",
                   "--kill-after=3s", "70s", binding["environment_python_path"],
                   "-I", "-S", "-B", str(root / "source/review_saved.py"),
                   str(request_path), request_pin["sha256"]]
        code, stdout, stderr = C.run_control(
            command, control / "commands", "saved_review", 75,
            env=binding["native_process_environment"], cwd=WORK, cap=1 << 20)
        C.need(code["exit_code"] == 0 and stderr == b"" and
               not (WORK / "saved_reader/FAILURE.json").exists(), "saved reader original terminal")
        review_raw = C.read(WORK / "saved_reader/RESULT.json", 4 << 20)
        C.need(C.strict(stdout)["result"] == C.pin(review_raw) and
               C.strict(review_raw)["status"] == "passed" and
               C.strict(C.read(WORK / "saved_reader/CLOSED.json"))["result"] == C.pin(review_raw),
               "complete saved-reader result and closure")
    for name, pin in protocol["files"].items():
        C.need(C.pin(C.read(root / name, 66 << 20)) == pin, "all frozen source after closure")
    final = {"schema": "hepta.prior-migration.in-job-closure.r1", "status": "passed_in_job",
             "phase": phase, "actions": actions, "protocol": protocol_pin,
             "source_manifest": C.pin(manifest_raw), "services": OBSERVATIONS,
             "native_calls": 0 if phase == "reference" else 78, "automatic_retries": 0,
             "reference_not_yet_native_permission": phase == "reference",
             "requires_external_job_exit_zero_and_complete_artifact_readback": True}
    C.save(control / "IN_JOB_CLOSURE.json", final)
    C.fsync_dir(control)
    C.fsync_dir(WORK)
    C.need(time.monotonic() - START < wall, "controller wall including closure")
    print(C.encode(final).decode(), end="", flush=True)
    C.need(time.monotonic() - START < wall, "controller wall after stdout")


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if C is not None and WORK is not None:
            try:
                C.save(WORK / "CONTROLLER_FAILURE.json",
                       {"type": type(error).__name__, "message": str(error),
                        "traceback": traceback.format_exc(), "services": OBSERVATIONS})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
