"""Read-only metadata diagnosis on the already bound Colab runtime; no model work."""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib
import importlib.metadata
import json
import os
import platform
import resource
import time
import traceback
from pathlib import Path

START_WALL = time.monotonic()
START_CPU = time.process_time()
OUT = Path("RUNTIME_METADATA.json")
if OUT.exists():
    raise FileExistsError("diagnostic output already exists")

def file_identity(path):
    path = Path(path)
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
            size += len(block)
    return {"path": str(path.resolve()), "bytes": size, "sha256": h.hexdigest()}

result = {
    "schema": "hepta.babyai.runtime-metadata-diagnostic.v1",
    "task_key": "wsp3fa-babyai-runtime-metadata-20261202-v1",
    "parent_failed_adapter_job": "8c19bfaf-6044-4481-bbe9-d6cc34a8acb7",
    "scope": "Current global interpreter/package metadata on the same bound runtime. The deleted original pip --target directory is not recreated.",
    "science_model_forward_calls": 0,
    "optimizer_steps": 0,
    "environment_worlds_created": 0,
    "network_download_bytes": 0,
    "package_installs": 0,
    "runtime_or_profile_mutations": 0,
    "python": sys.version,
    "python_executable": sys.executable,
    "platform": platform.platform(),
    "source": file_identity(__file__),
    "distributions": {},
    "numpy": None,
    "error": None,
}
for name in ("numpy", "torch", "gymnasium", "minigrid", "threadpoolctl"):
    try:
        dist = importlib.metadata.distribution(name)
        result["distributions"][name] = {
            "version": dist.version,
            "root": str(Path(dist.locate_file("")).resolve()),
        }
    except importlib.metadata.PackageNotFoundError:
        result["distributions"][name] = {"present": False}

try:
    import numpy as np
    core = importlib.import_module("numpy._core._multiarray_umath")
    result["numpy"] = {
        "version": np.__version__,
        "matches_failed_required_version_2_1_3": np.__version__ == "2.1.3",
        "module": file_identity(np.__file__),
        "native_core": file_identity(core.__file__),
    }
except Exception as exc:
    result["error"] = {
        "type": type(exc).__name__,
        "message": str(exc),
        "traceback": traceback.format_exc(),
    }

# These are immutable source assets, not model parameters; no gzip decoding occurs.
expected_assets = {
    "/content/hepta_wsp3fa_original_repl_20261202_v1__sources_f1.json.gz":
        (294596, "678465321f6aa9cd9c2960b8656e138dde5805c694f0df278d259bac84ec8b76"),
    "/content/hepta_wsp3fa_original_repl_20261202_v1__sources_lwf.json.gz":
        (294596, "43aafc700db7ac11c92ad7eaf7a9e15482227b05a1d2d126db734f3466416628"),
}
result["existing_source_assets"] = {}
for path, (expected_size, expected_sha) in expected_assets.items():
    try:
        item = file_identity(path)
        item["matches_frozen_asset"] = item["bytes"] == expected_size and item["sha256"] == expected_sha
        result["existing_source_assets"][path] = item
    except FileNotFoundError:
        result["existing_source_assets"][path] = {"present": False}
anchor = Path("/content/hepta_wsp3fa_original_repl_20261202_v1__runtime_identity.json")
result["runtime_identity_anchor_exists"] = anchor.exists()
if anchor.exists():
    result["runtime_identity_anchor"] = file_identity(anchor)
result["cost"] = {
    "wall_seconds_before_serialization": time.monotonic() - START_WALL,
    "CPU_seconds_before_serialization": time.process_time() - START_CPU,
    "parent_ru_maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "scope": "After stdlib imports to before serialization; native provider complete duration remains separate.",
}
data = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
with OUT.open("xb") as stream:
    stream.write(data)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({"artifact": OUT.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                  "numpy_version": None if result["numpy"] is None else result["numpy"]["version"],
                  "science_model_forward_calls": 0, "optimizer_steps": 0, "environment_worlds_created": 0}))
raise SystemExit(0 if result["error"] is None else 2)
