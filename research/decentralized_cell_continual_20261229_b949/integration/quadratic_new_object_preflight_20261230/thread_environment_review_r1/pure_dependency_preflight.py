"""One bounded dependency/thread observation; no model, input, fit or inference."""
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback


def main():
    started = time.monotonic()
    out = {
        "schema": "hepta.quadratic.existing-environment-thread-preflight.v1",
        "status": "in_progress",
        "model_forward_calls": 0,
        "fit_calls": 0,
        "checkpoint_or_corpus_reads": 0,
        "dependency_installation": False,
        "profile_mutation": False,
        "numerical_packages_imported": [],
        "scientific_admission": False,
        "python": sys.version,
        "executable": sys.executable,
        "prefix": sys.prefix,
        "source_sha256": sys.argv[1],
    }
    try:
        if sys.platform != "linux":
            raise RuntimeError("Linux resource observation required")
        original = sorted(os.sched_getaffinity(0))
        if len(original) < 2:
            raise RuntimeError("existing host affinity has fewer than two CPUs")
        chosen = original[:2]
        os.sched_setaffinity(0, chosen)
        if sorted(os.sched_getaffinity(0)) != chosen:
            raise RuntimeError("actual two-CPU affinity differs")
        limits = {"CPU": (550, 560), "AS": (16 << 30, 16 << 30),
                  "FSIZE": (4 << 20, 4 << 20), "NOFILE": (64, 64), "CORE": (0, 0)}
        for name, (soft, hard) in limits.items():
            kind = getattr(resource, "RLIMIT_" + name)
            old_soft, old_hard = resource.getrlimit(kind)
            if old_hard != resource.RLIM_INFINITY:
                hard = min(hard, old_hard)
            if old_soft != resource.RLIM_INFINITY:
                soft = min(soft, old_soft)
            resource.setrlimit(kind, (min(soft, hard), hard))
        if os.nice(0) < 15:
            os.nice(15 - os.nice(0))
        cgroup_row = next(row for row in Path("/proc/self/cgroup").read_text().splitlines()
                          if row.startswith("0::/"))
        cgroup = Path("/sys/fs/cgroup") / cgroup_row.split("::", 1)[1].lstrip("/")
        cpu = (cgroup / "cpu.max").read_text().strip()
        memory = (cgroup / "memory.max").read_text().strip()
        quota, period = cpu.split()
        if quota == "max" or int(period) <= 0 or int(quota) != 2 * int(period):
            raise RuntimeError("actual existing H CPUQuota is not 200 percent")
        if memory != str(1 << 30):
            raise RuntimeError("actual existing H MemoryMax differs")
        out["resources"] = {
            "inherited_affinity": original, "selected_affinity": chosen,
            "rlimits": {name: list(resource.getrlimit(getattr(resource, "RLIMIT_" + name)))
                        for name in limits},
            "nice": os.nice(0), "cgroup": str(cgroup), "cpu_max": cpu,
            "memory_max": memory, "outer_preflight_wall_seconds": 45,
            "rlimit_scope": "this process; no aggregate CPU-time limit claimed",
            "cgroup_scope": "observed existing H job CPUQuota/MemoryMax, not a Colab profile",
        }
        out["resource_observation_passed"] = True
        names = ("numpy", "torch", "threadpoolctl")
        specs = {name: importlib.util.find_spec(name) for name in names}
        out["module_paths"] = {name: None if spec is None else spec.origin
                               for name, spec in specs.items()}
        out["distribution_versions"] = {}
        for name in names:
            try:
                out["distribution_versions"][name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                out["distribution_versions"][name] = None
        missing = [name for name, spec in specs.items() if spec is None]
        if missing:
            out["missing_modules"] = missing
            raise RuntimeError("required module absent before numerical package imports")
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            os.environ[name] = "2"
        import numpy
        out["numerical_packages_imported"].append("numpy")
        import torch
        out["numerical_packages_imported"].append("torch")
        from threadpoolctl import threadpool_info
        out["numerical_packages_imported"].append("threadpoolctl")
        torch.set_num_threads(2)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        torch.set_grad_enabled(False)
        pools = threadpool_info()
        if len(pools) > 16:
            raise RuntimeError("threadpool observation count bound exceeded")
        out["threadpools"] = pools
        out["imported_versions"] = {"numpy": numpy.__version__, "torch": torch.__version__}
        out["torch_threads"] = torch.get_num_threads()
        out["torch_interop_threads"] = torch.get_num_interop_threads()
        blas = [row for row in pools if row.get("user_api") == "blas"]
        if not blas or any(row.get("num_threads") != 2 for row in blas):
            raise RuntimeError("actual BLAS thread count is not two")
        if torch.get_num_threads() != 2 or torch.get_num_interop_threads() != 1:
            raise RuntimeError("actual Torch thread configuration differs")
        if torch.get_default_dtype() != torch.float32:
            raise RuntimeError("default Torch dtype differs")
        if sorted(os.sched_getaffinity(0)) != chosen:
            raise RuntimeError("affinity changed during imports")
        out["status"] = "DEPENDENCY_THREAD_OBSERVATION_PASSED_NOT_SCIENTIFIC_ADMISSION"
    except Exception as error:
        out.update(status="PREFLIGHT_REJECTED_NOT_SCIENTIFIC_EXECUTION",
                   error_type=type(error).__name__, error=str(error),
                   traceback=traceback.format_exc()[-4096:])
    out["elapsed_seconds"] = time.monotonic() - started
    use = resource.getrusage(resource.RUSAGE_SELF)
    out["cost"] = {"cpu_user_seconds": use.ru_utime, "cpu_system_seconds": use.ru_stime,
                   "peak_rss_bytes": use.ru_maxrss * 1024}
    print(json.dumps(out, sort_keys=True, allow_nan=False))
    return 0 if out["status"].startswith("DEPENDENCY_THREAD_OBSERVATION_PASSED") else 2


if __name__ == "__main__":
    raise SystemExit(main())
