import importlib.metadata as metadata
import json
from pathlib import Path
import platform
import sys
import time
import traceback

deps, result_path = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(deps))
started = time.perf_counter()
result = dict(schema="hepta.ndu.omni.nf4-compatibility.probe.v1", passed=False,
              model_downloaded=False, checkpoint_loaded=False, training_performed=False,
              stochastic_generation_draws=0, initializer_seed=20261221,
              fixed_test_weights_override_initializer=True, matrix_shape=[8, 64, 64],
              tolerance=dict(atol=0.002, rtol=0.002))
code = 1
try:
    required = {"transformers": "4.51.3", "accelerate": "1.6.0", "huggingface-hub": "0.30.2",
                "tokenizers": "0.21.4", "bitsandbytes": "0.51.0"}
    result["versions"] = {name: metadata.version(name) for name in required}
    if result["versions"] != required:
        raise ValueError("Isolated pinned package version mismatch")
    result["base_package_metadata"] = {}
    for package in ("safetensors", "filelock", "packaging", "PyYAML", "regex", "requests", "tqdm",
                    "torchvision", "torchaudio", "scipy", "threadpoolctl", "librosa", "soundfile",
                    "omegaconf", "hydra-core", "modelscope", "kaldiio", "rapidfuzz", "six",
                    "sentencepiece", "kaldi-native-fbank", "numba", "llvmlite", "tiktoken",
                    "jieba", "jamo", "jaconv", "umap-learn", "torch-complex", "tensorboardX",
                    "oss2", "websockets"):
        try:
            result["base_package_metadata"][package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            result["base_package_metadata"][package] = None
    import numpy as np
    import torch
    result["runtime"] = dict(python=platform.python_version(), torch=torch.__version__,
                             cuda=torch.version.cuda, numpy=np.__version__)
    if result["runtime"] != dict(python="3.13.18", torch="2.14.1+cu130", cuda="13.0", numpy="2.4.6"):
        raise ValueError("Cloud base runtime changed; retain this prerequisite failure")
    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:
        raise ValueError("Exactly one available CUDA device is required")
    result["device"] = dict(name=torch.cuda.get_device_name(0),
                            capability=list(torch.cuda.get_device_capability(0)),
                            free_total_before=list(torch.cuda.mem_get_info(0)))
    if result["device"]["name"] != "Tesla T4" or result["device"]["capability"] != [7, 5]:
        raise ValueError("Requested fixed T4 profile differs")
    import bitsandbytes as bnb
    import accelerate
    import transformers
    import huggingface_hub
    import tokenizers
    from transformers import BitsAndBytesConfig
    from transformers.modeling_utils import PreTrainedModel, ALL_ATTENTION_FUNCTIONS
    from transformers.cache_utils import Cache, DynamicCache
    from transformers.modeling_rope_utils import ROPE_INIT_FUNCTIONS
    from transformers.modeling_outputs import MaskedLMOutput
    from transformers.quantizers.quantizer_bnb_4bit import Bnb4BitHfQuantizer
    for name, module in (("bitsandbytes", bnb), ("accelerate", accelerate),
                         ("transformers", transformers), ("huggingface_hub", huggingface_hub),
                         ("tokenizers", tokenizers)):
        if not Path(module.__file__).resolve().is_relative_to(deps.resolve()):
            raise ValueError("A required package escaped the isolated target: " + name)
    result["imports_complete"] = True
    config = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    quantizer = Bnb4BitHfQuantizer(config)
    quantizer.validate_environment(device_map={"": 0}, from_tf=False, from_flax=False)
    result["hf_quantizer_environment_validated"] = True
    torch.manual_seed(20261221)
    x_cpu = (torch.arange(512, dtype=torch.float32).reshape(8, 64) - 256) / 1024
    w_cpu = (torch.arange(4096, dtype=torch.float32).reshape(64, 64) - 2048) / 4096
    x, w = x_cpu.to(device="cuda", dtype=torch.float16), w_cpu.to(device="cuda", dtype=torch.float16)
    torch.cuda.reset_peak_memory_stats()
    with torch.inference_mode():
        dense = torch.nn.functional.linear(x, w)
        dense_reference = torch.nn.functional.linear(x.cpu().float(), w.cpu().float())
        if (list(dense.shape) != [8, 64] or list(dense_reference.shape) != [8, 64]
                or dense.dtype != torch.float16 or dense.device != torch.device("cuda:0")):
            raise ValueError("Dense output shape, dtype or device differs")
        dense_error = (dense.cpu().float() - dense_reference).abs()
        result["dense_f16"] = dict(finite=bool(torch.isfinite(dense).all()),
                                  max_absolute_error=float(dense_error.max()),
                                  matched=bool(torch.allclose(dense.cpu().float(), dense_reference, atol=.002, rtol=.002)))
        if not result["dense_f16"]["finite"] or not result["dense_f16"]["matched"]:
            raise ValueError("F16 CUDA Linear did not match the declared CPU reference tolerance")
        layer = bnb.nn.Linear4bit(64, 64, bias=False, compute_dtype=torch.float16,
                                 compress_statistics=True, quant_type="nf4")
        layer.weight = bnb.nn.Params4bit(w_cpu.to(dtype=torch.float16), requires_grad=False,
                                        compress_statistics=True, quant_type="nf4")
        layer = layer.to("cuda")
        out = layer(x)
        dequantized = bnb.functional.dequantize_4bit(layer.weight.data, layer.weight.quant_state)
        if (list(out.shape) != [8, 64] or list(dequantized.shape) != [64, 64]
                or out.dtype != torch.float16 or out.device != torch.device("cuda:0")
                or layer.weight.device != torch.device("cuda:0")
                or dequantized.device != torch.device("cuda:0")):
            raise ValueError("NF4 output/weight shape, dtype or device differs")
        reference = torch.nn.functional.linear(x.cpu().float(), dequantized.cpu().float())
        if list(reference.shape) != [8, 64]:
            raise ValueError("NF4 reference shape differs")
        delta = (out.cpu().float() - reference).abs()
        result["nf4"] = dict(finite=bool(torch.isfinite(out).all()),
                            output_shape=list(out.shape), packed_weight_shape=list(layer.weight.shape),
                            weight_device=str(layer.weight.device), output_dtype=str(out.dtype),
                            max_absolute_error_to_dequantized_reference=float(delta.max()),
                            matched=bool(torch.allclose(out.cpu().float(), reference, atol=.002, rtol=.002)),
                            max_absolute_difference_from_unquantized=float((out.cpu().float() - dense_reference).abs().max()))
        if not result["nf4"]["finite"] or not result["nf4"]["matched"]:
            raise ValueError("NF4 CUDA Linear did not match its dequantized reference tolerance")
        torch.cuda.synchronize()
    result["cuda_memory"] = dict(max_allocated=torch.cuda.max_memory_allocated(),
                                 max_reserved=torch.cuda.max_memory_reserved(),
                                 free_total_after=list(torch.cuda.mem_get_info(0)))
    result["linear_macs"] = dict(cuda_f16=32768, cuda_nf4=32768, cpu_reference_f32=65536,
                                quantization_and_other_ops_not_in_linear_macs=True)
    result["passed"], code = True, 0
except BaseException as error:
    result["error_type"], result["error"] = type(error).__name__, str(error)
    result["traceback"] = traceback.format_exc()
finally:
    result["elapsed_seconds"] = time.perf_counter() - started
    result["process_exit_requires_parent_wait"] = True
    with result_path.open("x", encoding="utf-8") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
print(json.dumps(dict(passed=result["passed"], exit_code=code)), flush=True)
raise SystemExit(code)
