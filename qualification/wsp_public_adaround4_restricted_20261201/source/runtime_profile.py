"""DRAFT image-bound observed profile; no imports of numerical packages here."""
import hashlib
import importlib
import importlib.metadata
import os
from pathlib import Path
import platform
import resource
import sys

IMAGE = "gcr.io/kaggle-gpu-images/python@sha256:de153e6d303881930c51286216393d56f56b26458d0661350305a1e8144eea01"
MODULES = ("torch.optim.adam", "torch.optim.optimizer", "torch.nn.functional",
           "torch.random", "torch.cuda.random", "numpy.random._generator",
           "numpy._core._multiarray_umath")


def sources():
    result = {}
    for name in MODULES:
        module = importlib.import_module(name)
        path = Path(module.__file__)
        raw = path.read_bytes()
        result[name] = {"path": str(path), "bytes": len(raw),
                        "sha256": hashlib.sha256(raw).hexdigest()}
    return result


def observe(torch, np):
    cuda = {"available": bool(torch.cuda.is_available())}
    if cuda["available"]:
        cuda.update({"device_count": torch.cuda.device_count(),
                     "name": torch.cuda.get_device_name(0),
                     "capability": list(torch.cuda.get_device_capability(0)),
                     "total_memory": torch.cuda.get_device_properties(0).total_memory,
                     "allocated": torch.cuda.memory_allocated(0),
                     "reserved": torch.cuda.memory_reserved(0),
                     "peak_allocated": torch.cuda.max_memory_allocated(0),
                     "peak_reserved": torch.cuda.max_memory_reserved(0)})
    return {"python": platform.python_version(), "executable": sys.executable,
            "python_elf": {"bytes": Path(sys.executable).stat().st_size,
                           "sha256": hashlib.sha256(Path(sys.executable).read_bytes()).hexdigest()},
            "package_metadata": {n: importlib.metadata.version(n) for n in ("torch", "numpy")},
            "loaded_versions": {"torch": str(torch.__version__), "numpy": str(np.__version__)},
            "byteorder": sys.byteorder, "cuda": cuda, "torch_cuda_build": torch.version.cuda,
            "cudnn_version": torch.backends.cudnn.version(),
            "default_dtype": str(torch.get_default_dtype()),
            "autocast_cuda": bool(torch.is_autocast_enabled("cuda")),
            "autocast_cpu": bool(torch.is_autocast_enabled("cpu")),
            "matmul_precision": torch.get_float32_matmul_precision(),
            "matmul_tf32": bool(torch.backends.cuda.matmul.allow_tf32),
            "cudnn_tf32": bool(torch.backends.cudnn.allow_tf32),
            "cudnn_benchmark": bool(torch.backends.cudnn.benchmark),
            "cudnn_deterministic": bool(torch.backends.cudnn.deterministic),
            "deterministic_algorithms": bool(torch.are_deterministic_algorithms_enabled()),
            "threads": torch.get_num_threads(), "interop_threads": torch.get_num_interop_threads(),
            "affinity": sorted(os.sched_getaffinity(0)),
            "rlimits": {"CPU": list(resource.getrlimit(resource.RLIMIT_CPU)),
                        "AS": list(resource.getrlimit(resource.RLIMIT_AS)),
                        "FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE))},
            "implementation_files": sources(),
            "image_scope": "intended formal-request image; not self-attested by this process",
            "author_runtime_parity": False, "all_transitive_libraries_pinned": False}


def configure_and_admit(torch, np, sink):
    before = observe(torch, np)
    sink("RUNTIME_BEFORE_CONFIGURATION", before)
    if (before["python"] != "3.13.16" or before["byteorder"] != "little" or
        before["loaded_versions"]["torch"] != "2.11.0+cu130" or
        before["package_metadata"] != before["loaded_versions"] or
        str(np.__version__).split(".")[0] != "2" or
        before["default_dtype"] != "torch.float32" or before["autocast_cuda"] or before["autocast_cpu"] or
        not before["cuda"]["available"] or before["cuda"].get("device_count") != 1 or
        before["cuda"].get("name") != "Tesla T4" or before["cuda"].get("capability") != [7,5]):
        raise ValueError("predeclared single image/API/device admission; no fallback")
    # A fixed new profile, not a claim to reproduce the author's unpublished
    # numerical environment. Default Adam arguments remain entirely unchanged.
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.set_float32_matmul_precision("highest")
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = False
    torch.use_deterministic_algorithms(False)
    after = observe(torch, np)
    sink("RUNTIME_ADMITTED_PROFILE", after)
    if (after["threads"] != 1 or after["interop_threads"] != 1 or
        after["matmul_precision"] != "highest" or after["matmul_tf32"] or after["cudnn_tf32"] or
        after["cudnn_benchmark"] or after["cudnn_deterministic"] or after["deterministic_algorithms"] or
        after["implementation_files"] != before["implementation_files"]):
        raise ValueError("fixed runtime flags and unchanged observed implementation files")
    return after


def finish(torch, np, before, sink):
    torch.cuda.synchronize(0)
    after = observe(torch, np)
    sink("RUNTIME_AFTER", after)
    for key in ("python", "python_elf", "package_metadata", "loaded_versions", "byteorder",
                "torch_cuda_build", "cudnn_version", "default_dtype", "autocast_cuda", "autocast_cpu",
                "matmul_precision", "matmul_tf32", "cudnn_tf32", "cudnn_benchmark",
                "cudnn_deterministic", "deterministic_algorithms", "threads", "interop_threads",
                "affinity", "rlimits", "implementation_files"):
        if after[key] != before[key]:
            raise ValueError("runtime changed: " + key)
    for key in ("available", "device_count", "name", "capability", "total_memory"):
        if after["cuda"][key] != before["cuda"][key]:
            raise ValueError("device changed: " + key)
    return after
