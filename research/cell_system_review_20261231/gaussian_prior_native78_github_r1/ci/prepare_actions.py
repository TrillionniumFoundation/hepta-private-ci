"""Bind one real Actions identity/runtime without entering any candidate."""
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
    raw = (capsule / "CONTROL_MANIFEST_R1.json").read_bytes()
    if len(raw) > 1 << 20 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError("reviewed control manifest")
    manifest = json.loads(raw)
    code = (capsule / "ci/ci_common.py").read_bytes()
    wanted = manifest["files"]["ci/ci_common.py"]
    if len(code) != wanted["bytes"] or hashlib.sha256(code).hexdigest() != wanted["sha256"]:
        raise ValueError("pinned common before import")
    sys.path.insert(0, str(capsule / "ci"))
    import ci_common
    return capsule, ci_common


def stage_accepted_reference(capsule, source, acceptance, actions):
    """Copy only the exact, previously reviewed 406 original artifact members."""
    import zlib
    expected_root = WORK.parent / (WORK.name + "-input")
    source = Path(source)
    C.need(source.is_absolute() and source == expected_root and source.resolve() == source,
           "exact ordinary single-artifact download directory")
    index_raw = C.read(capsule / "inputs/ACCEPTED_REFERENCE_ARTIFACT_FILES_R0.json")
    index = C.strict(index_raw)
    rows = index["files"]
    C.need(index["schema"] == "hepta.prior-native78.accepted-artifact-files.r0" and
           index["repository"] == C.REPOSITORY and index["member_count"] == 406 and
           type(rows) is dict and len(rows) == 406 and
           index["expanded_bytes"] == 15401880 <= 32 << 20 and
           sum(row["bytes"] for row in rows.values()) == 15401880 and
           index["original_archive"] == acceptance["original_outer_archive"] and
           index["reference_archive"] == acceptance["archive"],
           "fixed full original artifact, not action digest-warning acceptance")
    review_raw = C.read(capsule / "inputs/REFERENCE_SAVED_REVIEW_R1.json")
    review = C.strict(review_raw)
    C.need(C.pin(review_raw) == acceptance["independent_saved_review"] and
           review["status"] == "passed" and review["outer_exit_code"] == 0 and
           review["whole_stdout_checks"] == 68339 and
           review["original_reference_archive"] == index["original_archive"] and
           review["original_reference_inner_archive"] == acceptance["archive"] and
           review["original_reference_result"] == acceptance["result"] and
           review["complete_original_CRC_and_member_hashes"] is True,
           "already completed independent saved-reference review")
    destination = WORK / "reference_input"
    destination.mkdir(mode=0o700)
    C.save(WORK / "control/REFERENCE_TRANSPORT_INTENT.private.json", {
        "actions": actions, "index": C.pin(index_raw), "source": str(source),
        "member_count": 406, "expanded_cap_bytes": 32 << 20,
        "original_outer_archive": index["original_archive"],
        "new_reference_evaluations": 0, "new_native_calls": 0})
    C.check_namespace(source, rows)
    observed = {}
    for name, wanted in sorted(rows.items()):
        C.relative(name)
        C.need(set(wanted) == {"bytes", "sha256", "crc32"} and
               type(wanted["bytes"]) is int and 0 <= wanted["bytes"] <= 32 << 20 and
               type(wanted["crc32"]) is int and 0 <= wanted["crc32"] < 1 << 32,
               "exact per-member transport shape")
        raw = C.read(source / name, 32 << 20)
        actual = {**C.pin(raw), "crc32": zlib.crc32(raw) & 0xffffffff}
        C.need(actual == wanted, "full original member bytes/SHA/CRC: " + name)
        C.write_new(destination / name, raw, 32 << 20)
        observed[name] = actual
    C.check_namespace(source, rows)
    C.check_namespace(destination, rows)
    for name, wanted in sorted(rows.items()):
        raw = C.read(source / name, 32 << 20)
        copied = C.read(destination / name, 32 << 20)
        C.need(raw == copied and {**C.pin(raw), "crc32": zlib.crc32(raw) & 0xffffffff}
               == wanted, "original and copied full bytes after transport")
    reference = C.read(destination / C.relative(index["reference_member"]), 32 << 20)
    C.need(C.pin(reference) == acceptance["archive"] and len(reference) == 9002077,
           "entire accepted inner ZIP, no reconstruction")
    receipt = C.save(WORK / "control/REFERENCE_TRANSPORT_RESULT.private.json", {
        "schema": "hepta.prior-native78.original-reference-transport.r0",
        "status": "passed", "actions": actions, "index": C.pin(index_raw),
        "members": observed, "expanded_bytes": 15401880,
        "inner_archive": C.pin(reference), "independent_review": C.pin(review_raw),
        "outer_ZIP_header_bytes_downloaded_by_this_control": False,
        "all_member_bytes_original_length_SHA256_CRC32_checked": True,
        "new_reference_evaluations": 0, "new_native_calls": 0})
    C.fsync_dir(destination)
    return reference, receipt


def main():
    global C, WORK
    capsule, C = bootstrap()
    C.limits(20, 25, 90)
    manifest_raw, manifest = C.verify_capsule(capsule, sys.argv[2])
    actions = C.context()
    phase = actions["phase"]
    WORK = C.work_path(actions)
    WORK.mkdir(mode=0o700)
    control = WORK / "control"
    control.mkdir(mode=0o700)
    (WORK / "stages").mkdir(mode=0o700)
    C.save(control / "ACTIONS_CONTEXT.private.json", actions)
    C.need(shutil.disk_usage(WORK).free >= 1 << 30, "actual one GiB free gate")
    plan = C.strict(C.read(capsule / "CONTROL_PLAN_R1.json"))
    C.need(plan["counts"] == {"standard": 51, "repeat": 13, "ABI": 12, "adjacency": 2,
           "total": 78, "success": 28, "Core_refusals": 38, "ABI_refusals": 12},
           "corrected fixed inventory")
    acceptance = C.strict(C.read(capsule / "REFERENCE_ACCEPTANCE_TEMPLATE_R1.json"))
    if phase == "native":
        C.need(acceptance["accepted"] is True and
               acceptance["original_final_job_exit_zero"] is True and
               acceptance["complete_original_artifact_readback"] is True and
               type(acceptance["archive"]) is dict and type(acceptance["result"]) is dict and
               type(acceptance["binding"]) is dict,
               "no native preparation before actual reference independent acceptance")
    C.need(phase == "native" and len(sys.argv) == 5, "native-only continuation argv")
    reference_raw, transport_pin = stage_accepted_reference(
        capsule, sys.argv[4], acceptance, actions)
    upstream = Path(sys.argv[3]).resolve()
    C.need(Path(sys.argv[3]).is_absolute(), "fixed official checkout")
    C.need(not any(k.startswith("HEPTA_HIA_") and k.endswith("_MANIFEST")
                   for k in os.environ), "reject ambient selector rather than clear it")
    env = C.process_environment()
    tools = {}
    for name in ("git", "sudo", "systemd-run", "systemctl", "env", "timeout"):
        path = Path(shutil.which(name, path=env["PATH"]) or "").resolve()
        C.need(path.is_file(), "existing control tool " + name)
        tools[name] = {"path": str(path), **C.pin(C.read(path, 64 << 20))}
    C.save(control / "CONTROL_TOOLS.private.json", tools)
    code, stdout, stderr = C.run_control(
        [tools["git"]["path"], "-C", str(upstream), "rev-parse", "HEAD"],
        control / "commands", "official_revision", 5, env=env)
    C.need(code["exit_code"] == 0 and stderr == b"" and
           stdout == (C.OFFICIAL_REVISION + "\n").encode(), "original official revision")
    C.need(C.read_kernel("/proc/1/comm", 256).strip() == b"systemd",
           "actual systemd service owner")
    C.need({"cpu", "memory", "pids"} <= set(C.read_kernel(
           "/sys/fs/cgroup/cgroup.controllers").decode().split()), "cgroup v2 controllers")
    sudo, unused, error = C.run_control(
        [tools["sudo"]["path"], "-n", "--", "/usr/bin/true"], control / "commands",
        "service_permission", 3, env=env)
    C.need(sudo["exit_code"] == 0, "noninteractive service authorization")
    frozen = WORK / "frozen"
    frozen.mkdir(mode=0o700)
    files = dict(manifest["files"])
    files["CONTROL_MANIFEST_R1.json"] = C.pin(manifest_raw)
    for name, wanted in sorted(files.items()):
        raw = C.read(capsule / C.relative(name), 66 << 20)
        C.need(C.pin(raw) == wanted, "full source before copying")
        C.write_new(frozen / name, raw, 66 << 20)
    C.need("inputs/REFERENCE_ACCEPTED.zip" not in files, "external reference is not public source")
    files["inputs/REFERENCE_ACCEPTED.zip"] = acceptance["archive"]
    C.write_new(frozen / "inputs/REFERENCE_ACCEPTED.zip", reference_raw, 66 << 20)
    C.check_namespace(frozen, files)
    inventory_raw = C.read(frozen / "inputs/COMPILER_SOURCE_INVENTORY.json")
    C.need(C.pin(inventory_raw) == C.INDEX_PIN, "original exact 250 source inventory")
    inventory = C.strict(inventory_raw)
    rows = inventory["files"]
    C.need(inventory["revision"] == C.OFFICIAL_REVISION and len(rows) == 250 and
           len({r["path"] for r in rows}) == 250 and
           sum(r["bytes"] for r in rows) == 3820564, "original compiler closure")
    compiler = WORK / "official_compiler"
    compiler.mkdir(mode=0o700)
    for row in rows:
        name = C.relative(row["path"])
        raw = C.read(upstream / name)
        C.need(C.pin(raw) == {k: row[k] for k in ("bytes", "sha256")} and
               hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
               == row["git_blob"], "official byte and Git identity")
        C.write_new(compiler / name, raw)
        (compiler / name).chmod(0o444)
    C.write_new(compiler / "SOURCE_COMPLETE_READBACK.json", inventory_raw)
    C.check_namespace(compiler, [r["path"] for r in rows] + ["SOURCE_COMPLETE_READBACK.json"])
    probe_plan = {"schema": "hepta.prior-migration.environment-plan.r1", "files": files,
                  "compiler_source_root": str(compiler), "output": str(WORK / "probe")}
    probe_path = control / "ENVIRONMENT_PLAN.private.json"
    probe_pin = C.save(probe_path, probe_plan)
    python = str(Path(sys.executable).resolve())
    command = [tools["timeout"]["path"], "--signal=TERM", "--kill-after=3s", "27s",
               python, "-I", "-S", "-B", str(frozen / "source/probe_environment.py"),
               str(frozen), str(probe_path), probe_pin["sha256"]]
    code, stdout, stderr = C.run_control(command, control / "commands", "environment_probe",
                                        32, env=env, cwd=WORK, cap=1 << 20)
    C.need(code["exit_code"] == 0 and stderr == b"" and
           not (WORK / "probe/FAILURE.json").exists(), "zero-call probe terminal")
    env_raw = C.read(WORK / "probe/FROZEN_ENVIRONMENT_R1.private.json", 4 << 20)
    environment = C.strict(env_raw)
    closed = C.strict(C.read(WORK / "probe/CLOSED.json"))
    C.need(closed["result"] == C.pin(env_raw) == C.strict(stdout)["result"] and
           environment["official_function_entries"] == [] and
           environment["native_calls"] == environment["VM_calls"] == 0 and
           environment["pidfd_self_zero_signal"] is True, "exact environment closure")
    C.write_new(frozen / "FROZEN_ENVIRONMENT_R1.private.json", env_raw)
    protocol = {"schema": "hepta.prior-migration.runtime.r1",
                "execution_identity": actions, "actions": actions,
                "work": str(WORK), "frozen_root": str(frozen),
                "operation_key": "hepta-prior-" + phase + "-r4-" + actions["run_id"] + "-1",
                "files": files, "environment": C.pin(env_raw),
                "compiler_source_root": str(compiler), "linker": environment["linker"],
                "timeout": tools["timeout"], "stages": plan["stages"],
                "scope": plan["counts"], "reference_acceptance": acceptance,
                "compile_contract": plan["compiler"]["entry_contract"],
                "compile_call_counts": plan["compiler"]["expected_call_counts"],
                "native_process_environment": env}
    protocol_raw = C.encode(protocol)
    protocol_pin = C.write_new(frozen / "PROTOCOL_R1.private.json", protocol_raw, 4 << 20)
    C.check_namespace(frozen, set(files) |
                      {"FROZEN_ENVIRONMENT_R1.private.json", "PROTOCOL_R1.private.json"})
    for name, identity in files.items():
        C.need(C.pin(C.read(frozen / name, 66 << 20)) == identity, "source after probe")
    for path in frozen.rglob("*"):
        path.chmod(0o500 if path.is_dir() else 0o400)
    frozen.chmod(0o500)
    binding = {"schema": "hepta.prior-migration.preexecution-binding.r1",
               "actions": actions, "source_manifest": C.pin(manifest_raw),
               "protocol": protocol_pin, "environment": C.pin(env_raw),
               "control_tools": tools, "native_process_environment": env,
               "accepted_reference_transport": transport_pin,
               "official_calls_so_far": 0, "reference_calls_so_far": 0,
               "native_calls_so_far": 0, "environment_python_path": python}
    pin = C.save(control / "PREEXECUTION_BINDING.private.json", binding)
    C.save(control / "PREPARATION_CLOSED.json", {"binding": pin, "native_calls": 0})
    C.fsync_dir(control)
    C.fsync_dir(WORK)
    C.need(time.monotonic() - START < 90, "preparation wall after custody")
    print(C.encode({"status": "prepared", "binding": pin, "native_calls": 0}).decode(),
          end="", flush=True)
    C.need(time.monotonic() - START < 90, "preparation wall after stdout")


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if C is not None and WORK is not None:
            try:
                C.save(WORK / "PREPARATION_FAILURE.json",
                       {"type": type(error).__name__, "message": str(error),
                        "traceback": traceback.format_exc(), "native_calls": 0})
            except BaseException:
                pass
        traceback.print_exc()
        raise SystemExit(1)
