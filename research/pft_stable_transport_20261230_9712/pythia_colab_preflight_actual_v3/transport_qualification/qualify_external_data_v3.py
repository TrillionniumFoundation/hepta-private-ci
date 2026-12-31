"""One owned bounded child for new synthetic transport controls only."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
CAP = 1 << 20
HELPER_SHA = "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bounded(path, receipt, stage):
    count = receipt.setdefault("file_io", {}).setdefault(stage, {"attempted": 0, "completed": 0, "bytes_read": 0})
    count["attempted"] += 1
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular file required: " + path.name)
    with path.open("rb") as stream:
        raw = stream.read(CAP + 1)
    count["bytes_read"] += len(raw)
    if len(raw) > CAP:
        raise ValueError("bounded file cap: " + path.name)
    count["completed"] += 1
    return raw


def lower(kind, soft_cap, hard_cap=None):
    soft, hard = resource.getrlimit(kind)
    hard_cap = soft_cap if hard_cap is None else hard_cap
    hard = hard_cap if hard == resource.RLIM_INFINITY else min(hard, hard_cap)
    soft = min(soft_cap, hard) if soft == resource.RLIM_INFINITY else min(soft, soft_cap, hard)
    resource.setrlimit(kind, (soft, hard))


def limits():
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    lower(resource.RLIMIT_CPU, 10, 11)
    lower(resource.RLIMIT_AS, 256 << 20)
    lower(resource.RLIMIT_FSIZE, 2 << 20)
    lower(resource.RLIMIT_CORE, 0)
    lower(resource.RLIMIT_NOFILE, 64)


def main(expected_protocol_sha):
    start = time.monotonic()
    receipt = {"schema": "hepta.greedy-colab-preflight.external-data-qualification-operator.v3",
        "status": "failed", "child_terminal_received": False, "terminal_unknown": False,
        "process_start_attempted": 0, "process_started": 0, "errors": [],
        "new_model_or_cloud_work": False, "old_suite_replays": 0,
        "caps": {"cpu_soft_seconds": 10, "cpu_hard_seconds": 11, "wall_seconds": 20,
                 "cleanup_seconds": 5, "cpu_affinity": 1, "address_space_bytes": 256 << 20}}
    before_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    output = ROOT / "qualification_v3"
    created = False
    helper = None
    child_start = None
    protocol = None
    try:
        raw = bounded(ROOT / "QUALIFICATION_PROTOCOL_V3.json", receipt, "protocol")
        if identity(raw)["sha256"] != expected_protocol_sha:
            raise ValueError("qualification protocol identity")
        protocol = json.loads(raw)
        receipt["protocol"] = identity(raw)
        receipt["source_before"] = {}
        for name, wanted in protocol["sources"].items():
            got = identity(bounded(ROOT / name, receipt, "source_before"))
            if got != wanted:
                raise ValueError("qualification source identity: " + name)
            receipt["source_before"][name] = got
        payload = bounded(ROOT / "prepared_v3/SOURCE_CODE_PAYLOAD_V3.zip", receipt, "helper_archive")
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            raw = archive.read("wire_process_cleanup_v2.py")
        if identity(raw)["sha256"] != HELPER_SHA:
            raise ValueError("unchanged cleanup helper identity")
        helper = {"__name__": "qualified_cleanup_copy"}
        exec(compile(raw, "wire_process_cleanup_v2.py", "exec"), helper)
        output.mkdir(mode=0o700, exist_ok=False)
        created = True
        with (output / "STDOUT.txt").open("xb") as stdout, (output / "STDERR.private.txt").open("xb") as stderr:
            receipt["process_start_attempted"] += 1
            child_start = time.monotonic()
            process = subprocess.Popen([sys.executable, "-I", "-B", str(ROOT / "test_external_data_v3.py"),
                str(output / "CONTROLS.json")], stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                cwd=ROOT, start_new_session=True, preexec_fn=limits)
            receipt["process_started"] += 1
            while time.monotonic() - child_start < 20:
                if helper["observe_terminal"](process, receipt, os.wait4(process.pid, os.WNOHANG), "normal_wait"):
                    break
                time.sleep(0.01)
            if not receipt["child_terminal_received"]:
                receipt["wall_budget_exhausted"] = True
    except BaseException as error:
        receipt["errors"].append({"stage": "operator", "type": type(error).__name__,
                                  "error": str(error), "traceback": traceback.format_exc()})
    finally:
        if process is not None and helper is not None:
            try:
                helper["cleanup_child"](process, receipt)
                helper["finalize_cost"](process, receipt, before_usage, resource.getrusage(resource.RUSAGE_CHILDREN),
                                        time.monotonic() - child_start)
            except BaseException as error:
                receipt["errors"].append({"stage": "cleanup", "type": type(error).__name__, "error": str(error)})
                receipt.update(terminal_unknown=not receipt.get("child_terminal_received"),
                               complete_child_cost_available=False, whole_child_tree_cpu_seconds=None)
        elif receipt["process_start_attempted"]:
            receipt.update(terminal_unknown=True, startup_child_handle_unavailable=True,
                complete_child_cost_available=False, whole_child_tree_cpu_seconds=None,
                whole_child_tree_wall_seconds=None, waited_process_peak_rss_kib=None)
        else:
            receipt.update(complete_child_cost_available=True, whole_child_tree_cpu_seconds=0,
                whole_child_tree_wall_seconds=0, waited_process_peak_rss_kib=None)
        if protocol is not None:
            try:
                receipt["protocol_after"] = identity(bounded(ROOT / "QUALIFICATION_PROTOCOL_V3.json", receipt, "protocol_after"))
                receipt["protocol_unchanged"] = receipt["protocol_after"] == receipt["protocol"]
            except BaseException as error:
                receipt["errors"].append({"stage": "protocol_after", "type": type(error).__name__, "error": str(error)})
            receipt["source_after"] = {}
            for name in protocol["sources"]:
                try:
                    receipt["source_after"][name] = identity(bounded(ROOT / name, receipt, "source_after"))
                except BaseException as error:
                    receipt["errors"].append({"stage": "source_after", "name": name,
                                              "type": type(error).__name__, "error": str(error)})
            receipt["source_unchanged"] = receipt.get("source_before") == receipt["source_after"]
        controls = {}
        receipt["artifacts"] = {}
        if created:
            for name in ("CONTROLS.json", "STDOUT.txt", "STDERR.private.txt"):
                try:
                    raw = bounded(output / name, receipt, "artifacts")
                    receipt["artifacts"][name] = identity(raw)
                    if name == "CONTROLS.json":
                        controls = json.loads(raw)
                except BaseException as error:
                    receipt["errors"].append({"stage": "artifact", "name": name,
                                              "type": type(error).__name__, "error": str(error)})
        passed = (receipt.get("child_terminal_received") and receipt.get("child_exit_code") == 0
            and not receipt.get("wall_budget_exhausted") and not receipt["errors"] and receipt.get("source_unchanged")
            and receipt.get("protocol_unchanged")
            and controls.get("status") == "passed" and controls.get("groups_attempted") == 8
            and controls.get("groups_completed") == 8)
        receipt["status"] = "passed_synthetic_external_data_controls" if passed else "failed"
        receipt["checks_attempted"] = controls.get("checks_attempted")
        receipt["checks_completed"] = controls.get("checks_completed")
        receipt["operator_wall_seconds_before_receipt"] = time.monotonic() - start
        try:
            if not created:
                raise ValueError("no fresh output directory; stdout receipt only")
            raw = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
            if len(raw) > CAP:
                raise ValueError("operator receipt cap")
            with (output / "OPERATOR_COST.json").open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as error:
            receipt.update(status="failed", receipt_write_error={"type": type(error).__name__, "error": str(error)})
        print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    return 0 if receipt["status"] == "passed_synthetic_external_data_controls" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
