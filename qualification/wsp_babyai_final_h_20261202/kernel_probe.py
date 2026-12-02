"""One source-pinned cgroup metadata probe; no model, weights or worlds are imported."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

START_WALL, START_CPU = time.monotonic(), time.process_time()

def require(value, message):
    if not value:
        raise RuntimeError(message)

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    require(path.read_bytes() == raw, "probe output readback")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--preparation-freeze-sha256", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    here = Path(__file__).resolve().parent
    raw = (here / "PREPARATION_FREEZE.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.preparation_freeze_sha256, "frozen preparation source")
    freeze = json.loads(raw)
    require(freeze["zero_model_preflight_authorized"] is True and freeze["final_execution_authorized"] is False
            and freeze["git_readback_all_sources_equal"] is True, "metadata-only frozen scope")
    captured = {}
    for name in ("kernel_probe.py", "kernel_binding.py"):
        b = (here / name).read_bytes()
        require({"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} == freeze["files"][name],
                "probe source pin")
        captured[name] = b
    require(sys.flags.isolated == 1 and sys.dont_write_bytecode and sys.pycache_prefix == "/dev/null",
            "isolated official interpreter invocation")
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("frozen_kernel_probe", loader=None))
    module.__file__ = str(here / "kernel_binding.py")
    exec(compile(captured["kernel_binding.py"], module.__file__, "exec"), module.__dict__)
    out = Path(args.output)
    out.mkdir()
    try:
        env = {key: os.environ[key] for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "PYGAME_HIDE_SUPPORT_PROMPT", "SDL_VIDEODRIVER")}
        expected = {"executable": sys.executable, "cpu_quota_percent": 100, "memory_max_bytes": 8589934592,
                    "timeout_seconds": 120, "env": env, "execution_mode": "operator", "platform": "linux"}
        before = module.capture(expected, sys.orig_argv[1:], "driver_before_science")
        save(out / "BEFORE.json", before)
        after = module.capture(expected, sys.orig_argv[1:], "driver_after_science")
        save(out / "AFTER.json", after)
        module.same_binding(before, after)
        require(before["captured_before_first_model_or_world"] is True
                and after["captured_before_first_model_or_world"] is False, "pre/post flags")
        save(out / "RESULT.json", {"status": "passed", "scope": "metadata-only probe of the four-phase helper API",
             "no_scientific_worker_or_world_in_this_probe": True, "source_freeze_sha256": args.preparation_freeze_sha256,
             "original_job_id": before["job_id"], "original_request_digest": before["request_digest"],
             "original_launch_nonce": before["launch_nonce"], "actual_CPU_quota": before["cpu_quota"],
             "actual_memory_max_bytes": before["memory_max_bytes"], "actual_cgroup_path": before["cgroup_path"],
             "CPU_seconds": time.process_time() - START_CPU, "wall_seconds": time.monotonic() - START_WALL,
             "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
             "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0,
             "new_cloud_allocations": 0, "automatic_retry": False})
        print(json.dumps({"status": "passed", "new_model_forwards": 0, "new_worlds": 0}), flush=True)
    except BaseException as exc:
        save(out / "FAILURE.json", {"status": "failed", "type": type(exc).__name__, "message": str(exc),
             "CPU_seconds": time.process_time() - START_CPU, "wall_seconds": time.monotonic() - START_WALL,
             "new_model_forwards": 0, "new_optimizer_steps": 0, "new_worlds": 0, "automatic_retry": False})
        raise

if __name__ == "__main__":
    main()
