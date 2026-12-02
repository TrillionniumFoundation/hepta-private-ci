"""Zero-model inventory of the existing FC_ONLY CPU environment; no downloads or worlds."""
import ctypes
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

START_CPU, START_WALL = time.process_time(), time.monotonic()
import argparse
parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True)
args = parser.parse_args()
OUT = Path(args.output).resolve()
OUT.mkdir()
def dump(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with (OUT / name).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    assert (OUT / name).read_bytes() == raw
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def file_record(path):
    path = Path(path)
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return {"path": str(path), "resolved_path": str(path.resolve()),
            "bytes": path.stat().st_size, "sha256": h.hexdigest()}
try:
    assert sys.flags.isolated == 1 and sys.dont_write_bytecode
    assert sys.pycache_prefix == "/dev/null"
    expected_python = "/home/qian-qi/.local/share/hepta-kaggle/workloads/wsp3fa-rule-data-cost-h-v1/venv/bin/python"
    assert sys.executable == expected_python
    env_keys = ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"]
    assert all(os.environ.get(k) == "1" for k in env_keys)
    import numpy as np
    import numpy._core._multiarray_umath as numpy_core
    import torch
    import gymnasium
    import minigrid
    import threadpoolctl
    threadpoolctl.threadpool_limits(1)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.mkldnn.enabled = False
    torch._C._set_cpu_allow_fp16_reduced_precision_reduction(False)
    rounding = ctypes.CDLL(None).fegetround
    rounding.restype = ctypes.c_int
    assert rounding() == 0
    pools = threadpoolctl.threadpool_info()
    assert all(p["num_threads"] == 1 for p in pools)
    cpu = {}
    for line in Path("/proc/cpuinfo").read_text().split("\n\n", 1)[0].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            if k.strip() in ("model name", "vendor_id", "cpu family", "model", "stepping", "flags"):
                cpu[k.strip()] = v.strip()
    native_paths = {Path(sys.executable).resolve()}
    sources = {}
    for name, module in [("numpy", np), ("torch", torch), ("gymnasium", gymnasium), ("minigrid", minigrid), ("threadpoolctl", threadpoolctl)]:
        module_path = Path(module.__file__).resolve()
        sources[name] = file_record(module_path)
        if module_path.name == "__init__.py":
            for p in module_path.parent.rglob("*"):
                if p.is_file() and (p.suffix == ".so" or ".so." in p.name):
                    native_paths.add(p.resolve())
    site = Path(np.__file__).resolve().parent.parent
    for dirname in ("numpy.libs", "pygame", "pygame.libs"):
        root = site / dirname
        if root.is_dir():
            for p in root.rglob("*"):
                if p.is_file() and (p.suffix == ".so" or ".so." in p.name):
                    native_paths.add(p.resolve())
    mapped_paths = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts = line.split(None, 5)
        if len(parts) == 6 and parts[5].startswith("/") and not parts[5].endswith(" (deleted)"):
            p = Path(parts[5])
            if p.is_file():
                with p.open("rb") as f:
                    if f.read(4) == b"\x7fELF":
                        mapped_paths.add(p.resolve())
                        native_paths.add(p.resolve())
    full_native = [file_record(p) for p in sorted(native_paths)]
    native_receipt = dump("NATIVE_FILES.json", {"schema": "hepta.runtime.native_files.v1",
        "scope": "All installed NumPy/Torch/Gymnasium/Minigrid/Pygame package shared objects plus NumPy/Pygame bundled libraries and all currently mapped ELF objects after imports/configuration, including the actual Python executable.",
        "files": full_native, "mapped_elf_paths": [str(p) for p in sorted(mapped_paths)],
        "total_bytes_hashed": sum(x["bytes"] for x in full_native)})
    paths = {"python": Path(sys.executable), "numpy_module": Path(np.__file__),
             "numpy_core": Path(numpy_core.__file__), "torch_C": Path(torch._C.__file__),
             "libtorch_cpu": Path(torch.__file__).parent / "lib/libtorch_cpu.so"}
    for i, pool in enumerate(pools):
        paths["pool_%d_%s" % (i, pool["prefix"])] = Path(pool["filepath"])
    named = {name: {k: v for k, v in file_record(p).items() if k in ("bytes", "sha256")} for name, p in paths.items()}
    distribution_records = {}
    for name in ("numpy", "torch", "gymnasium", "minigrid", "pygame", "pygame-ce", "threadpoolctl", "cloudpickle", "farama-notifications", "typing-extensions"):
        try:
            d = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            distribution_records[name] = {"installed": False}
            continue
        records = []
        for member in d.files or ():
            if member.name in ("METADATA", "RECORD", "WHEEL"):
                records.append(file_record(d.locate_file(member)))
        distribution_records[name] = {"version": d.version, "metadata_files": records}
    runtime = {"schema": "hepta.babyai.h_cpu_runtime_inventory.v1",
        "inventory_source": file_record(__file__),
        "executable": sys.executable, "executable_resolved": str(Path(sys.executable).resolve()),
        "prefix": sys.prefix, "base_prefix": sys.base_prefix,
        "python": sys.version, "python_major_minor": list(sys.version_info[:2]),
        "numpy": np.__version__, "torch": torch.__version__,
        "torch_git": torch.version.git_version,
        "gymnasium": gymnasium.__version__, "minigrid": minigrid.__version__,
        "threadpoolctl": threadpoolctl.__version__,
        "torch_threads": torch.get_num_threads(), "torch_interop_threads": torch.get_num_interop_threads(),
        "blas_threads": 1, "mkldnn": torch.backends.mkldnn.enabled,
        "deterministic_algorithms": torch.are_deterministic_algorithms_enabled(),
        "CPU_fp16_reduced_precision_reduction": torch._C._get_cpu_allow_fp16_reduced_precision_reduction(),
        "rounding_mode": rounding(), "CPU_capability": torch.backends.cpu.get_cpu_capability(),
        "torch_config": torch.__config__.show(), "platform_system": platform.system(),
        "platform_release": platform.release(), "machine": platform.machine(), "cpu": cpu,
        "thread_environment": {k: os.environ[k] for k in env_keys},
        "threadpools": [{k: v for k, v in pool.items() if k != "filepath"} for pool in pools],
        "native_files": named, "named_native_paths": {k: str(v) for k, v in paths.items()},
        "all_native_files_manifest": native_receipt,
        "package_sources": sources, "distribution_metadata": distribution_records,
        "new_model_constructors": 0, "new_model_forwards": 0,
        "new_optimizer_steps": 0, "new_worlds": 0, "new_final_worlds": 0,
        "downloads": 0, "installs": 0,
        "cost": {"CPU_seconds": time.process_time()-START_CPU,
                 "wall_seconds": time.monotonic()-START_WALL,
                 "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                 "startup_cost_scope": "Python startup and standard-library imports preceding START excluded; no scientific work excluded."}}
    receipt = dump("RUNTIME_IDENTITY.json", runtime)
    print(json.dumps({"status": "zero_model_inventory_complete", "runtime": receipt,
        "native_files": native_receipt, "native_count": len(full_native),
        "cost": runtime["cost"]}, sort_keys=True))
except BaseException as exc:
    dump("FAILURE.json", {"exception_type": type(exc).__name__, "exception": str(exc),
         "CPU_seconds": time.process_time()-START_CPU, "wall_seconds": time.monotonic()-START_WALL,
         "new_model_forwards": 0, "new_worlds": 0, "new_optimizer_steps": 0})
    raise
