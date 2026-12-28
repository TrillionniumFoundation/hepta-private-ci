"""Single-use bounded launcher; requires a root-published source freeze.

No scheduler, remote host, model, retry, or automatic Git mutation.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback

FREEZE_SCHEMA = "pft.functional-kl-distributed.source-freeze.v1"
PROTOCOL_SCHEMA = "pft.functional-kl-distributed.synthetic-protocol.v1"
REQUIRED_LOCAL = {
    "contracts.py", "owner.py", "coordinator.py", "upstream.py", "fixture.py",
    "run_synthetic.py", "execute_registered.py", "PROTOCOL.json",
}


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_json(path, value):
    raw = json_bytes(value)
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def checked_hex(value, length, name):
    if len(value) != length or any(char not in "0123456789abcdef" for char in value):
        raise ValueError(name + ": lowercase hexadecimal identity required")
    return value


def verify_freeze(directory, expected_sha256):
    checked_hex(expected_sha256, 64, "source freeze")
    root = Path(directory).resolve()
    path = root / "SOURCE_FREEZE.json"
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("authoritative SOURCE_FREEZE.json hash differs")
    freeze = json.loads(raw)
    if freeze["schema"] != FREEZE_SCHEMA:
        raise ValueError("source freeze schema differs")
    names = [row["path"] for row in freeze["files"]]
    if len(names) != len(set(names)) or not REQUIRED_LOCAL.issubset(names):
        raise ValueError("frozen local source set incomplete or duplicated")
    dependencies = [row["path"] for row in freeze["dependencies"]]
    expected = {"../functional_kl_solver_v1/" + name
                for name in ("functional_kl.py", "newton_cg.py", "joint_solver.py")}
    if not expected.issubset(dependencies):
        raise ValueError("unchanged complete-KL dependencies not frozen")
    seen, observed = set(), []
    for row in freeze["files"] + freeze["dependencies"]:
        relative = row["path"]
        if not isinstance(relative, str) or Path(relative).is_absolute():
            raise ValueError("relative frozen file path required")
        resolved = (root / relative).resolve()
        if not resolved.is_relative_to(root.parent) or resolved == path or str(resolved) in seen:
            raise ValueError("frozen path escapes scope, self-references, or duplicates")
        seen.add(str(resolved))
        data = resolved.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if len(data) != row["bytes"] or actual != row["sha256"]:
            raise ValueError("frozen source bytes differ: " + relative)
        observed.append({"path": relative, "bytes": len(data), "sha256": actual})
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    if protocol["schema"] != PROTOCOL_SCHEMA or not protocol["declared_before_any_execution"]:
        raise ValueError("registered protocol schema differs")
    return freeze, protocol, observed


def environment_metadata(protocol):
    expected = protocol["environment"]
    if not Path(sys.executable).is_absolute() or Path(sys.executable).resolve() != Path(expected["python_executable"]).resolve():
        raise ValueError("absolute registered Python executable differs")
    if platform.python_version() != expected["python_version"]:
        raise ValueError("registered Python version differs")
    versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "threadpoolctl")}
    if any(versions[name] != expected[name] for name in versions):
        raise ValueError("registered scientific package versions differ")
    affinity = sorted(os.sched_getaffinity(0))
    if not affinity or protocol["resources"]["cpu_affinity_count"] != 1:
        raise ValueError("single allowed CPU affinity unavailable")
    return {"python_executable": sys.executable, "resolved_executable": str(Path(sys.executable).resolve()),
            "python_version": platform.python_version(), "packages": versions,
            "platform": platform.platform(), "allowed_cpu_affinity": affinity}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = Path(args.output)
    if not output.is_absolute() or output.resolve().is_relative_to(root):
        raise ValueError("new absolute output directory outside the frozen source is required")
    if not args.run_id or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for c in args.run_id):
        raise ValueError("stable lowercase run id required")
    output.mkdir(parents=True, exist_ok=False)
    started_wall, started_cpu = time.monotonic(), time.process_time()
    write_json(output / "CONTROLLER_STARTED.json",
               {"schema": "pft.functional-kl-distributed.controller-started.v1",
                "run_id": args.run_id, "argv": sys.argv, "source_commit": args.source_commit,
                "source_freeze_sha256": args.source_freeze_sha256, "unix_time": time.time(),
                "operator_launches": 1, "scientific_retries": 0})
    terminal = {"schema": "pft.functional-kl-distributed.controller-terminal.v1",
                "run_id": args.run_id, "complete": False, "accepted": False,
                "operator_launches": 1, "worker_launches": 0, "scientific_retries": 0,
                "physical_owner_jobs": 0, "new_model_forwards": 0,
                "source_commit": args.source_commit, "source_freeze_sha256": args.source_freeze_sha256}
    child, worker_started = None, None
    try:
        checked_hex(args.source_commit, 40, "published source commit")
        _, protocol, before = verify_freeze(root, args.source_freeze_sha256)
        env_meta = environment_metadata(protocol)
        registration = {"schema": "pft.functional-kl-distributed.run-registration.v1",
                        "run_id": args.run_id, "source_commit": args.source_commit,
                        "source_freeze_sha256": args.source_freeze_sha256,
                        "protocol_sha256": hashlib.sha256((root / "PROTOCOL.json").read_bytes()).hexdigest(),
                        "source_directory": str(root), "output_directory": str(output),
                        "sources_before": before, "environment": env_meta,
                        "resources": protocol["resources"], "operator_launches": 1,
                        "maximum_solver_calls": protocol["limits"]["maximum_solver_calls"],
                        "scientific_retries": 0, "physical_owner_jobs": 0}
        registration_sha = write_json(output / "RUN_REGISTRATION.json", registration)
        (output / "SOURCE_FREEZE_USED.json").write_bytes((root / "SOURCE_FREEZE.json").read_bytes())
        (output / "PROTOCOL_USED.json").write_bytes((root / "PROTOCOL.json").read_bytes())
        env = os.environ.copy()
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                   NUMEXPR_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", BLIS_NUM_THREADS="1",
                   PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="0")
        limits = protocol["resources"]
        chosen_cpu = env_meta["allowed_cpu_affinity"][0]

        def set_limits():
            resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"], limits["address_space_bytes"]))
            resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_seconds"], limits["cpu_seconds"]))
            os.sched_setaffinity(0, {chosen_cpu})
            os.nice(limits["nice_increment"])

        argv = [protocol["environment"]["python_executable"], "-B", str(root / "run_synthetic.py"),
                "--registration", str(output / "RUN_REGISTRATION.json"),
                "--registration-sha256", registration_sha]
        write_json(output / "WORKER_LAUNCH.json", {"argv": argv, "chosen_cpu": chosen_cpu,
                  "registration_sha256": registration_sha, "resources": limits,
                  "environment_overrides": {k: env[k] for k in (
                      "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
                      "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "PYTHONDONTWRITEBYTECODE", "PYTHONHASHSEED")}})
        child_usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
        worker_started = time.monotonic()
        with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
            child = subprocess.Popen(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr, start_new_session=True, preexec_fn=set_limits)
            terminal["worker_launches"] = 1
            terminal["worker_pid"] = child.pid
            try:
                code = child.wait(timeout=limits["wall_seconds"])
                terminal["timed_out"] = False
            except subprocess.TimeoutExpired:
                terminal["timed_out"] = True
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    code = child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    code = child.wait()
        terminal["worker_exit_code"] = code
        terminal["worker_cold_wall_seconds"] = time.monotonic() - worker_started
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        terminal["worker_child_CPU_seconds"] = (usage.ru_utime + usage.ru_stime -
                                                child_usage_before.ru_utime - child_usage_before.ru_stime)
        terminal["worker_maximum_RSS_KiB_linux"] = usage.ru_maxrss
        _, _, after = verify_freeze(root, args.source_freeze_sha256)
        terminal["sources_after"] = after
        terminal["sources_unchanged"] = before == after
        result_path = output / "RESULTS.json"
        if result_path.exists():
            worker_result = json.loads(result_path.read_text())
            terminal["worker_result_sha256"] = hashlib.sha256(result_path.read_bytes()).hexdigest()
            terminal["worker_reported_solver_calls"] = worker_result.get("solver_calls")
            terminal["worker_complete"] = worker_result.get("complete", False)
            terminal["accepted"] = bool(code == 0 and not terminal["timed_out"]
                                        and terminal["sources_unchanged"] and worker_result.get("accepted", False))
        else:
            terminal["worker_reported_solver_calls"] = None
            terminal["worker_complete"] = False
            terminal["missing_worker_result_not_assumed_zero_science"] = True
        terminal["complete"] = True
        terminal["status"] = "accepted" if terminal["accepted"] else "worker_rejected_or_incomplete"
    except BaseException as error:
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
        terminal.update(status="controller_failure", error=repr(error), traceback=traceback.format_exc())
    finally:
        terminal["controller_wall_seconds"] = time.monotonic() - started_wall
        terminal["controller_CPU_seconds"] = time.process_time() - started_cpu
        terminal["full_training_speedup"] = None
        terminal["network_wire_bytes"] = None
        write_json(output / "CONTROLLER_TERMINAL.json", terminal)
        print(json.dumps(terminal, sort_keys=True, allow_nan=False))
    return 0 if terminal["accepted"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
