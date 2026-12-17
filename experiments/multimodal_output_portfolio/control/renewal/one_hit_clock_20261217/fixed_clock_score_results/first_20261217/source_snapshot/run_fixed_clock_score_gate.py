"""One bounded engineering invocation; never import the tested modules here."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent
WALL_SECONDS = 10
MEMORY_BYTES = 256 * 1024**2
EXPECTED = {
    "fixed_clock_score.py": "d14a18e3022dd984923c50008966d7bef4dcf47b",
    "initial_gap_kernel.py": "607ec103d97a4abb6fa4805a658b5abbfb5fc996",
    "verify_fixed_clock_score.py": "ec1b6801af532029d213313d4e8da1f15e2df54c",
}
THREAD_KEYS = (
    "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
)
GROUP_NAMES = (
    "normalization_and_stopped_drift", "fixed_observation_and_broadcast",
    "state_paths_and_broadcast_vjp", "domain_and_boundary_rejections",
)
REJECTION_NAMES = (
    "integer_mark", "float32_observation", "nonfinite_observation", "zero_observation",
    "hit_clock_boundary", "hit_after_clock", "float32_physical", "gap_domain",
    "drift_domain", "sigma_domain", "barrier_domain", "zero_clock", "nonfinite_clock",
    "tensor_clock_type", "clock_domain", "empty_mark", "empty_physical",
    "broadcast_mismatch", "huge_survival", "tiny_hit_time", "tiny_clock",
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(raw):
    header = b"blob " + str(len(raw)).encode("ascii") + b"\x00"
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(header + raw).hexdigest()}


def write_json(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(data)
    temporary.replace(path)


def child(run_dir, cpu):
    os.sched_setaffinity(0, {cpu})
    os.setpriority(os.PRIO_PROCESS, 0, 15)
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    started = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "pid": os.getpid(), "python": platform.python_version(),
        "python_optimization": sys.flags.optimize,
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "nice": os.getpriority(os.PRIO_PROCESS, 0),
        "cpu_limits": list(resource.getrlimit(resource.RLIMIT_CPU)),
        "address_space_limits": list(resource.getrlimit(resource.RLIMIT_AS)),
        "core_limits": list(resource.getrlimit(resource.RLIMIT_CORE)),
        "thread_environment": {key: os.environ.get(key) for key in THREAD_KEYS},
    }
    write_json(run_dir / "started.json", started)
    require(started["python_optimization"] == 0, "child optimization enabled")
    command = [
        sys.executable, "-I", "-B", str(ROOT / "verify_fixed_clock_score.py"),
        "--source", str(ROOT / "fixed_clock_score.py"),
        "--reference", str(ROOT / "initial_gap_kernel.py"),
        "--output", str(run_dir / "verification.json"),
    ]
    os.execv(sys.executable, command)


def group_present(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False


def close_owned_group(process, receipt, run_dir):
    began = time.monotonic()
    observation = {"pgid": process.pid, "leader_exit_before_cleanup": process.poll(),
                   "present_after_wait": None, "signal_sent": False, "gone": False}
    receipt["process_group"] = observation
    try:
        observation["present_after_wait"] = group_present(process.pid)
        if observation["present_after_wait"]:
            receipt.update(status="failed", process_group_error="owned group remained")
            try:
                os.killpg(process.pid, signal.SIGKILL)
                observation["signal_sent"] = True
            except ProcessLookupError:
                pass
        deadline = began + 2.0
        while True:
            process.poll()
            if not group_present(process.pid):
                observation["gone"] = True
                break
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("owned process group remained after bounded cleanup")
            time.sleep(min(0.01, left))
    except Exception as error:
        receipt.update(status="failed", cleanup_error=str(error))
    finally:
        observation["wall_seconds"] = time.monotonic() - began
        if observation["wall_seconds"] > 2.0:
            receipt.update(status="failed", cleanup_error="cleanup wall exceeded 2 seconds")
        write_json(run_dir / "cleanup.json", observation)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path,
                        default=ROOT.parent / "initial_gap_20261217" / "initial_gap_kernel.py")
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    run_dir = args.run_dir.resolve()
    run_dir.mkdir(parents=True, exist_ok=False)
    began = time.monotonic()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt = {
        "schema": "hepta.fixed_clock_score.bounded_engineering.v1",
        "status": "failed", "started_utc": datetime.now(timezone.utc).isoformat(),
        "launcher_python": platform.python_version(),
        "launcher_optimization": sys.flags.optimize, "scientific_trials": 0,
        "limits": {"cpu_count": 1, "nice": 15, "address_space_bytes": MEMORY_BYTES,
                   "cpu_soft_seconds": 8, "cpu_hard_seconds": 9,
                   "wall_seconds": WALL_SECONDS, "numeric_threads": 1,
                   "core_bytes": 0, "cleanup_seconds": 2},
        "timed_out": False, "exit_code": None,
    }
    original_paths = {name: (args.reference if name == "initial_gap_kernel.py" else ROOT / name)
                      for name in EXPECTED}
    original_paths["run_fixed_clock_score_gate.py"] = Path(__file__).resolve()
    snapshot = run_dir / "source_snapshot"
    process = None
    try:
        require(sys.platform == "linux" and sys.flags.optimize == 0, "Linux/no-O required")
        require(platform.python_version() == "3.12.16", "unadmitted Python version")
        raw = {name: path.read_bytes() for name, path in original_paths.items()}
        receipt["source_before"] = {name: identity(body) for name, body in raw.items()}
        for name, expected in EXPECTED.items():
            require(receipt["source_before"][name]["git_blob"] == expected,
                    name + " source identity mismatch")
        snapshot.mkdir()
        for name, body in raw.items():
            (snapshot / name).write_bytes(body)
        require(all(identity((snapshot / name).read_bytes()) == receipt["source_before"][name]
                    for name in raw), "snapshot mismatch")
        cpu = min(os.sched_getaffinity(0))
        environment = os.environ.copy()
        environment.update({key: "1" for key in THREAD_KEYS})
        command = [sys.executable, "-I", "-B", str(snapshot / "run_fixed_clock_score_gate.py"),
                   "--child", str(run_dir), str(cpu)]
        receipt["command"] = command
        receipt["chosen_cpu"] = cpu
        receipt["status"] = "running"
        write_json(run_dir / "launch.json", receipt)
        with (run_dir / "stdout.log").open("xb") as out, (run_dir / "stderr.log").open("xb") as err:
            process = subprocess.Popen(command, stdout=out, stderr=err, env=environment,
                                       start_new_session=True)
            try:
                process.wait(timeout=max(0.001, WALL_SECONDS - (time.monotonic() - began)))
            except subprocess.TimeoutExpired:
                receipt["timed_out"] = True
        close_owned_group(process, receipt, run_dir)
        receipt["exit_code"] = process.returncode
        require(process.returncode == 0 and not receipt["timed_out"], "child failed or timed out")
        require(receipt["process_group"]["gone"]
                and receipt["process_group"]["present_after_wait"] is False
                and "cleanup_error" not in receipt, "process group did not close cleanly")
        started = json.loads((run_dir / "started.json").read_bytes())
        require(started["cpu_affinity"] == [cpu] and started["nice"] == 15, "affinity/nice mismatch")
        require(started["cpu_limits"] == [8, 9], "CPU limit mismatch")
        require(started["address_space_limits"] == [MEMORY_BYTES, MEMORY_BYTES], "memory limit mismatch")
        require(started["core_limits"] == [0, 0], "core-dump limit mismatch")
        require(started["python_optimization"] == 0, "child optimization mismatch")
        require(all(started["thread_environment"][key] == "1" for key in THREAD_KEYS), "thread mismatch")
        result = json.loads((run_dir / "verification.json").read_bytes())
        require(result["schema"] == "hepta.fixed_clock_score_gate.v1"
                and result["status"] == "passed" and len(result["groups"]) == 4
                and [g["name"] for g in result["groups"]] == list(GROUP_NAMES),
                "result groups mismatch")
        first, second, third, fourth = result["groups"]
        require(first["profiles"] == 3 and first["orders"] == [32, 64]
                and [(r["mu"], r["order"]) for r in first["rows"]]
                == [(m, n) for m in (-0.5, 0.0, 0.5) for n in (32, 64)]
                and first["tail_bounds"]["is_quadrature_or_f64_error_bound"] is False,
                "normalization cohort mismatch")
        require(len(second["finite_differences"]) == 48 and second["mixed_shape"] == [3, 4]
                and second["mixed_hit_count"] == 4 and second["n0_bitwise_equal"] is True,
                "fixed-observation or broadcast cohort mismatch")
        require([r["kind"] for r in third["rows"]]
                == ["broadcast_vjp"] * 6 + ["next_gap_path"] * 4
                and [r["hit"] for r in third["rows"][6:]] == [True, True, False, False],
                "state path or VJP cohort mismatch")
        require(fourth["count"] == 21
                and [r["name"] for r in fourth["rows"]] == list(REJECTION_NAMES),
                "domain/boundary cohort mismatch")
        require(result["limits"] == {"integral_abs": 5e-11, "refinement_abs": 5e-12,
                                     "fd_scaled": 2e-8}, "numeric criteria changed")
        require(result["python"] == "3.12.16" and result["numpy"] == "2.3.5"
                and result["python_optimization"] == 0, "unadmitted runtime")
        require(all(result[name] == 0 for name in
                    ("random_draws", "sampler_calls", "model_calls", "training_steps")),
                "scope mismatch")
        require(result["source_before"] == result["source_after"], "verifier source changed")
        for name, filename in (("source", "fixed_clock_score.py"),
                               ("reference", "initial_gap_kernel.py"),
                               ("verifier", "verify_fixed_clock_score.py")):
            expected = {key: receipt["source_before"][filename][key]
                        for key in ("bytes", "sha256")}
            require(result["source_after"][name] == expected, "executed source mismatch")
        receipt["status"] = "passed"
    except Exception as error:
        receipt.update(status="failed", error_type=type(error).__name__, error=str(error))
    finally:
        try:
            if process is not None and "process_group" not in receipt:
                close_owned_group(process, receipt, run_dir)
        except Exception as error:
            receipt.update(status="failed", cleanup_error=str(error))
        try:
            receipt["source_after"] = {
                name: identity(path.read_bytes()) for name, path in original_paths.items()
            }
            require(receipt.get("source_before") == receipt["source_after"], "original source changed")
            receipt["snapshot_after"] = {
                name: identity((snapshot / name).read_bytes()) for name in original_paths
            }
            require(receipt["source_before"] == receipt["snapshot_after"], "snapshot source changed")
        except Exception as error:
            receipt.update(status="failed", identity_error=str(error))
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        receipt.update(
            child_user_seconds=usage.ru_utime - usage_before.ru_utime,
            child_system_seconds=usage.ru_stime - usage_before.ru_stime,
            child_max_rss_bytes=usage.ru_maxrss * 1024,
            wall_seconds=time.monotonic() - began,
            ended_utc=datetime.now(timezone.utc).isoformat(),
        )
        if receipt["wall_seconds"] > WALL_SECONDS or receipt["child_max_rss_bytes"] > MEMORY_BYTES:
            receipt.update(status="failed", resource_error="wall or RSS limit exceeded")
        receipt["outputs"] = {}
        try:
            for path in run_dir.iterdir():
                if path.is_file() and path.suffix != ".tmp":
                    receipt["outputs"][path.name] = identity(path.read_bytes())
        except Exception as error:
            receipt.update(status="failed", output_identity_error=str(error))
        write_json(run_dir / "execution_receipt.json", receipt)
        finished_wall = time.monotonic() - began
        if finished_wall > WALL_SECONDS:
            receipt.update(status="failed", wall_seconds=finished_wall,
                           resource_error="overall wall limit exceeded")
            write_json(run_dir / "execution_receipt.json", receipt)
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--child":
        child(Path(sys.argv[2]), int(sys.argv[3]))
    else:
        raise SystemExit(main())
