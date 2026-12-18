"""One source-bound, resource-limited run of the published full-law verifier."""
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
from datetime import datetime, timezone

ROOT = Path("/workspace/scratch/81f07e346b54/actor_recovery")
BASE = ROOT / "experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/first_passage_sensitivities"
HERE = BASE / "execution_v1"
REMOTE = Path("/workspace/scratch/81f07e346b54/full_law_remote_source_81f0.json")
PYTHON = "/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python"
COMMIT = "9c5125a4769754602437ec110ad15de7ce9c35b4"


def utc():
    return datetime.now(timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_new(name, data):
    with (HERE / name).open("x") as handle:
        json.dump(data, handle, indent=2, allow_nan=False)
        handle.write("\n")


def limit_child():
    resource.setrlimit(resource.RLIMIT_CPU, (1000, 1000))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))


def main():
    outer_start = time.perf_counter()
    with (HERE / "RUN_ONCE_CLAIM").open("x") as handle:
        handle.write(utc() + "\n")
    process, binding = None, []
    end = {"schema": "full-law-verification-execution-v1", "child_started": False, "fatal": None}
    try:
        published = json.loads(REMOTE.read_text())
        if published["commit"] != COMMIT or len(published["files"]) != 6:
            raise RuntimeError("Unexpected publication binding")
        for entry in published["files"]:
            local = (ROOT / entry["path"]).read_bytes()
            remote = entry["content"].encode("utf-8")
            row = {"path": entry["path"], "bytes": len(local), "local_sha256": digest(local), "remote_sha256": digest(remote), "byte_equal": local == remote}
            binding.append(row)
            if local != remote:
                raise RuntimeError("Published byte mismatch: " + entry["path"])
        write_new("SOURCE_BINDING.json", {"published_commit": COMMIT, "verified_utc": utc(), "files": binding})
        versions = {name: importlib.metadata.version(name) for name in ("numpy", "scipy", "mpmath")}
        if platform.python_version() != "3.12.16" or versions != {"numpy": "2.3.5", "scipy": "1.17.0", "mpmath": "1.3.0"}:
            raise RuntimeError("Pinned runtime version changed")
        if (BASE / "results_v1").exists():
            raise RuntimeError("Science output already exists")
        env_overrides = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
        child_env = os.environ.copy()
        child_env.update(env_overrides)
        command = [PYTHON, str(BASE / "verify.py"), "--source-commit", COMMIT, "--out", str(BASE / "results_v1")]
        start = {"started_utc": utc(), "command_argv": command, "cwd": str(BASE), "environment_overrides": env_overrides, "python": platform.python_version(), "packages": versions, "limits": {"outer_wall_seconds": 1200, "child_cpu_seconds": 1000, "child_address_space_bytes": 1073741824}, "wrapper_sha256": digest(Path(__file__).read_bytes()), "source_binding_sha256": digest((HERE / "SOURCE_BINDING.json").read_bytes())}
        write_new("START.json", start)
        REMOTE.unlink()
        with (HERE / "STDOUT.raw.txt").open("xb") as stdout, (HERE / "STDERR.raw.txt").open("xb") as stderr:
            process = subprocess.Popen(command, cwd=BASE, env=child_env, stdout=stdout, stderr=stderr, preexec_fn=limit_child, start_new_session=True)
            end.update(child_started=True, child_pid=process.pid)
            print(json.dumps({"child_started": True, "pid": process.pid, "started_utc": start["started_utc"]}), flush=True)
            try:
                process.wait(timeout=max(0.001, 1200 - (time.perf_counter() - outer_start)))
            except subprocess.TimeoutExpired:
                end["outer_wall_timeout"] = True
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        end["child_exit_code"] = process.returncode
    except BaseException as exc:
        end["fatal"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        if process is not None:
            end["child_exit_code"] = process.returncode
    finally:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        end.update(completed_utc=utc(), outer_wall_seconds=time.perf_counter() - outer_start, children_user_cpu_seconds=usage.ru_utime, children_system_cpu_seconds=usage.ru_stime, child_peak_rss_kib=usage.ru_maxrss)
        end["final_source_checks"] = [{"path": row["path"], "unchanged": digest((ROOT / row["path"]).read_bytes()) == row["local_sha256"]} for row in binding]
        end["artifacts"] = []
        for folder in (HERE, BASE / "results_v1"):
            if folder.exists():
                for path in sorted(folder.iterdir()):
                    if path.is_file():
                        data = path.read_bytes()
                        end["artifacts"].append({"path": str(path.relative_to(BASE)), "bytes": len(data), "sha256": digest(data)})
        success = end.get("child_exit_code") == 0 and end["fatal"] is None and all(row["unchanged"] for row in end["final_source_checks"])
        end["wrapper_exit_code"] = 0 if success else 1
        write_new("END.json", end)
        print(json.dumps(end, allow_nan=False), flush=True)
    return end["wrapper_exit_code"]


if __name__ == "__main__":
    sys.exit(main())
