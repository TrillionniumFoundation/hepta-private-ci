"""Task-owned Colab resource inventory; no model download, inference or training."""
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time
import traceback

started = time.monotonic()
result = {
    "schema": "hepta.ndu.omni.colab-resource-inventory.v1",
    "python": sys.version,
    "platform": platform.system(),
    "machine": platform.machine(),
    "model_downloaded": False,
    "model_executed": False,
    "training_performed": False,
    "packages": {},
    "errors": [],
}
for name in ("torch", "transformers", "accelerate", "diffusers", "numpy", "bitsandbytes", "safetensors", "huggingface-hub"):
    try:
        result["packages"][name] = importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        result["packages"][name] = None
try:
    import torch
    result["torch_cuda_version"] = torch.version.cuda
    result["cuda_available"] = torch.cuda.is_available()
    result["devices"] = []
    if result["cuda_available"]:
        for i in range(torch.cuda.device_count()):
            p = torch.cuda.get_device_properties(i)
            free, total = torch.cuda.mem_get_info(i)
            result["devices"].append({
                "index": i, "name": p.name, "total_memory_bytes": p.total_memory,
                "free_memory_bytes": free, "runtime_total_memory_bytes": total,
                "capability": [p.major, p.minor],
            })
except BaseException:
    result["errors"].append(traceback.format_exc())
result["passed"] = bool(result.get("cuda_available") and result.get("devices") and not result["errors"])
result["elapsed_seconds"] = time.monotonic() - started
with Path("ndu_omni_resource.json").open("x", encoding="utf-8") as stream:
    json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
    stream.write("\n")
print(json.dumps(result, sort_keys=True), flush=True)
if not result["passed"]:
    raise SystemExit(1)
