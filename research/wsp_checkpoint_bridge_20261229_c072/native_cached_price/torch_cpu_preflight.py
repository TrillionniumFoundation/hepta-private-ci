"""Bounded existing-Torch CPU environment preflight on two captured tensors.
This partial base-layer smoke test is not a model quality evaluation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time


def run(args):
    started = time.perf_counter()
    cpu_started = time.process_time()
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    root = args.learning_root / "wsp-feature-capture-20261205-30796-v1/capture-v1/worker"
    raw = (root/"FEATURES.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == "a05a2d95e7f34f256c503294752fb96dfd943d5974cdb6d84b6452730dc50a1e"
    manifest = json.loads(raw)
    inputs = []

    def tensor(entry, role):
        data = (root/Path(entry["path"]).name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        assert actual == entry["sha256"] and len(data) == entry["bytes"]
        inputs.append({"role": role, "bytes": len(data), "sha256": actual, "shape": entry["shape"]})
        return torch.frombuffer(bytearray(data),dtype=torch.float32).clone().reshape(entry["shape"])

    x = tensor(manifest["rows"][0]["scorer_1_input_after_frozen_layernorm"], "first_actual_h1")
    w = tensor(manifest["child_scorer_tensors"]["1.base.weight"], "actual_base_W1")
    with torch.inference_mode():
        y = torch.nn.functional.gelu(torch.nn.functional.linear(x,w),approximate="none")
    assert str(y.device) == "cpu" and torch.isfinite(y).all().item()
    initialized = torch.cuda.is_initialized()
    assert not initialized
    cgroup = {}
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            p = Path("/sys/fs/cgroup") / line[3:].lstrip("/")
            for name in ("memory.max","memory.peak","memory.events"):
                try:cgroup[name] = (p/name).read_text().strip()
                except OSError:cgroup[name] = None
    result = {"schema":"hepta.existing-torch-cpu-preflight.v1", "status":"PASS_ENVIRONMENT_ONLY",
              "torch_version":torch.__version__,"torch_build_hip_version":torch.version.hip,
              "device":str(y.device),"dtype":str(y.dtype),"threads":torch.get_num_threads(),
              "cuda_initialized":initialized,"process_peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
              "cgroup":cgroup,"feature_manifest_sha256":digest,"inputs":inputs,
              "executed_source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "scope":"Two actual cached tensors, base linear plus GELU; no LoRA or head and no quality claim",
              "encoder_loaded":False,"trainer_created":False,"GPU_calls":0,"weights_edited":False,
              "wall_seconds_including_torch_import":time.perf_counter()-started,
              "cpu_seconds_including_torch_import":time.process_time()-cpu_started}
    with args.output.open("x") as handle:
        json.dump(result,handle,indent=2,sort_keys=True,allow_nan=False);handle.write("\n")
    print(json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--learning-root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    run(parser.parse_args())
