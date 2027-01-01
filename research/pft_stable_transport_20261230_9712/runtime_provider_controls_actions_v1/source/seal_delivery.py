"""Seal raw supply/control outputs only; never import candidate or repeat a control."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time

NAMESPACE = "pft971240-runtime-provider-controls8-v1"
CAP = 64 << 20
ENTRY_CAP = 512
FILE_CAP = 8 << 20
DEADLINE = None


def need(ok, code):
    if not ok:
        raise ValueError(code)


def tick():
    need(time.monotonic() < DEADLINE, "SEAL_WALL_CAP")


def parse(raw):
    def pairs(items):
        output = {}
        for key, value in items:
            need(key not in output, "DUPLICATE_JSON")
            output[key] = value
        return output
    def finite_float(text):
        value = float(text)
        need(math.isfinite(value), "NONFINITE_JSON")
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_float=finite_float,
                      parse_constant=lambda _: need(False, "NONFINITE_JSON"))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def identity(path, cap, keep=False):
    tick()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "SEAL_FILE_TYPE_SIZE")
        digest, total, content = hashlib.sha256(), 0, []
        while True:
            tick()
            block = os.read(fd, min(65536, cap - total + 1))
            if not block:
                break
            total += len(block)
            need(total <= cap, "SEAL_FILE_CAP")
            digest.update(block)
            if keep:
                content.append(block)
        after = os.fstat(fd)
        key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        need(key(before) == key(after) and total == before.st_size, "SEAL_FILE_CHANGED")
        return {"bytes": total, "sha256": digest.hexdigest()}, b"".join(content) if keep else None
    finally:
        os.close(fd)


def write_new(path, raw):
    need(len(raw) <= 131072, "SEAL_RESULT_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            need(n > 0, "SEAL_SHORT_WRITE")
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def inventory(root, report):
    stack, total, count = [], 0, 0
    for name in ("artifacts", "qualification"):
        path = root / name
        if path.exists():
            need(path.is_dir() and not path.is_symlink(), "SEAL_DIRECTORY")
            stack.append(path)
    while stack:
        directory = stack.pop()
        with os.scandir(directory) as entries:
            for entry in entries:
                tick()
                count += 1
                need(count <= ENTRY_CAP, "SEAL_ENTRY_CAP")
                path = Path(entry.path)
                relative = path.relative_to(root).as_posix()
                st = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(st.st_mode):
                    stack.append(path)
                elif stat.S_ISLNK(st.st_mode):
                    target = os.readlink(path)
                    need(relative == "qualification/controls/link.bin" and
                         Path(target) == root / "qualification/controls/bound.bin",
                         "SEAL_UNEXPECTED_LINK")
                    report["members"].append({"path": relative, "kind": "synthetic_link",
                        "target": target, "upload_representation_not_a_link_preservation_claim": True})
                else:
                    need(stat.S_ISREG(st.st_mode), "SEAL_ENTRY_TYPE")
                    pin, _ = identity(path, FILE_CAP)
                    total += pin["bytes"]
                    need(total + 262144 <= CAP, "SEAL_TOTAL_CAP")
                    report["members"].append({"path": relative, "kind": "file", **pin})
    report.update(observed_entries=count, raw_regular_bytes=total, inventory_complete=True)


def inspect_partials(root, report):
    env = root / "environment/pft971240-provider-controls-exact-env-v1"
    paths = [p for name in ("downloads", "wheelhouse") for p in (env / name).glob("*.part")]
    need(len(paths) <= 1, "PARTIAL_DOWNLOAD_COUNT")
    for path in paths:
        pin, _ = identity(path, 200 << 20)
        report["partial_downloads"].append({"path": path.relative_to(root).as_posix(), **pin})
    report["partial_inventory_complete"] = True



def read_record(path, cap):
    pin, raw = identity(path, cap, True)
    value = parse(raw)
    need(type(value) is dict, "RECORD_OBJECT")
    return pin, value


def main():
    global DEADLINE
    started = time.monotonic()
    DEADLINE = started + 30
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: need(False, "SEAL_WALL_CAP"))
    signal.alarm(30)
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    need(re.fullmatch("[1-9][0-9]{0,19}", run_id), "RUN_ID")
    temporary = Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    root = temporary / (NAMESPACE + "-" + run_id)
    report = {"schema": "pft.provider-controls.delivery.v1",
              "actions_run_id": run_id, "artifact_ready": False,
              "inventory_complete": False, "partial_inventory_complete": False,
              "members": [], "partial_downloads": [], "errors": [],
              "reported_qualification_completed": False,
              "qualification_reexecutions": 0, "model_or_gate_calls": 0,
              "source_imports": 0, "maximum_raw_regular_bytes": CAP,
              "scope": "Read-only identities and saved-status checks after the single owner exits. "
                       "Actual artifact-upload terminal remains separate."}
    try:
        need(root.is_dir() and not root.is_symlink(), "OUTPUT_ROOT_ABSENT_OR_LINK")
        inventory(root, report)
        report["artifact_ready"] = report["observed_entries"] > 0
    except BaseException as error:
        report["errors"].append({"stage": "raw_inventory", "type": type(error).__name__,
                                "code": str(error)[:128]})
    try:
        inspect_partials(root, report)
    except BaseException as error:
        report["errors"].append({"stage": "partial_inventory", "type": type(error).__name__,
                                "code": str(error)[:128]})
        report["partial_downloads"] = []
    try:
        supply_pin, supply = read_record(root / "artifacts/RUN_RECEIPT.json", 524288)
        report["supply_receipt"] = supply_pin
        report["supply_reported_status"] = supply.get("status")
        need(supply.get("schema") == "pft.provider-controls.supply-owner.v1",
             "SUPPLY_RECEIPT_SCHEMA")
        source = Path(__file__).resolve().parent
        freeze_pin, freeze = read_record(source / "SOURCE_FREEZE_PROVIDER_ACTIONS_V1.json", 65536)
        need(freeze_pin["sha256"] == os.environ["PFT_FREEZE_SHA"] and
             freeze.get("schema") == "pft.provider-controls.actions-source-freeze.v1" and
             type(freeze.get("files")) is dict and len(freeze["files"]) == 43,
             "FINAL_SOURCE_FREEZE")
        observed = {}
        for relative, expected in sorted(freeze["files"].items()):
            name = Path(relative)
            need(not name.is_absolute() and ".." not in name.parts and
                 "\\" not in relative and name.as_posix() == relative, "FINAL_SOURCE_PATH")
            observed[relative], _ = identity(source / relative, 1 << 20)
            need(observed[relative] == expected, "FINAL_SOURCE_PIN")
        report["final_source_freeze"] = freeze_pin
        report["final_source_after_qualification"] = observed
        need(observed == supply.get("source_before") == supply.get("source_after"),
             "FINAL_SOURCE_PREPOST")
        report["source_before_supply_after_qualification_unchanged"] = True
        need(supply.get("completed") is True and
             supply.get("status") == "environment_ready_before_qualification" and
             supply.get("terminal_unknown") is False and supply.get("source_unchanged") is True,
             "SUPPLY_NOT_READY")
        intent_pin, intent = read_record(root / "artifacts/QUALIFICATION_EXEC_INTENT.json", 65536)
        report["qualification_exec_intent"] = intent_pin
        need(intent.get("schema") == "pft.provider-controls.exec-intent.v1" and
             intent.get("supply_receipt") == supply_pin, "EXEC_RECEIPT_BINDING")
        owner_pin, owner = read_record(root / "qualification/OWNER_RESULT_V1.json", 131072)
        report["qualification_owner"] = owner_pin
        need(owner.get("schema") == "hepta.pythia-field.controls-owner.v1",
             "QUALIFICATION_RECEIPT_SCHEMA")
        report["qualification_reported_status"] = owner.get("status")
        report["qualification_dispatch"] = owner.get("dispatch")
        report["qualification_child"] = owner.get("child")
        report["qualification_no_model_scope"] = owner.get("no_model_scope")
        summary_pin, summary = read_record(root / "artifacts/logs/qualification-owner.stdout", 16384)
        report["qualification_owner_stdout"] = summary_pin
        need(summary.get("report") == owner_pin and summary.get("status") == owner.get("status"),
             "OWNER_SUMMARY_BINDING")
        control_pin, _ = identity(root / "qualification/controls/CONTROLS.json", 262144)
        report["control_json"] = control_pin
        need(owner.get("control_json") == {"path": "controls/CONTROLS.json", **control_pin},
             "CONTROL_RECORD_BINDING")
        child = owner.get("child", {})
        proof = owner.get("validated_control_summary", {})
        report["reported_qualification_completed"] = (
            owner.get("status") == "completed" and owner.get("errors") == [] and
            owner.get("source_prepost_complete") is True and
            owner.get("inventory", {}).get("complete") is True and
            child.get("reaped") is True and child.get("whole_child_cost_available") is True and
            child.get("terminal", {}).get("exit_code") == 0 and
            child.get("wait4_late_for_success") is False and
            proof.get("synthetic_body_invocations") == 4 and
            proof.get("session_stub_forwards") == 1 and
            len(proof.get("groups", [])) == 8 and
            all(g.get("passed") is True for g in proof.get("groups", [])) and
            all(proof.get(k) == 0 for k in (
                "pretrained_model_loads", "actual_gate_queries", "tokenization_calls",
                "real_checkpoint_reads", "training_calls")) and
            not (root / "artifacts/QUALIFICATION_EXEC_FAILURE.json").exists() and
            not (root / "artifacts/FINALIZATION_FAILURE.json").exists())
    except BaseException as error:
        report["errors"].append({"stage": "saved_record_binding", "type": type(error).__name__,
                                "code": str(error)[:128]})
    use = resource.getrusage(resource.RUSAGE_SELF)
    report["sealer_cost_before_serialization"] = {
        "wall_seconds": time.monotonic() - started, "user_seconds": use.ru_utime,
        "system_seconds": use.ru_stime, "peak_rss_kib": use.ru_maxrss}
    report["retention_complete_before_actual_upload"] = False
    report["synthetic_link_policy"] = (
        "The only permitted link is the fixed link.bin to bound.bin control artifact. "
        "The upload action may dereference it; this manifest retains link text and source identity, "
        "and does not assert a byte-identical symlink inode transfer.")
    raw = encoded(report)
    need(len(raw) <= 131072, "SEAL_OUTPUT_CAP")
    destination = temporary / (NAMESPACE + "-" + run_id + ".DELIVERY_SEAL.json")
    write_new(destination, raw)
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
        stream.write("artifact_ready=" + str(report["artifact_ready"]).lower() + "\n")
        stream.write("partials_ready=" + str(bool(report["partial_downloads"]) and
                                           report["partial_inventory_complete"]).lower() + "\n")
        stream.write("qualification_completed=" +
                     str(report["reported_qualification_completed"]).lower() + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
