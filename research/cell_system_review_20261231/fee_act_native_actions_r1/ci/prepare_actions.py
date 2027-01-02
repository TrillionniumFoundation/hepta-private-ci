"""Prepare one fixed Actions run; no official function or ACT native call."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

START = time.monotonic()
C = None
WORK = None


def bootstrap():
    capsule = Path(sys.argv[1]).resolve()
    raw = (capsule / "CAPSULE_MANIFEST_R1.json").read_bytes()
    if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("reviewed capsule manifest")
    manifest = json.loads(raw)
    common = (capsule / "ci/ci_common.py").read_bytes()
    wanted = manifest["files"]["ci/ci_common.py"]
    if len(common) != wanted["bytes"] or hashlib.sha256(common).hexdigest() != wanted["sha256"]:
        raise ValueError("control helper before import")
    sys.path.insert(0, str(capsule / "ci"))
    import ci_common
    return capsule, ci_common


def main():
    global C, WORK
    capsule, C = bootstrap()
    C.limits(20, 25, 90)
    manifest_raw, manifest = C.verify_capsule(capsule, sys.argv[2])
    actions = C.context()
    WORK = C.work_path(actions)
    WORK.mkdir(mode=0o700)
    control = WORK / "control"
    control.mkdir(mode=0o700)
    C.save(control / "ACTIONS_CONTEXT_R1.json", actions)
    C.need(shutil.disk_usage(WORK).free >= 512 << 20, "original 512 MiB free-space gate")
    C.need(Path(sys.argv[3]).is_absolute(), "fixed official checkout path")
    upstream = Path(sys.argv[3]).resolve()
    env = C.process_environment()
    tools = {}
    for name in ("git", "sudo", "systemd-run", "systemctl", "env", "timeout"):
        path = Path(shutil.which(name, path=env["PATH"]) or "").resolve()
        C.need(path.is_file(), "existing ordinary control tool: " + name)
        tools[name] = {"path": str(path), **C.pin(C.read(path, 64 << 20))}
    C.save(control / "CONTROL_TOOLS_R1.json", tools)
    result, stdout, stderr = C.run_control(
        [tools["git"]["path"], "-C", str(upstream), "rev-parse", "HEAD"],
        control / "commands", "official_revision", 5, env=env)
    C.need(result["exit_code"] == 0 and stderr == b"" and
           stdout == (C.OFFICIAL_REVISION + "\n").encode(), "actual fixed official checkout")
    C.need(C.read_kernel("/proc/1/comm", 256).strip() == b"systemd",
           "native cgroup owner is actual systemd")
    controllers = set(C.read_kernel("/sys/fs/cgroup/cgroup.controllers").decode("ascii").split())
    C.need({"cpu", "memory", "pids"} <= controllers, "actual cgroup v2 controller support")
    sudo_result, _, _ = C.run_control(
        [tools["sudo"]["path"], "-n", "--", "/usr/bin/true"],
        control / "commands", "noninteractive_service_permission", 3, env=env)
    C.need(sudo_result["exit_code"] == 0, "actual ordinary Actions service permission")
    frozen = WORK / "frozen"
    frozen.mkdir(mode=0o700)
    files = dict(manifest["files"])
    files["CAPSULE_MANIFEST_R1.json"] = C.pin(manifest_raw)
    for name, wanted in sorted(files.items()):
        raw = C.read(capsule / C.relative(name))
        C.need(C.pin(raw) == wanted, "source transfer identity")
        C.write_new(frozen / name, raw)
    C.check_namespace(frozen, files)
    index_raw = C.read(frozen / "inputs/COMPILER_SOURCE_INVENTORY.json")
    C.need(C.pin(index_raw) == C.INDEX_PIN, "original complete 250-file inventory")
    inventory = C.strict(index_raw)
    rows = inventory["files"]
    C.need(inventory["revision"] == C.OFFICIAL_REVISION and len(rows) == 250 and
           len({r["path"] for r in rows}) == 250 and
           sum(r["bytes"] for r in rows) == 3820564, "official source scope")
    compiler = WORK / "official_compiler"
    compiler.mkdir(mode=0o700)
    for row in rows:
        name = C.relative(row["path"])
        raw = C.read(upstream / name)
        C.need(C.pin(raw) == {"bytes": row["bytes"], "sha256": row["sha256"]},
               "upstream exact source SHA")
        git = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        C.need(git == row["git_blob"], "upstream exact Git blob")
        C.write_new(compiler / name, raw)
        (compiler / name).chmod(0o444)
    C.write_new(compiler / "SOURCE_COMPLETE_READBACK.json", index_raw)
    C.check_namespace(compiler, [r["path"] for r in rows] + ["SOURCE_COMPLETE_READBACK.json"])
    plan = {"schema": "fee-act.native-environment-plan.r1",
            "files": files, "compiler_source_root": str(compiler),
            "output": str(WORK / "probe"),
            "candidate_calls": 0, "official_function_calls": 0,
            "native_calls": 0, "VM_calls": 0}
    plan_path = control / "ENVIRONMENT_PROBE_PLAN_R1.private.json"
    plan_pin = C.save(plan_path, plan)
    python = str(Path(sys.executable).resolve())
    argv = [tools["timeout"]["path"], "--signal=TERM", "--kill-after=3s", "27s",
            python, "-I", "-S", "-B", str(frozen / "source/probe_environment.py"),
            str(frozen), str(plan_path), plan_pin["sha256"]]
    C.save(control / "ENVIRONMENT_PROBE_REQUEST_R1.private.json",
           {"schema": "fee-act.actions-probe-request.r1", "actions": actions,
            "argv": argv, "environment": env, "cwd": str(WORK),
            "CPU_soft_hard": [10, 12], "wall": 20, "timeout": 27,
            "kill_after": 3, "official_function_calls": 0, "native_calls": 0,
            "automatic_retries": 0})
    probe_result, stdout, stderr = C.run_control(
        argv, control / "commands", "environment_probe", 32,
        env=env, cwd=WORK, cap=1 << 20)
    C.need(probe_result["exit_code"] == 0 and stderr == b"" and
           not (WORK / "probe/FAILURE.json").exists(), "original environment probe terminal")
    env_raw = C.read(WORK / "probe/FROZEN_ENVIRONMENT_R0.private.json", 4 << 20)
    environment = C.strict(env_raw)
    closed = C.strict(C.read(WORK / "probe/CLOSED.json"))
    C.need(closed["result"] == C.pin(env_raw) and closed["official_calls"] == 0 and
           closed["native_calls"] == 0 and environment["official_function_entries"] == [] and
           environment["native_calls"] == environment["VM_calls"] == 0 and
           environment["pidfd_self_zero_signal"] is True,
           "actual zero-call original environment")
    C.need(C.strict(stdout)["result"] == C.pin(env_raw), "probe stdout exact result binding")
    C.write_new(frozen / "FROZEN_ENVIRONMENT_R0.private.json", env_raw)
    protocol = C.strict(C.read(frozen / "PROTOCOL_TEMPLATE_R1.json"))
    C.need(protocol["schema"] == "fee-act.native-protocol.r0" and
           protocol["scope"]["native_calls"] == 8633 and
           protocol["scope"]["automatic_retries"] == 0, "immutable numerical contract")
    protocol.update({
        "operation_key": "hepta-fee-act-native-actions-r1-" + actions["run_id"] + "-1",
        "frozen_root": str(frozen), "attempt_root": str(WORK / "native"),
        "execution_cwd": str(WORK), "files": files,
        "environment": C.pin(env_raw), "compiler_source_root": str(compiler),
        "linker": environment["linker"], "timeout": tools["timeout"],
        "actions": actions, "native_process_environment": env,
        "environment_observation": {
            "probe_plan": plan_pin, "probe_result": C.pin(env_raw),
            "probe_CLOSED": C.pin(C.read(WORK / "probe/CLOSED.json")),
            "original_control_result": probe_result,
            "observed_stdlib_files": len(environment["stdlib"]["files"]),
            "observed_loaded_modules": len(environment["observation"]["loaded_modules"]),
            "observed_mapped_files": len(environment["observation"]["mappings"]["files"]),
            "official_function_calls": 0, "native_calls": 0,
            "sample_budget_and_numerical_contract_not_adapted": True}})
    protocol_path = frozen / "PROTOCOL_R0.private.json"
    protocol_pin = C.save(protocol_path, protocol)
    C.check_namespace(frozen, set(files) |
                       {"FROZEN_ENVIRONMENT_R0.private.json", "PROTOCOL_R0.private.json"})
    for name, identity in files.items():
        C.need(C.pin(C.read(frozen / name)) == identity, "post-probe frozen file")
    for path in frozen.rglob("*"):
        path.chmod(0o500 if path.is_dir() else 0o400)
    frozen.chmod(0o500)
    binding = {
        "schema": "fee-act.actions-preexecution-binding.r1",
        "actions": actions, "source_manifest": C.pin(manifest_raw),
        "capsule_path": str(capsule), "protocol": protocol_pin,
        "frozen_root": str(frozen), "environment": C.pin(env_raw),
        "official_inventory": C.pin(index_raw), "control_tools": tools,
        "native_process_environment": env, "native_calls_so_far": 0,
        "official_function_calls_so_far": 0, "reused_native_source_files": 4,
        "retained_R0": "terminal zero; unique raw custody lost; not accepted",
        "CPU_seconds": time.process_time(), "wall_seconds": time.monotonic() - START}
    binding_pin = C.save(control / "PREEXECUTION_BINDING_R1.private.json", binding)
    C.save(control / "PREPARATION_CLOSED_R1.json",
           {"binding": binding_pin, "native_calls": 0, "official_function_calls": 0})
    C.fsync_dir(control)
    C.fsync_dir(WORK)
    C.need(time.monotonic() - START < 90, "preparation wall including custody")
    print(C.encode({"status": "prepared", "binding": binding_pin,
                    "native_calls": 0, "official_function_calls": 0}).decode(), end="")


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        if C is not None and WORK is not None:
            try:
                C.save(WORK / "PREPARATION_FAILURE.json",
                       {"type": type(exc).__name__, "message": str(exc),
                        "traceback": traceback.format_exc(), "native_calls": 0})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
