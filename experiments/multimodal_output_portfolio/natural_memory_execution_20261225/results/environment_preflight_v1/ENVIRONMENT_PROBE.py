"""Environment metadata only; no model load, tensor calculation or media decode."""
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys
import time

for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
started = time.perf_counter()
record = {"schema": "hepta.natural-memory.environment-discovery.v1",
          "python": sys.version, "implementation": platform.python_implementation(),
          "platform": platform.platform(), "machine": platform.machine(),
          "cpu_count": os.cpu_count(),
          "affinity_cpu_count": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
          "packages": {}, "model_loads": 0, "scientific_forward_passes": 0,
          "tensor_calculations": 0, "media_decodes": 0, "gpu_initialization_requested": False,
          "installed_packages_changed": False, "private_inputs_read_by_probe": False}
for name in ("numpy", "scipy", "mpmath", "torch"):
    row = {}
    tick = time.perf_counter()
    try:
        dist = importlib.metadata.distribution(name)
        metadata = dist.read_text("METADATA")
        row["distribution_version"] = dist.version
        row["distribution_metadata_sha256"] = hashlib.sha256(metadata.encode()).hexdigest() if metadata else None
        module = importlib.import_module(name)
        row["imported_version"] = str(module.__version__)
        row["import_succeeded"] = True
        if name == "torch":
            row["cuda_build_version"] = module.version.cuda
            row["git_version"] = module.version.git_version
            row["cpu_thread_count"] = module.get_num_threads()
    except Exception as error:
        row["import_succeeded"] = False
        row["error_type"] = type(error).__name__
    row["import_seconds"] = time.perf_counter()-tick
    record["packages"][name] = row
record["elapsed_seconds"] = time.perf_counter()-started
record["all_four_packages_imported"] = all(row["import_succeeded"] for row in record["packages"].values())
Path("environment.json").write_text(json.dumps(record, indent=2, allow_nan=False)+"\n")
print(json.dumps(record, allow_nan=False), flush=True)
