"""One new bounded semantic qualification; prepared source, not yet executed."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parent
REQUIRED = (
    "limits_work.py", "exact_reference.py", "records.py", "contexts.py",
    "data_axis.py", "parameter_axis.py", "canonical_wire.py",
    "test_boundary_contracts.py", "run_qualification.py", "wire_process_cleanup_v2.py",
    "THEORY_V1_ZH.md", "API_V1_ZH.md", "QUALIFICATION_PROTOCOL_V1.json")
CLEANUP_SHA = "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"
SOURCE_CAP = 262144
OUTPUT_CAP = 4194304
WALL_SECONDS = 60.0


def bounded(path, cap, ledger):
    ledger["read_attempted"] += 1
    if path.is_symlink() or not path.is_file() or path.stat().st_size > cap:
        raise RuntimeError("missing, symlink or oversized: " + path.name)
    with path.open("rb") as handle:
        raw = handle.read(cap + 1)
    ledger["bytes_returned"] += len(raw)
    if len(raw) > cap:
        raise RuntimeError("bounded read overflow: " + path.name)
    ledger["read_completed"] += 1
    return raw


def identity(path, cap, ledger):
    raw = bounded(path, cap, ledger)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def inventory(expected, errors, stage, ledger):
    observed = {}
    for name in REQUIRED:
        try:
            observed[name] = identity(BASE / name, SOURCE_CAP, ledger)
            if observed[name] != expected.get(name):
                raise RuntimeError("source identity mismatch")
        except BaseException as error:
            observed.setdefault(name, None)
            errors.append({"stage": stage, "file": name,
                           "error_type": type(error).__name__, "error": str(error)[:512]})
    return observed


def preserve_limit(which, soft_cap, hard_cap):
    soft, hard = resource.getrlimit(which)
    new_hard = hard_cap if hard == resource.RLIM_INFINITY else min(hard, hard_cap)
    new_soft = soft_cap if soft == resource.RLIM_INFINITY else min(soft, soft_cap)
    resource.setrlimit(which, (min(new_soft, new_hard), new_hard))


def child_once(out, cpu, cleanup):
    row = {"process_start_attempted": 0, "process_started": 0,
           "child_terminal_received": False, "normal_terminal_received": False,
           "child_exit_code": None, "wall_timed_out": False, "errors": []}
    process = None
    start = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)

    def constrain():
        os.sched_setaffinity(0, {cpu})
        preserve_limit(resource.RLIMIT_AS, 536870912, 536870912)
        preserve_limit(resource.RLIMIT_CPU, 30, 31)
        preserve_limit(resource.RLIMIT_FSIZE, OUTPUT_CAP, OUTPUT_CAP)
        preserve_limit(resource.RLIMIT_CORE, 0, 0)
        preserve_limit(resource.RLIMIT_NOFILE, 128, 128)
        current_nice = os.nice(0)
        if current_nice < 15:
            os.nice(15 - current_nice)

    environment = os.environ.copy()  # In particular, HOME is not changed.
    environment.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    try:
        with (out / "STDOUT.txt").open("xb") as stdout, (out / "STDERR.txt").open("xb") as stderr:
            row["process_start_attempted"] = 1
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", str(BASE / "test_boundary_contracts.py"),
                 "--output", str(out / "BOUNDARY_CONTROLS.json")],
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, cwd=BASE,
                env=environment, start_new_session=True, preexec_fn=constrain)
            row["process_started"] = 1
            deadline = start + WALL_SECONDS
            while time.monotonic() < deadline:
                row["wait4_attempted"] = row.get("wait4_attempted", 0) + 1
                waited = os.wait4(process.pid, os.WNOHANG)
                row["wait4_returned"] = row.get("wait4_returned", 0) + 1
                if cleanup["observe_terminal"](process, row, waited, "normal_loop"):
                    row["normal_terminal_received"] = True
                    break
                time.sleep(0.02)
            if not row["normal_terminal_received"]:
                row["wall_timed_out"] = True
    except BaseException as error:
        row["errors"].append({"error_type": type(error).__name__, "error": str(error)[:512]})
    finally:
        cleanup["cleanup_child"](process, row)
        cleanup["finalize_cost"](process, row, before,
                                 resource.getrusage(resource.RUSAGE_CHILDREN),
                                 time.monotonic() - start)
        if process is None and row["process_start_attempted"]:
            row.update(terminal_unknown=True, complete_child_cost_available=False,
                       whole_child_tree_cpu_seconds=None, waited_process_peak_rss_kib=None,
                       launch_without_retained_handle=True)
    row["normal_success"] = (row["normal_terminal_received"] and row["child_exit_code"] == 0
                             and not row["wall_timed_out"] and not row["errors"])
    return row


def limited_pair(value, soft_cap, hard_cap):
    return (type(value) is list and len(value) == 2
            and all(type(x) is int and x >= 0 for x in value)
            and value[0] <= min(soft_cap, value[1]) and value[1] <= hard_cap)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    freeze_path, out = Path(args.freeze).resolve(), Path(args.out).resolve()
    if out.exists():
        raise RuntimeError("create-only output directory; no automatic retry")
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    errors, expected, before, after = [], {}, {}, {}
    ledger = {"read_attempted": 0, "read_completed": 0, "bytes_returned": 0}
    child = None
    controls = None
    freeze_before = freeze_after = None
    valid_controls = False
    outputs = {}
    cpu = None
    try:
        freeze_raw = bounded(freeze_path, SOURCE_CAP, ledger)
        freeze_before = {"bytes": len(freeze_raw), "sha256": hashlib.sha256(freeze_raw).hexdigest()}
        freeze = json.loads(freeze_raw)
        if (type(freeze) is not dict
                or freeze.get("schema") != "hepta.typed-cell-stats.source-freeze.v1"
                or freeze.get("status") != "prepared_not_executed"
                or type(freeze.get("files")) is not dict
                or set(freeze["files"]) != set(REQUIRED)):
            raise RuntimeError("freeze schema or source roster")
        expected = freeze["files"]
        before = inventory(expected, errors, "before", ledger)
        if errors:
            raise RuntimeError("source preflight rejected")
        helper = bounded(BASE / "wire_process_cleanup_v2.py", SOURCE_CAP, ledger)
        if hashlib.sha256(helper).hexdigest() != CLEANUP_SHA:
            raise RuntimeError("unchanged cleanup helper identity")
        cleanup = {"__name__": "typed_statistics_owned_child_cleanup"}
        exec(compile(helper, str(BASE / "wire_process_cleanup_v2.py"), "exec"), cleanup)
        cpu = min(os.sched_getaffinity(0))
        child = child_once(out, cpu, cleanup)
    except BaseException as error:
        errors.append({"stage": "prepare_or_child", "error_type": type(error).__name__,
                       "error": str(error)[:512]})
    finally:
        after = inventory(expected, errors, "after", ledger)
        try:
            freeze_after = identity(freeze_path, SOURCE_CAP, ledger)
            if freeze_after != freeze_before:
                raise RuntimeError("freeze changed")
        except BaseException as error:
            errors.append({"stage": "freeze_after", "error": str(error)[:512]})
        try:
            controls = json.loads(bounded(out / "BOUNDARY_CONTROLS.json", OUTPUT_CAP, ledger))
            rows = controls.get("groups")
            calls = controls.get("calls")
            limits = controls.get("resource_limits", {})
            valid_controls = (
                controls.get("schema") == "hepta.typed-cell-stats.boundary-controls.v1"
                and controls.get("status") == "passed"
                and type(rows) is list and [x.get("group") for x in rows]
                    == ["group_" + str(i).zfill(2) for i in range(1, 13)]
                and all(x.get("status") == "passed" for x in rows)
                and type(calls) is list and type(controls.get("api_calls")) is int
                and controls["api_calls"] == len(calls) <= 512
                and all(type(x.get("trace")) is dict
                        and x["trace"].get("status") in ("completed", "failed") for x in calls)
                and type(controls.get("expected_rejections")) is int
                and controls["expected_rejections"]
                    == sum(x["trace"]["status"] == "failed" for x in calls)
                and all(type(x.get("returned")) is bool
                        and x["returned"] == (x["trace"]["status"] == "completed") for x in calls)
                and type(controls.get("invalid_trace_preflight_rejections")) is int
                and controls["invalid_trace_preflight_rejections"] == 1
                and controls.get("external_attempts") == {"process": 0, "network": 0}
                and limits.get("cpu_affinity") == [cpu]
                and limited_pair(limits.get("address_space"), 536870912, 536870912)
                and limited_pair(limits.get("cpu_seconds"), 30, 31)
                and limited_pair(limits.get("file_bytes"), OUTPUT_CAP, OUTPUT_CAP)
                and all(type(controls.get(k)) is int and controls[k] == 0
                        for k in ("model_graph_calls", "private_npz_reads",
                                  "network_experiments", "old_suites_reexecuted")))
            if not valid_controls:
                raise RuntimeError("controls admission gate")
        except BaseException as error:
            errors.append({"stage": "controls", "error_type": type(error).__name__,
                           "error": str(error)[:512]})
        for name in ("STDOUT.txt", "STDERR.txt", "BOUNDARY_CONTROLS.json"):
            try:
                outputs[name] = identity(out / name, OUTPUT_CAP, ledger)
            except BaseException as error:
                outputs[name] = None
                errors.append({"stage": "output", "file": name, "error": str(error)[:512]})
    passed = bool(child and child["normal_success"] and valid_controls and before == after
                  and freeze_before == freeze_after and not errors)
    result = {"schema": "hepta.typed-cell-stats.qualification-operator.v1",
              "status": "passed" if passed else "failed", "errors": errors, "child": child,
              "source_before": before, "source_after": after,
              "freeze_before": freeze_before, "freeze_after": freeze_after,
              "valid_controls": valid_controls, "outputs": outputs, "io": ledger,
              "io_scope": "bytes returned by bounded Python reads; physical/failed-read I/O unmeasured",
              "operator_wall_seconds": time.monotonic() - started,
              "wall_scope": "preflight through output identities, excluding receipt serialization",
              "automatic_retries": 0, "scientific_inputs": 0, "model_calls": 0}
    raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    try:
        if len(raw) > 1048576:
            raise RuntimeError("receipt cap")
        with (out / "OPERATOR_RECEIPT.json").open("xb") as handle:
            handle.write(raw)
    except BaseException as error:
        result.update(status="receipt_write_failed",
                      receipt_error={"type": type(error).__name__, "error": str(error)[:512]})
        print(json.dumps(result, sort_keys=True))
        return 1
    print(json.dumps({"status": result["status"], "child": child,
                      "valid_controls": valid_controls}, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
