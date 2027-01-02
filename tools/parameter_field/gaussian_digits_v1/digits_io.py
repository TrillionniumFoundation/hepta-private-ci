"""Pinned artifacts, bounded stage accounting, and selected-row label access."""
import gzip
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time

PROTOCOL_SHA256 = "991d2f5535951f6c6eee5bdd48fcf567c57751b0ebeaa25b7968b93b79e217e4"
RUNNER_FILES = ("digits_runner.py", "digits_io.py", "digits_models.py",
                "digits_train.py", "digits_evaluate.py")
RESULT_ROOT = Path("/tmp/pft_continuation_05110_results")


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": sha256(raw)}


def read_json(path):
    return json.loads(Path(path).read_bytes())


def write_bytes(path, raw):
    with Path(path).open("xb") as handle:
        handle.write(raw)
    return {"bytes": len(raw), "sha256": sha256(raw)}


def write_json(path, obj):
    return write_bytes(path, (json.dumps(obj, sort_keys=True, indent=2,
                                       allow_nan=False) + "\n").encode())


def require_identity(path, expected):
    actual = identity(path)
    if actual != {key: expected[key] for key in ("bytes", "sha256")}:
        raise ValueError(f"artifact identity differs: {Path(path).name}")
    return actual


def checked_run_path(path):
    result = Path(path).resolve()
    if result == RESULT_ROOT or not result.is_relative_to(RESULT_ROOT):
        raise ValueError(f"results must use a child directory of {RESULT_ROOT}")
    return result


def source_file():
    package = importlib.util.find_spec("sklearn")
    if package is None or package.origin is None:
        raise RuntimeError("scikit-learn installation is unavailable")
    return Path(package.origin).parent / "datasets" / "data" / "digits.csv.gz"


def versions():
    result = {"python": platform.python_version()}
    for package in ("numpy", "scipy", "scikit-learn", "joblib", "threadpoolctl"):
        result[package] = importlib.metadata.version(package)
    return result


def verify_versions(protocol):
    actual = versions()
    if actual != protocol["execution"]["expected_versions"]:
        raise ValueError(f"package profile differs: {actual}")
    return actual


def load_field_module(path):
    name = "pft_frozen_gaussian_decoupling_field"
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError("cannot load pinned field source")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def verify_prepared(run):
    run = checked_run_path(run)
    prepared = read_json(run / "PREPARED.json")
    for relative, expected in prepared["files"].items():
        path = (run / relative).resolve()
        if not path.is_relative_to(run):
            raise ValueError("prepared artifact escapes its run directory")
        require_identity(path, expected)
    here = Path(__file__).resolve().parent
    for name in RUNNER_FILES:
        require_identity(here / name, prepared["files"]["sources/" + name])
    if identity(run / "protocol.json")["sha256"] != PROTOCOL_SHA256:
        raise ValueError("protocol is not the preregistered version")
    protocol = read_json(run / "protocol.json")
    verify_versions(protocol)
    split = read_json(run / "split.json")
    if identity(run / "split.json")["sha256"] != protocol["dataset"]["split_manifest_sha256"]:
        raise ValueError("split is not protocol-pinned")
    rows = split["row_ids"]
    if {part: len(ids) for part, ids in rows.items()} != protocol["dataset"]["split_counts"]:
        raise ValueError("split counts differ")
    if sorted(sum(rows.values(), [])) != list(range(protocol["dataset"]["rows"])):
        raise ValueError("split coverage differs")
    return prepared, protocol, split


def parse_selected_rows(run, protocol, row_ids):
    """Decode labels only on requested rows; other source rows remain bytes."""
    import numpy as np
    raw = (run / "digits_source.csv.gz").read_bytes()
    dataset = protocol["dataset"]
    if len(raw) != dataset["bytes"] or sha256(raw) != dataset["sha256"]:
        raise ValueError("dataset identity differs")
    lines = gzip.decompress(raw).splitlines()
    if len(lines) != dataset["rows"] or len(set(row_ids)) != len(row_ids):
        raise ValueError("unexpected row count or duplicate requested row")
    pixels, labels = [], []
    for row_id in row_ids:
        parts = lines[row_id].decode("ascii").split(",")
        if len(parts) != 65:
            raise ValueError("unexpected selected-row schema")
        image = [float(value) for value in parts[:64]]
        target = float(parts[64])
        if any(v != int(v) or not 0 <= v <= 16 for v in image):
            raise ValueError("unexpected selected image")
        if target != int(target) or int(target) not in dataset["classes"]:
            raise ValueError("unexpected selected label")
        pixels.append(image)
        labels.append(int(target))
    return (np.asarray(pixels, dtype=np.float64), np.asarray(labels, dtype=np.int64),
            {"selected_rows": len(row_ids), "labels_parsed": len(row_ids)})


class Timer:
    def __init__(self):
        self.wall = time.perf_counter()
        self.cpu = time.process_time()

    def elapsed(self):
        return {"wall_seconds": time.perf_counter() - self.wall,
                "process_cpu_seconds": time.process_time() - self.cpu}


def measured(function):
    timer = Timer()
    result = function()
    return result, timer.elapsed()


class Budget:
    """One subprocess stage; RSS is checked after bounded operations, not capped."""
    def __init__(self, protocol):
        self.timer = Timer()
        self.limits = protocol["execution"]
        self.old_alarm = signal.signal(signal.SIGALRM, self.exceeded)
        self.old_cpu_signal = signal.signal(signal.SIGXCPU, self.exceeded)
        signal.setitimer(signal.ITIMER_REAL, self.limits["wall_budget_seconds"])
        self.old_cpu_limit = resource.getrlimit(resource.RLIMIT_CPU)
        soft = math.ceil(time.process_time() + self.limits["cpu_budget_seconds"])
        old_hard = self.old_cpu_limit[1]
        if old_hard != resource.RLIM_INFINITY:
            soft = min(soft, old_hard)
        resource.setrlimit(resource.RLIMIT_CPU, (soft, old_hard))
        self.cpu_soft_limit = soft

    @staticmethod
    def exceeded(signum, frame):
        raise TimeoutError(f"stage resource signal {signum}")

    def check(self):
        costs = self.timer.elapsed()
        if costs["wall_seconds"] > self.limits["wall_budget_seconds"]:
            raise TimeoutError("stage wall budget exceeded")
        if costs["process_cpu_seconds"] > self.limits["cpu_budget_seconds"]:
            raise TimeoutError("stage CPU budget exceeded")
        if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024 > self.limits["peak_memory_budget_bytes"]:
            raise MemoryError("observed peak RSS exceeds protocol budget")

    def snapshot(self):
        return {**self.timer.elapsed(),
                "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                "enforcement": {"wall": "SIGALRM plus post-operation checks; native calls may defer Python signals",
                    "cpu": "RLIMIT_CPU soft signal plus post-operation process-CPU checks",
                    "cpu_soft_limit_process_seconds": self.cpu_soft_limit,
                    "memory": "post-operation ru_maxrss check; no OS RSS cap"},
                "scope": "stage entry through snapshot, includes nested costs; final receipt write/exit excluded"}

    def close(self):
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self.old_alarm)
        signal.signal(signal.SIGXCPU, self.old_cpu_signal)
        resource.setrlimit(resource.RLIMIT_CPU, self.old_cpu_limit)


def observed_environment():
    from threadpoolctl import threadpool_info
    pools = threadpool_info()
    if any(pool.get("num_threads") != 1 for pool in pools):
        raise RuntimeError("native numerical pool is not single-threaded")
    cgroup = {}
    for name in ("cpu.max", "memory.max"):
        path = Path("/sys/fs/cgroup") / name
        cgroup[name] = path.read_text().strip() if path.exists() else None
    return {"versions": versions(), "platform": platform.platform(),
            "native_threadpools": pools, "cgroup_limits": cgroup,
            "cpu_affinity_count": len(os.sched_getaffinity(0)),
            "thread_env": {k: os.environ.get(k) for k in (
                "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")},
            "gpu_used": False, "provider_money_cost": None, "physical_network_bytes": None}
