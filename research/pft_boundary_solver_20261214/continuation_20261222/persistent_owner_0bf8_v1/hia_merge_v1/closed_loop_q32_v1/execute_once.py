"""Execute the frozen run and verifier once; supervise their owned process groups."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

ENTRY_WALL, ENTRY_CPU = time.perf_counter(), time.process_time()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def child_cpu():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return value.ru_utime + value.ru_stime


def signal_group(pid, signal_number):
    try:
        os.killpg(pid, signal_number)
    except ProcessLookupError:
        pass


def invoke(label, argv, root, out, limit):
    wall, cpu, child = time.perf_counter(), time.process_time(), child_cpu()
    event = {"name": label, "argv": argv, "timeout_seconds": limit,
             "start_unix_ns": time.time_ns(), "state": "starting",
             "automatic_retries": 0}
    dump(out / (label + ".start.json"), event)
    timed_out = False
    with (out / (label + ".stdout")).open("xb") as stdout, \
            (out / (label + ".stderr")).open("xb") as stderr:
        proc = subprocess.Popen(argv, cwd=str(root), stdout=stdout, stderr=stderr,
                                start_new_session=True)
        try:
            proc.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            timed_out = True
            signal_group(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                signal_group(proc.pid, signal.SIGKILL)
                proc.wait(timeout=10)
        finally:
            if proc.poll() is None:
                signal_group(proc.pid, signal.SIGKILL)
                proc.wait(timeout=10)
            if proc.returncode != 0:
                # The only members of this new session/group are our child and its owners.
                signal_group(proc.pid, signal.SIGKILL)
    event.update(state="finished", pid=proc.pid, exit_code=proc.returncode, timed_out=timed_out,
                 end_unix_ns=time.time_ns(), full_subprocess_wall=time.perf_counter() - wall,
                 wrapper_cpu=time.process_time() - cpu,
                 reaped_subprocess_cpu=child_cpu() - child,
                 scope="Includes child interpreter startup and child/reaped-owner CPU; do not add nested run costs.")
    dump(out / (label + ".finish.json"), event)
    return event


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("inputs", "owner-source", "native", "freeze", "go-commit", "out"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    freeze = json.loads(Path(args.freeze).read_text())
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    if (freeze.get("schema") != "pft.hia.closed-loop-q32.freeze.v1"
            or freeze.get("git_commit") != args.go_commit or len(args.go_commit) != 40
            or set(freeze.get("files", {})) != set(protocol["source_files"])):
        raise ValueError("FREEZE_OR_GO_IDENTITY")
    for name in protocol["source_files"]:
        if sha((root / name).read_bytes()) != freeze["files"][name]:
            raise ValueError("SOURCE_MISMATCH:" + name)
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[name] = "1"
    start_child_cpu = child_cpu()
    common = ["--inputs", str(Path(args.inputs).resolve()),
              "--owner-source", str(Path(args.owner_source).resolve()),
              "--native", str(Path(args.native).resolve()),
              "--freeze", str(Path(args.freeze).resolve()), "--go-commit", args.go_commit]
    records = []
    run = invoke("run", [sys.executable, "-B", str(root / "run_closedloop.py"), *common,
                          "--out", str(out / "run")], root, out, protocol["timeouts"]["run_seconds"])
    records.append(run)
    verification = None
    if run["exit_code"] == 0 and not run["timed_out"]:
        verification = invoke(
            "verify", [sys.executable, "-B", str(root / "verify_closedloop.py"), *common,
                       "--run", str(out / "run"), "--out", str(out / "INDEPENDENT.json")],
            root, out, protocol["timeouts"]["verify_seconds"])
        records.append(verification)
    passed = bool(verification and verification["exit_code"] == 0 and not verification["timed_out"])
    artifacts = []
    for path in sorted(out.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            artifacts.append({"path": str(path.relative_to(out)), "bytes": len(data), "sha256": sha(data)})
    summary = {
        "schema": "pft.hia.closed-loop-q32.execution.v1", "freeze_commit": args.go_commit,
        "source_sha256": freeze["files"], "execution_attempts": 1,
        "all_gates_passed": passed, "records": records, "artifacts": artifacts,
        "entry_wall_through_artifact_collection": time.perf_counter() - ENTRY_WALL,
        "entry_cpu_through_artifact_collection": time.process_time() - ENTRY_CPU,
        "reaped_children_cpu": child_cpu() - start_child_cpu,
        "cost_scope": "Run and saved-data verifier subprocesses, interpreter startup and owned children are included. Own pre-timer interpreter startup, this final receipt write, host supervisor, source/artifact transfer, and control-plane RPC costs require separate receipts. Nested timers must not be summed twice.",
        "native_historical_build_cost": "Reuse exact archived ELF; previous emit/qualification cost is retained under references, not erased or asserted free.",
        "scope": protocol["scope"]}
    dump(out / "EXECUTION.json", summary)
    print(json.dumps({"all_gates_passed": passed, "execution_attempts": 1,
                      "out": str(out), "files_collected": len(artifacts)}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
