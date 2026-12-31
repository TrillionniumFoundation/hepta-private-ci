"""Apply the explicit ROG contract, then execute the unchanged frozen entry."""
import argparse
import hashlib
import os
from pathlib import Path
import resource
import runpy
import signal
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rog_runtime_common import cgroup_observation, proc_identity, read_regular
from rog_runtime_common import require, require_cgroup, unique_json, write_json_new


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--run-sha256", required=True)
    parser.add_argument("--outer-started-ns", required=True, type=int)
    args = parser.parse_args()
    started = args.outer_started_ns
    require(0 <= time.monotonic_ns() - started < 600_000_000_000,
            "same-clock outer deadline exhausted before entry")
    require(os.getpid() == os.getpgrp() == os.getsid(0), "new owned session leader required")

    def expire(_signum, _frame):
        os.killpg(os.getpgrp(), signal.SIGKILL)
    signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, max(0.000001,
                       (started + 600_000_000_000 - time.monotonic_ns()) / 1e9))
    raw, _ = read_regular(args.run, 128 << 10)
    require(hashlib.sha256(raw).hexdigest() == args.run_sha256, "approved RUN digest differs")
    run = unique_json(raw)
    require(run["schema"] == "hepta.quadratic.rog-frozen-attempt.v1"
            and run["run_admitted"] is True and run["mode"] == "science"
            and run["full_attempts"] == 1, "explicit one-attempt science admission required")
    require(Path(sys.executable) == Path(run["interpreter"]["path"])
            and Path(sys.prefix) == Path(run["environment"]["venv"]), "actual venv differs")
    _, interpreter = read_regular(Path(sys.executable), 16 << 20,
                                   expected=run["interpreter"], retain=False)
    before = cgroup_observation()
    require_cgroup(before, 16 << 30)
    selected = run["resources"]["affinity"]
    require(selected == [0, 1] and set(selected) <= set(before["affinity"]),
            "two admitted available logical CPUs required")
    os.sched_setaffinity(0, selected)
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    bounds = {"CPU": (resource.RLIMIT_CPU, (550, 560)),
              "AS": (resource.RLIMIT_AS, (16 << 30, 16 << 30)),
              "FSIZE": (resource.RLIMIT_FSIZE, (4 << 20, 4 << 20)),
              "NOFILE": (resource.RLIMIT_NOFILE, (64, 64)),
              "CORE": (resource.RLIMIT_CORE, (0, 0))}
    for kind, wanted in bounds.values():
        resource.setrlimit(kind, wanted)
        require(resource.getrlimit(kind) == wanted, "scientific RLIMIT differs")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS",
                 "RAYON_NUM_THREADS"):
        os.environ[name] = "2"
    for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "PYTHONDONTWRITEBYTECODE"):
        os.environ[name] = "1"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["HEPTA_PRIVATE_INPUT_ROOT"] = run["input_root"]
    os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"] = str(Path(run["output_root"]) / "hepta-input-attestation.json")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    resources = {"schema": "hepta.quadratic.rog-process-resources.v1",
                 "execution_object": run["execution_object"], "run_sha256": args.run_sha256,
                 "provider": "hepta-runtime/operator-rog", "colab_receipt": False,
                 "outer_started_monotonic_ns": started, "observed_monotonic_ns": time.monotonic_ns(),
                 "process": proc_identity(os.getpid(), boot), "interpreter": interpreter,
                 "python_executable": sys.executable, "python": sys.version,
                 "actual_rlimits": {name: list(resource.getrlimit(kind))
                                    for name, (kind, _) in bounds.items()},
                 "actual_h_envelope": cgroup_observation(), "selected_affinity": selected,
                 "scientific_source_imports_before_limits": False,
                 "rlimit_scope": "per process inherited; no aggregate CPU-time claim"}
    require_cgroup(resources["actual_h_envelope"], 16 << 30)
    write_json_new(Path(run["output_root"]) / "hepta-process-resources.json", resources)
    entry = Path(run["staging_root"]) / "cloud_entry.py"
    read_regular(entry, 128 << 10, expected=run["sources"]["cloud_entry.py"])
    require(time.monotonic_ns() < started + 600_000_000_000,
            "outer deadline before frozen entry")
    sys.argv = [str(entry)]
    runpy.run_path(str(entry), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
