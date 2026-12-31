"""V2: bounded source/result reads; one child, no automatic rerun."""
import argparse
import hashlib
import importlib.util
import json
import os
import resource
import signal
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
REQUIRED = (
    "legacy_bindings.py", "handle_records.py", "verified_handles.py", "handle_cli.py",
    "handle_test_support.py", "test_verified_handles_v1.py",
    "qualify_verified_handles_v1.py", "qualify_verified_handles_v2.py",
    "wire_process_cleanup_v2.py", "QUALIFICATION_V2_BOUNDED_READ_NOTE_ZH.md",
    "legacy/affine_exact.py", "legacy/ledger_model.py",
    "legacy/envelope_ledger.py", "legacy/ledger_codec.py",
    "API_SCOPE_V1_ZH.md", "QUALIFICATION_PROTOCOL_V1_ZH.md",
)
CLEANUP_SHA = "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"
MAX_FILE = 16777216
WALL_SECONDS = 60.0


def bounded_bytes(path, cap=MAX_FILE):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > cap:
        raise RuntimeError("missing, symlink, or oversized file: " + str(path))
    with path.open("rb") as stream:
        data = stream.read(cap + 1)
    if len(data) > cap:
        raise RuntimeError("file exceeded bounded read cap: " + str(path))
    return data


def identity(path, cap=MAX_FILE):
    data = bounded_bytes(path, cap)
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def inventory_sources(expected, errors, stage):
    found = {}
    for name in REQUIRED:
        try:
            value = identity(BASE/name, 1048576)
            found[name] = value
            if value != expected.get(name):
                errors.append(dict(stage=stage, file=name, error="source identity mismatch"))
        except BaseException as error:
            found[name] = None
            errors.append(dict(stage=stage, file=name, type=type(error).__name__, error=str(error)))
    return found


def load_cleanup():
    if identity(BASE/"wire_process_cleanup_v2.py")["sha256"] != CLEANUP_SHA:
        raise RuntimeError("unchanged cleanup helper identity mismatch")
    spec = importlib.util.spec_from_file_location("handle_owned_child_cleanup", BASE/"wire_process_cleanup_v2.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def child_once(out, cpu, cleanup):
    row = dict(process_start_attempted=0, process_started=0,
               child_terminal_received=False, normal_terminal_received=False,
               child_exit_code=None, wall_timed_out=False, errors=[],
               wait4_attempted=0, wait4_returned=0)
    process = None
    t0 = time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)

    def constrain():
        os.sched_setaffinity(0, {cpu})
        resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
        resource.setrlimit(resource.RLIMIT_CPU, (30, 31))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "LC_ALL", "TMPDIR")}
    env.update(PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    try:
        with (out/"STDOUT.txt").open("xb") as stdout, (out/"STDERR.txt").open("xb") as stderr:
            row["process_start_attempted"] = 1
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", str(BASE/"test_verified_handles_v1.py"), str(out)],
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, cwd=BASE,
                env=env, start_new_session=True, preexec_fn=constrain)
            row["process_started"] = 1
            deadline = time.monotonic() + WALL_SECONDS
            while time.monotonic() < deadline:
                row["wait4_attempted"] += 1
                waited = os.wait4(process.pid, os.WNOHANG)
                row["wait4_returned"] += 1
                if cleanup.observe_terminal(process, row, waited, "normal_loop"):
                    row["normal_terminal_received"] = True
                    break
                time.sleep(0.02)
            if not row["normal_terminal_received"]:
                row["wall_timed_out"] = True
    except BaseException as error:
        row["errors"].append(dict(type=type(error).__name__, error=str(error)))
    finally:
        cleanup.cleanup_child(process, row)
        cleanup.finalize_cost(process, row, before,
            resource.getrusage(resource.RUSAGE_CHILDREN), time.monotonic()-t0)
    row["normal_success"] = (row["normal_terminal_received"] and
        row["child_exit_code"] == 0 and not row["wall_timed_out"] and not row["errors"])
    return row


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    freeze_path, out = Path(args.freeze).resolve(), Path(args.out).resolve()
    if out.exists():
        raise RuntimeError("output already exists; never overwrite or retry a previous run")
    out.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    errors, before, after, expected = [], {}, {}, {}
    freeze_before = freeze_after = None
    child = None
    controls = None
    cpu = None
    try:
        freeze_before = identity(freeze_path, 1048576)
        freeze = json.loads(bounded_bytes(freeze_path, 1048576))
        if (type(freeze) is not dict or
                freeze.get("schema") != "hepta.verified-handles.source-freeze.v1" or
                freeze.get("status") != "prepared_not_executed" or
                type(freeze.get("files")) is not dict or
                set(freeze["files"]) != set(REQUIRED)):
            raise RuntimeError("freeze schema/file roster")
        expected = freeze["files"]
        before = inventory_sources(expected, errors, "before")
        if errors:
            raise RuntimeError("source preflight rejected; no child started")
        cleanup = load_cleanup()
        cpu = min(os.sched_getaffinity(0))
        child = child_once(out, cpu, cleanup)
    except BaseException as error:
        errors.append(dict(stage="prepare_or_child", type=type(error).__name__, error=str(error)))
    finally:
        after = inventory_sources(expected, errors, "after")
        try:
            freeze_after = identity(freeze_path, 1048576)
            if freeze_after != freeze_before:
                errors.append(dict(stage="after", error="freeze bytes changed"))
        except BaseException as error:
            errors.append(dict(stage="freeze_after", type=type(error).__name__, error=str(error)))
        try:
            controls = json.loads(bounded_bytes(out/"CONTROLS.json"))
        except BaseException as error:
            errors.append(dict(stage="controls", type=type(error).__name__, error=str(error)))

    nested_known = (type(controls) is dict and
                    controls.get("all_nested_children_terminal") is True)
    if child is not None and not nested_known:
        child["owned_child_wait4_observation"] = child.get("observed_wait4_usage")
        child["complete_child_cost_available"] = False
        child["whole_child_tree_cpu_seconds"] = None
        child["waited_process_peak_rss_kib"] = None
        child["child_cost_scope"] += "; nested CLI terminal set unavailable, full-tree costs unknown"
    valid_controls = False
    try:
        if type(controls) is not dict:
            raise RuntimeError("controls object missing")
        limits = controls.get("resource_limits")
        nested = controls.get("cli_children")
        if type(limits) is not dict or type(nested) is not list:
            raise RuntimeError("controls resource/nested-child shapes")
        valid_controls = (
            controls.get("schema") == "hepta.verified-handles.synthetic-controls.v1" and
            controls.get("attempted") == 12 and controls.get("passed") == 12 and
            nested_known and len(nested) == 2 and
            all(type(r) is dict and r.get("terminal_confirmed") is True for r in nested) and
            limits.get("cpu_affinity") == [cpu] and
            limits.get("address_space") == [536870912, 536870912] and
            limits.get("cpu_seconds") == [30, 31] and
            limits.get("file_bytes") == [MAX_FILE, MAX_FILE] and
            all(type(controls.get(k)) is int and controls[k] == 0 for k in
                ("actual_inputs", "npz_reads", "model_forwards", "new_candidates",
                 "old_qualification_suites_rerun")))
        if not valid_controls:
            errors.append(dict(stage="controls_gate", error="controls or resource gate rejected"))
    except BaseException as error:
        errors.append(dict(stage="controls_gate", type=type(error).__name__, error=str(error)))
    outputs = {}
    try:
        paths = sorted(out.iterdir())
        if len(paths) > 32:
            raise RuntimeError("output file count exceeded")
        for path in paths:
            try:
                outputs[path.name] = identity(path)
            except BaseException as error:
                outputs[path.name] = None
                errors.append(dict(stage="output", file=path.name,
                                   type=type(error).__name__, error=str(error)))
    except BaseException as error:
        errors.append(dict(stage="inventory", type=type(error).__name__, error=str(error)))
    passed = bool(child and child["normal_success"] and valid_controls and
                  before == after and freeze_before == freeze_after and not errors)
    result = dict(schema="hepta.verified-handles.qualification-operator.v1",
        passed=passed, status="passed" if passed else "failed",
        errors=errors, source_before=before, source_after=after,
        source_unchanged=bool(before) and before == after,
        freeze_before=freeze_before, freeze_after=freeze_after, child=child,
        valid_controls=valid_controls, outputs=outputs,
        operator_wall_seconds=time.monotonic()-start,
        wall_scope="source/freeze preflight through output inventory, excluding receipt serialization",
        retries=0, actual_inputs=0, npz_reads=0, model_forwards=0, new_candidates=0)
    try:
        with (out/"OPERATOR_RECEIPT.json").open("x") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
    except BaseException as error:
        result["passed"], result["status"] = False, "receipt_write_failed"
        result["errors"].append(dict(stage="receipt", type=type(error).__name__, error=str(error)))
        print(json.dumps(result, sort_keys=True))
        return 1
    print(json.dumps(dict(passed=passed, status=result["status"], child=child), sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
