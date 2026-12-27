"""New GPU identity gate; the historical CPU lock is a distinct identity."""
import importlib.metadata as metadata
from pathlib import Path
import platform
import sys
from gpu_io import checked, hash_file, need

MODEL_REV = "f9972ac22e696a105c482202646979e33e4b5a1e"
PARAMETERS = 744371488
VERSIONS = {"torch": "2.14.1+cu130", "torchvision": "0.29.1+cu130",
            "transformers": "5.24.1", "numpy": "2.4.6", "safetensors": "0.8.0",
            "accelerate": "1.16.0", "pillow": "13.0.0"}
SOURCE_NAMES = ("__init__.py", "audio_utils.py", "models/auto/feature_extraction_auto.py",
    "models/embedding_gemma2/modeling_embedding_gemma2.py",
    "models/embedding_gemma2/processing_embedding_gemma2.py",
    "models/embedding_gemma2/video_processing_embedding_gemma2.py",
    "models/gemma4/feature_extraction_gemma4.py", "processing_utils.py",
    "video_processing_utils.py", "video_utils.py")


def asset_identity(root, assets, check):
    root = Path(root)
    need(len(assets) == 15 and {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()} == {r["name"] for r in assets},
         "Exact fifteen original model assets")
    result = []
    for row in assets:
        check()
        actual = hash_file(root / row["name"], 2 << 30, check)
        need(actual == {k: row[k] for k in ("bytes", "sha256")}, "Whole model file identity")
        result.append({"name": row["name"], **actual})
    return result


def environment(binding, check):
    env = binding["environment"]
    need(env["approval"] == "root-frozen-before-model-load" and env["observed_only"] is False,
         "Explicit new GPU admission before model load")
    need(platform.python_version() == "3.13.18" and sys.platform == "linux", "GPU Python/platform")
    executable = str(Path(sys.executable).resolve())
    need(sys.executable == env["python"]["executable"] and executable == env["python"]["path"],
         "Actual Python invocation and resolved path separately bound")
    need(hash_file(executable, 16 << 20, check) == {k: env["python"][k] for k in ("bytes", "sha256")},
         "Whole GPU interpreter identity")
    observed = {k: metadata.version(k) for k in VERSIONS}
    need(observed == VERSIONS == env["versions"], "Fixed new GPU versions")
    distributions = {}
    for dist in metadata.distributions():
        name = dist.metadata["Name"].lower().replace("_", "-").replace(".", "-")
        need(name not in distributions, "Distinct normalized installed distribution")
        distributions[name] = dist.version
    need(distributions == env["all_distributions"], "Complete distribution metadata")
    tf = Path(metadata.distribution("transformers").locate_file("transformers"))
    rows = env["transformers_sources"]
    need(set(rows) == set(SOURCE_NAMES), "Exact ten GPU Transformers source pins")
    originals = {n: checked(tf / n, rows[n], 1 << 20) for n in SOURCE_NAMES}
    return {"python": env["python"], "versions": observed, "transformer_root": tf,
            "transformer_originals": originals, "all_distributions": distributions}


def load(model_root, binding, *, store, check):
    before = environment(binding, check)
    assets = asset_identity(model_root, binding["model_assets"], check)
    store.capture("gpu_environment_and_assets_before", {
        "environment": {k: v for k, v in before.items() if k != "transformer_root"}, "assets": assets})
    check()
    import numpy as np
    import torch
    from PIL import Image
    from transformers import AutoModel, AutoProcessor
    from transformers.video_utils import VideoMetadata
    need(torch.cuda.is_available() and torch.cuda.device_count() == 1, "One actual CUDA device")
    device = torch.cuda.get_device_properties(0)
    gpu = {"name": device.name, "total_memory": device.total_memory,
           "capability": list(torch.cuda.get_device_capability(0)), "torch_cuda": torch.version.cuda}
    store.capture("actual_cuda_device_before_model_load", gpu)
    need(device.name == "Tesla T4" and device.total_memory >= 14 << 30
         and tuple(torch.cuda.get_device_capability(0)) == (7, 5), "Admitted T4 device")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.cuda.set_per_process_memory_fraction(0.75, 0)
    processor = AutoProcessor.from_pretrained(str(model_root), local_files_only=True, trust_remote_code=False)
    store.capture("gpu_processor_loading_return", {"class": type(processor).__module__ + "." + type(processor).__qualname__})
    check()
    model, loading = AutoModel.from_pretrained(str(model_root), dtype=torch.float32,
        attn_implementation="eager", local_files_only=True, trust_remote_code=False,
        output_loading_info=True)
    store.capture("gpu_model_loading_return", loading)
    need(all(not loading.get(k) for k in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")),
         "Complete checkpoint loading diagnostics")
    need(type(model).__name__ == "EmbeddingGemma2Model" and sum(p.numel() for p in model.parameters()) == PARAMETERS,
         "Same architecture and parameter count as original encoder")
    need(all(p.dtype == torch.float32 and p.device.type == "cpu" for p in model.parameters()),
         "F32 CPU staging before CUDA transfer")
    check()
    model = model.to("cuda:0").eval()
    torch.cuda.synchronize()
    need(all(p.dtype == torch.float32 and p.device.type == "cuda" and p.device.index == 0
             for p in model.parameters()), "Original parameters on fixed CUDA device in F32")
    need(processor.feature_extractor.sampling_rate == 16000 and processor.feature_extractor.dither == 0.0,
         "Same audio preprocessing")
    for key in ("image_token_id", "audio_token_id", "video_token_id"):
        if hasattr(processor, key) and hasattr(model.config, key):
            need(getattr(processor, key) == getattr(model.config, key), "Processor/model modality token agreement")
    store.capture("gpu_model_admitted", {"parameters": PARAMETERS, "dtype": "torch.float32",
        "device": "cuda:0", "autocast": False, "tf32": False, "attention": "eager", "training": False,
        "allocated": torch.cuda.memory_allocated(), "reserved": torch.cuda.memory_reserved()})
    return {**before, "model_root": Path(model_root), "assets": assets, "binding": binding,
            "torch": torch, "np": np, "Image": Image, "VideoMetadata": VideoMetadata,
            "model": model, "processor": processor}
