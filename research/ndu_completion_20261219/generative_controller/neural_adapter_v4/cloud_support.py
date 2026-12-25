"""Pinned dependencies, actual tokenizer gate and bounded public Qwen loading."""
import gc
import hashlib
import importlib.metadata as metadata
import io
from pathlib import Path
import resource
import subprocess
import sys
import time
from mask_fsa import require


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def download_verified_bytes(url, identity, client, deadline_seconds):
    expected = identity["bytes"]
    buffer, digest, received = io.BytesIO(), hashlib.sha256(), 0
    deadline = time.monotonic()+deadline_seconds
    with client.get(url, stream=True, timeout=(10, 60)) as response:
        response.raise_for_status()
        declared = response.headers.get("Content-Length")
        require(declared is None or int(declared) == expected, "public artifact size differs")
        for block in response.iter_content(chunk_size=4*1024*1024):
            require(time.monotonic() <= deadline, "bounded public download expired")
            if not block:
                continue
            received += len(block)
            require(received <= expected, "pinned public artifact bound exceeded")
            digest.update(block); buffer.write(block)
    require(received == expected and digest.hexdigest() == identity["sha256"], "public artifact identity differs")
    return buffer.getvalue()


def load_pinned(plan, out, manifest, checkpoint, write):
    checkpoint("dependencies")
    pins = [f"{name}=={version}" for name, version in plan["libraries"].items() if name != "torch"]
    with (out/"dependencies.log").open("wb") as log:
        subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input"]+pins,
                       stdout=log, stderr=subprocess.STDOUT, timeout=180, check=True)
    import requests
    import torch
    from huggingface_hub import hf_hub_url, snapshot_download
    from safetensors.torch import load as load_bytes
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer
    from adapter import verify_torch_boundary
    from tokenizer_admission import admit_fixed_tokenizer
    from tensor_checks import verify
    manifest["libraries"] = {name: metadata.version(name) for name in plan["libraries"]}
    require(all(manifest["libraries"][name] == version for name, version in plan["libraries"].items()),
            "dependency versions differ, including installed Torch")
    require(torch.version.cuda == plan["runtime"]["torch_cuda_version"], "installed Torch CUDA version differs")
    require(torch.cuda.is_available(), "requested CUDA unavailable")
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    manifest["device"] = {"name": torch.cuda.get_device_name(0), "torch_cuda": torch.version.cuda,
                          "capability": list(torch.cuda.get_device_capability(0)),
                          "total_memory_bytes": torch.cuda.get_device_properties(0).total_memory}
    require("T4" in manifest["device"]["name"], "fixed T4 request required")
    manifest["inherited_resource_limits"] = {name: list(resource.getrlimit(getattr(resource, name)))
        for name in ("RLIMIT_AS", "RLIMIT_DATA", "RLIMIT_FSIZE", "RLIMIT_CPU")}
    limit = resource.getrlimit(resource.RLIMIT_AS)[0]
    require(limit == resource.RLIM_INFINITY or limit >= 8589934592, "insufficient address-space limit")
    checkpoint("download_tokenizer_metadata")
    before = time.perf_counter()
    path = Path(snapshot_download(plan["model"]["id"], revision=plan["model"]["revision"], token=False,
        cache_dir=str(out/"model_cache"), allow_patterns=["*.json", "merges.txt", "vocab.json", "LICENSE", "README.md"]))
    files = [{"path": str(p.relative_to(path)), "bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
             for p in sorted(path.rglob("*")) if p.is_file()]
    manifest["metadata_download_seconds"] = time.perf_counter()-before
    checkpoint("actual_tokenizer_admission")
    tokenizer = AutoTokenizer.from_pretrained(path, trust_remote_code=False, local_files_only=True)
    before = time.perf_counter(); admission = admit_fixed_tokenizer(tokenizer, path)
    manifest["tokenizer_admission_seconds"] = time.perf_counter()-before
    write("TOKENIZER_ADMISSION.json", admission.receipt)
    tensor = verify_torch_boundary(); tensor["neural_training_boundary"] = verify()
    write("ADAPTER_TENSOR_CHECKS.json", tensor)
    checkpoint("download_fixed_public_weights")
    weight = plan["model"]["weight"]
    before = time.perf_counter()
    raw = download_verified_bytes(hf_hub_url(plan["model"]["id"], weight["path"], revision=plan["model"]["revision"]),
                                  weight, requests, 180)
    manifest["weight_download_seconds"] = time.perf_counter()-before
    files.append(dict(weight, storage="bounded RAM; no weight file created"))
    write("MODEL_MANIFEST.json", {"model": plan["model"], "files": files, "complete": True})
    checkpoint("load_model")
    before = time.perf_counter()
    config = AutoConfig.from_pretrained(path, trust_remote_code=False, local_files_only=True)
    tensors = load_bytes(raw); del raw
    model, info = AutoModelForCausalLM.from_pretrained(None, config=config, state_dict=tensors,
        torch_dtype=torch.float16, output_loading_info=True, low_cpu_mem_usage=False,
        attn_implementation="sdpa", trust_remote_code=False, local_files_only=True)
    require(all(not info.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")),
            "incomplete public checkpoint")
    manifest["model_loading_info"] = info
    del tensors; gc.collect()
    model = model.to("cuda").eval(); torch.cuda.synchronize()
    manifest["load_seconds"] = time.perf_counter()-before
    manifest["base_parameter_count"] = sum(p.numel() for p in model.parameters())
    return model, tokenizer, admission
