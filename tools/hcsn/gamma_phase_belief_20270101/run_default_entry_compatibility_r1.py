"""One frozen default-entry compatibility replay; no fitting or new traces."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback
import zipfile

def digest_file(path, sync=False):
    size = 0
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        if sync and not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("custody target is not a regular file")
        while chunk := stream.read(1 << 20):
            size += len(chunk)
            digest.update(chunk)
        if sync:
            os.fsync(stream.fileno())
    return {"bytes": size, "sha256": digest.hexdigest()}

def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def strict_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("duplicate JSON key")
        value[key] = item
    return value

def invalid_constant(value):
    raise ValueError("non-finite JSON constant " + value)

def decode(raw):
    return json.loads(raw, object_pairs_hook=strict_object,
                      parse_constant=invalid_constant)

def write_new(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return digest_file(path)

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--environment", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = decode(args.protocol.read_bytes())
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    child = None
    limit = protocol["budgets"]
    inputs = args.inputs.resolve()
    before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)

    def guard():
        if time.monotonic() - started >= limit["parent_wall_seconds"]:
            raise TimeoutError("parent wall budget")

    def verify_environment():
        if digest_file(args.environment) != protocol["environment_file"]:
            raise ValueError("environment manifest identity")
        frozen = decode(args.environment.read_bytes())
        if len(frozen["files"]) != protocol["environment_file_count"]:
            raise ValueError("environment manifest count")
        for row in frozen["files"]:
            guard()
            if digest_file(row["path"]) != {"bytes": row["bytes"], "sha256": row["sha256"]}:
                raise ValueError("runtime file identity")
        for tree in protocol["package_trees"]:
            seen = set()
            for path in Path(tree["root"]).rglob("*"):
                guard()
                if path.is_file():
                    seen.add(str(path.resolve()))
                    if len(seen) > tree["file_count"]:
                        raise ValueError("runtime package acquired unpinned files")
            if (len(seen) != tree["file_count"]
                    or hashlib.sha256(canonical(sorted(seen))).hexdigest()
                    != tree["path_list_sha256"]):
                raise ValueError("runtime package file set changed")
        return frozen

    def input_identities():
        rows = []
        for row in protocol["inputs"]:
            guard()
            current = digest_file(inputs / row["name"])
            if current != {"bytes": row["bytes"], "sha256": row["sha256"]}:
                raise ValueError("input identity: " + row["name"])
            rows.append({"name": row["name"], **current})
        return rows

    def output_budget():
        total = 0
        for path in output.rglob("*"):
            if path.is_symlink():
                raise ValueError("unexpected output symlink")
            if path.is_file():
                total += path.stat().st_size
        if total > limit["all_output_bytes"]:
            raise ValueError("aggregate output byte budget")
        for name in ("stdout.log", "stderr.log"):
            path = output / name
            if path.exists() and path.stat().st_size > limit["per_log_bytes"]:
                raise ValueError("log byte budget")
        return total

    def stop_child():
        if child is None or child.poll() is not None:
            return
        child.terminate()
        try:
            child.wait(timeout=limit["terminate_grace_seconds"])
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=limit["kill_reap_seconds"])

    def interrupted(signum, frame):
        raise InterruptedError("outer signal " + str(signum))

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        if digest_file(__file__) != protocol["runner"]:
            raise ValueError("compatibility runner identity")
        if not sys.flags.isolated or not sys.dont_write_bytecode:
            raise ValueError("wrapper requires isolated no-bytecode Python")
        frozen_env = verify_environment()
        if sys.version != frozen_env["python"]:
            raise ValueError("parent interpreter version")
        if str(Path(sys.executable).resolve()) != frozen_env["executable"]:
            raise ValueError("parent interpreter path")
        original_inputs = input_identities()
        write_new(output / "SOURCE_BEFORE.json", original_inputs)
        work = output / "work"
        work.mkdir()
        for row in protocol["inputs"]:
            if row["role"] == "work_source":
                with (work / row["name"]).open("xb") as stream:
                    stream.write((inputs / row["name"]).read_bytes())
        command = [sys.executable, "-I", "-B", str(work / "qualify_cli_v2.py")]
        write_new(output / "REQUEST.private.json", {
            "argv": command, "env": protocol["child_environment"],
            "parent_pid": os.getpid(), "single_driver_attempt": True})
        def child_limits():
            resource.setrlimit(resource.RLIMIT_CPU, (limit["child_cpu_soft_seconds"],
                                                    limit["child_cpu_hard_seconds"]))
            resource.setrlimit(resource.RLIMIT_AS, (limit["child_address_space_bytes"],
                                                   limit["child_address_space_bytes"]))
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit["all_output_bytes"],
                                                      limit["all_output_bytes"]))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        child_started = time.monotonic()
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            child = subprocess.Popen(command, cwd=work, env=protocol["child_environment"],
                                     stdout=stdout, stderr=stderr, preexec_fn=child_limits)
            # No new session: the external timeout also covers the inherited group.
            while child.poll() is None:
                guard()
                output_budget()
                if time.monotonic() - child_started >= limit["child_wall_seconds"]:
                    raise TimeoutError("driver wall budget")
                time.sleep(0.05)
            stdout.flush()
            os.fsync(stdout.fileno())
            stderr.flush()
            os.fsync(stderr.fileno())
        after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt = {
            "exit_code": child.returncode,
            "wall_through_driver_logs_fsync": time.monotonic() - child_started,
            "child_user_cpu_delta": after_cpu.ru_utime - before_cpu.ru_utime,
            "child_system_cpu_delta": after_cpu.ru_stime - before_cpu.ru_stime,
            "child_peak_rss_kib": after_cpu.ru_maxrss,
            "stdout": digest_file(output / "stdout.log"),
            "stderr": digest_file(output / "stderr.log")}
        write_new(output / "DRIVER_TERMINAL.private.json", receipt)
        if child.returncode != 0 or (work / "failure_v1.json").exists():
            raise ValueError("default driver did not succeed")
        stdout_lines = (output / "stdout.log").read_text().splitlines()
        if len(stdout_lines) != 8:
            raise ValueError("expected six progress, gate and CLI records")
        cli = decode(stdout_lines[-1])
        result_path = work / "results_v1.json"
        result = decode(result_path.read_bytes())
        gates = result.get("gates")
        if type(gates) is not dict or set(gates) != set(protocol["gate_names"]):
            raise ValueError("exact gate names")
        if any(type(v) is not bool or v is not True for v in gates.values()):
            raise ValueError("all nine gates must be true booleans")
        if result.get("all_gates_pass") is not True:
            raise ValueError("aggregate gate")
        if (cli.get("schema") != "hepta.gamma-phase.cli-status.v2"
                or cli.get("accepted") is not True
                or cli.get("original_driver_executed") is not True
                or cli.get("candidate_namespace_loaded") is not True
                or cli.get("scope") != "new_driver_exit_contract"
                or cli.get("failed_gates") != []
                or cli.get("result_bytes") != result_path.stat().st_size
                or cli.get("result_sha256") != digest_file(result_path)["sha256"]):
            raise ValueError("actual final CLI receipt")
        baseline = decode((inputs / "results_v1.json").read_bytes())
        scientific_new = dict(result)
        scientific_old = dict(baseline)
        for field in ("environment", "elapsed_seconds"):
            scientific_new.pop(field)
            scientific_old.pop(field)
        if canonical(scientific_new) != canonical(scientific_old):
            raise ValueError("scientific RESULT differs from original")
        if any(result["environment"][key] != frozen_env[key]
               for key in ("python", "numpy", "scipy")):
            raise ValueError("actual driver environment")
        if (work / "records_v1.jsonl").read_bytes() != (inputs / "records_v1.jsonl").read_bytes():
            raise ValueError("raw records differ from original")
        records = (work / "records_v1.jsonl").read_bytes().splitlines()
        if len(records) != protocol["expected_records"]:
            raise ValueError("record count")
        expected_arrays = {f"case_{case}_{bound}.npy" for case in range(6)
                           for bound in ("lower", "upper")}
        with zipfile.ZipFile(work / "state_bounds_v1.npz") as new, zipfile.ZipFile(inputs / "state_bounds_v1.npz") as old:
            if (len(new.namelist()) != 12 or set(new.namelist()) != expected_arrays
                    or len(old.namelist()) != 12 or set(old.namelist()) != expected_arrays
                    or new.testzip() is not None or old.testzip() is not None):
                raise ValueError("NPZ members or CRC")
            arrays = []
            for name in sorted(expected_arrays):
                guard()
                a, b = new.read(name), old.read(name)
                if a != b:
                    raise ValueError("NPY member bytes differ: " + name)
                arrays.append({"name": name, "bytes": len(a),
                               "sha256": hashlib.sha256(a).hexdigest()})
        source_after = input_identities()
        for row in protocol["inputs"]:
            if row["role"] == "work_source":
                if digest_file(work / row["name"]) != {"bytes": row["bytes"], "sha256": row["sha256"]}:
                    raise ValueError("copied scientific source changed")
        verify_environment()
        write_new(output / "SOURCE_AFTER.json", source_after)
        if source_after != original_inputs:
            raise ValueError("input changed")
        guard()
        output_budget()
        result_summary = {
            "schema": "hepta.gamma-default-entry.compatibility-result.r0",
            "accepted": True, "original_driver_invocations": 1,
            "deterministic_panel_reexecutions": 1, "new_random_traces": 0,
            "distinct_reused_traces": 6, "raw_records_equal": 208,
            "npy_members_equal": arrays, "scientific_result_exact_equal": True,
            "result_comparison_excludes": ["environment", "elapsed_seconds"],
            "final_cli_receipt": cli, "source_before_after_equal": True,
            "environment_before_after_equal": True, "provider_calls": 0,
            "wall_through_checks": time.monotonic() - started,
            "timing_excludes": "final summary/manifest writes and external process termination"}
        write_new(output / "RESULT.json", result_summary)
        manifest = []
        for path in sorted(output.rglob("*")):
            if path.is_file():
                manifest.append({"path": str(path.relative_to(output)),
                                 **digest_file(path, sync=True)})
        write_new(output / "CLOSED.json", {"schema": "hepta.gamma-default.closed.v1",
                                          "files": manifest, "accepted": True})
        sync_directory(work)
        sync_directory(output)
        sync_directory(output.parent)
        output_budget()
        guard()
        print(json.dumps({"accepted": True, "result": digest_file(output / "RESULT.json"),
                          "closed": digest_file(output / "CLOSED.json")}, sort_keys=True))
        return 0
    except BaseException as error:
        try:
            stop_child()
        except BaseException as cleanup:
            cleanup_error = repr(cleanup)
        else:
            cleanup_error = None
        for name in ("stdout.log", "stderr.log"):
            path = output / name
            if path.exists():
                with path.open("rb") as stream:
                    os.fsync(stream.fileno())
        failure = {"schema": "hepta.gamma-default.compatibility-failure.r0",
                   "accepted": False, "error": repr(error),
                   "traceback": traceback.format_exc(), "cleanup_error": cleanup_error,
                   "child_exit": None if child is None else child.returncode,
                   "wall_seconds": time.monotonic() - started,
                   "automatic_retry": False}
        if not (output / "FAILURE.json").exists():
            write_new(output / "FAILURE.json", failure)
        print(json.dumps({"accepted": False, "error": repr(error)}, sort_keys=True),
              file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
