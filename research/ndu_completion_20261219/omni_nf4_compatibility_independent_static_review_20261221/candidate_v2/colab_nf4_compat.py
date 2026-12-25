"""One fixed Colab package/kernel compatibility job; no model checkpoint download."""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import traceback

WHEELS = json.loads("[{\"name\":\"transformers\",\"version\":\"4.51.3\",\"filename\":\"transformers-4.51.3-py3-none-any.whl\",\"sha256\":\"fd3279633ceb2b777013234bbf0b4f5c2d23c4626b05497691f00cfda55e8a83\",\"size\":10383940,\"url\":\"https://files.pythonhosted.org/packages/a9/b6/5257d04ae327b44db31f15cce39e6020cc986333c715660b1315a9724d82/transformers-4.51.3-py3-none-any.whl\"},{\"name\":\"bitsandbytes\",\"version\":\"0.51.0\",\"filename\":\"bitsandbytes-0.51.0-py3-none-manylinux_2_24_x86_64.whl\",\"sha256\":\"9ba3e1fdb5744408447501cdd47f65a348fe32701f4e93dc15e4896bff678fe4\",\"size\":50225216,\"url\":\"https://files.pythonhosted.org/packages/e8/15/89ced4ff66a257326286e1bc0e95066d880fb468c3d376dbbec6300745bf/bitsandbytes-0.51.0-py3-none-manylinux_2_24_x86_64.whl\"},{\"name\":\"accelerate\",\"version\":\"1.6.0\",\"filename\":\"accelerate-1.6.0-py3-none-any.whl\",\"sha256\":\"1aee717d3d3735ad6d09710a7c26990ee4652b79b4e93df46551551b5227c2aa\",\"size\":354748,\"url\":\"https://files.pythonhosted.org/packages/63/b1/8198e3cdd11a426b1df2912e3381018c4a4a55368f6d0857ba3ca418ef93/accelerate-1.6.0-py3-none-any.whl\"},{\"name\":\"huggingface-hub\",\"version\":\"0.30.2\",\"filename\":\"huggingface_hub-0.30.2-py3-none-any.whl\",\"sha256\":\"68ff05969927058cfa41df4f2155d4bb48f5f54f719dd0390103eefa9b191e28\",\"size\":481433,\"url\":\"https://files.pythonhosted.org/packages/93/27/1fb384a841e9661faad1c31cbfa62864f59632e876df5d795234da51c395/huggingface_hub-0.30.2-py3-none-any.whl\"},{\"name\":\"tokenizers\",\"version\":\"0.21.4\",\"filename\":\"tokenizers-0.21.4-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl\",\"sha256\":\"51b7eabb104f46c1c50b486520555715457ae833d5aee9ff6ae853d1130506ff\",\"size\":3115426,\"url\":\"https://files.pythonhosted.org/packages/f2/90/273b6c7ec78af547694eddeea9e05de771278bd20476525ab930cecaf7d8/tokenizers-0.21.4-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl\"}]")
CHILD = 'import importlib.metadata as metadata\nimport json\nfrom pathlib import Path\nimport platform\nimport sys\nimport time\nimport traceback\n\ndeps, result_path = Path(sys.argv[1]), Path(sys.argv[2])\nsys.path.insert(0, str(deps))\nstarted = time.perf_counter()\nresult = dict(schema="hepta.ndu.omni.nf4-compatibility.probe.v1", passed=False,\n              model_downloaded=False, checkpoint_loaded=False, training_performed=False,\n              stochastic_generation_draws=0, initializer_seed=20261221,\n              fixed_test_weights_override_initializer=True, matrix_shape=[8, 64, 64],\n              tolerance=dict(atol=0.002, rtol=0.002))\ncode = 1\ntry:\n    required = {"transformers": "4.51.3", "accelerate": "1.6.0", "huggingface-hub": "0.30.2",\n                "tokenizers": "0.21.4", "bitsandbytes": "0.51.0"}\n    result["versions"] = {name: metadata.version(name) for name in required}\n    if result["versions"] != required:\n        raise ValueError("Isolated pinned package version mismatch")\n    result["base_package_metadata"] = {}\n    for package in ("safetensors", "filelock", "packaging", "PyYAML", "regex", "requests", "tqdm",\n                    "torchvision", "torchaudio", "scipy", "threadpoolctl", "librosa", "soundfile",\n                    "omegaconf", "hydra-core", "modelscope", "kaldiio", "rapidfuzz", "six",\n                    "sentencepiece", "kaldi-native-fbank", "numba", "llvmlite", "tiktoken",\n                    "jieba", "jamo", "jaconv", "umap-learn", "torch-complex", "tensorboardX",\n                    "oss2", "websockets"):\n        try:\n            result["base_package_metadata"][package] = metadata.version(package)\n        except metadata.PackageNotFoundError:\n            result["base_package_metadata"][package] = None\n    import numpy as np\n    import torch\n    result["runtime"] = dict(python=platform.python_version(), torch=torch.__version__,\n                             cuda=torch.version.cuda, numpy=np.__version__)\n    if result["runtime"] != dict(python="3.13.18", torch="2.14.1+cu130", cuda="13.0", numpy="2.4.6"):\n        raise ValueError("Cloud base runtime changed; retain this prerequisite failure")\n    if not torch.cuda.is_available() or torch.cuda.device_count() != 1:\n        raise ValueError("Exactly one available CUDA device is required")\n    result["device"] = dict(name=torch.cuda.get_device_name(0),\n                            capability=list(torch.cuda.get_device_capability(0)),\n                            free_total_before=list(torch.cuda.mem_get_info(0)))\n    if result["device"]["name"] != "Tesla T4" or result["device"]["capability"] != [7, 5]:\n        raise ValueError("Requested fixed T4 profile differs")\n    import bitsandbytes as bnb\n    import accelerate\n    import transformers\n    import huggingface_hub\n    import tokenizers\n    from transformers import BitsAndBytesConfig\n    from transformers.modeling_utils import PreTrainedModel, ALL_ATTENTION_FUNCTIONS\n    from transformers.cache_utils import Cache, DynamicCache\n    from transformers.modeling_rope_utils import ROPE_INIT_FUNCTIONS\n    from transformers.modeling_outputs import MaskedLMOutput\n    from transformers.quantizers.quantizer_bnb_4bit import Bnb4BitHfQuantizer\n    for name, module in (("bitsandbytes", bnb), ("accelerate", accelerate),\n                         ("transformers", transformers), ("huggingface_hub", huggingface_hub),\n                         ("tokenizers", tokenizers)):\n        if not Path(module.__file__).resolve().is_relative_to(deps.resolve()):\n            raise ValueError("A required package escaped the isolated target: " + name)\n    result["imports_complete"] = True\n    config = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",\n                                bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)\n    quantizer = Bnb4BitHfQuantizer(config)\n    quantizer.validate_environment(device_map={"": 0}, from_tf=False, from_flax=False)\n    result["hf_quantizer_environment_validated"] = True\n    torch.manual_seed(20261221)\n    x_cpu = (torch.arange(512, dtype=torch.float32).reshape(8, 64) - 256) / 1024\n    w_cpu = (torch.arange(4096, dtype=torch.float32).reshape(64, 64) - 2048) / 4096\n    x, w = x_cpu.to(device="cuda", dtype=torch.float16), w_cpu.to(device="cuda", dtype=torch.float16)\n    torch.cuda.reset_peak_memory_stats()\n    with torch.inference_mode():\n        dense = torch.nn.functional.linear(x, w)\n        dense_reference = torch.nn.functional.linear(x.cpu().float(), w.cpu().float())\n        if (list(dense.shape) != [8, 64] or list(dense_reference.shape) != [8, 64]\n                or dense.dtype != torch.float16 or dense.device != torch.device("cuda:0")):\n            raise ValueError("Dense output shape, dtype or device differs")\n        dense_error = (dense.cpu().float() - dense_reference).abs()\n        result["dense_f16"] = dict(finite=bool(torch.isfinite(dense).all()),\n                                  max_absolute_error=float(dense_error.max()),\n                                  matched=bool(torch.allclose(dense.cpu().float(), dense_reference, atol=.002, rtol=.002)))\n        if not result["dense_f16"]["finite"] or not result["dense_f16"]["matched"]:\n            raise ValueError("F16 CUDA Linear did not match the declared CPU reference tolerance")\n        layer = bnb.nn.Linear4bit(64, 64, bias=False, compute_dtype=torch.float16,\n                                 compress_statistics=True, quant_type="nf4")\n        layer.weight = bnb.nn.Params4bit(w_cpu.to(dtype=torch.float16), requires_grad=False,\n                                        compress_statistics=True, quant_type="nf4")\n        layer = layer.to("cuda")\n        out = layer(x)\n        dequantized = bnb.functional.dequantize_4bit(layer.weight.data, layer.weight.quant_state)\n        if (list(out.shape) != [8, 64] or list(dequantized.shape) != [64, 64]\n                or out.dtype != torch.float16 or out.device != torch.device("cuda:0")\n                or layer.weight.device != torch.device("cuda:0")\n                or dequantized.device != torch.device("cuda:0")):\n            raise ValueError("NF4 output/weight shape, dtype or device differs")\n        reference = torch.nn.functional.linear(x.cpu().float(), dequantized.cpu().float())\n        if list(reference.shape) != [8, 64]:\n            raise ValueError("NF4 reference shape differs")\n        delta = (out.cpu().float() - reference).abs()\n        result["nf4"] = dict(finite=bool(torch.isfinite(out).all()),\n                            output_shape=list(out.shape), packed_weight_shape=list(layer.weight.shape),\n                            weight_device=str(layer.weight.device), output_dtype=str(out.dtype),\n                            max_absolute_error_to_dequantized_reference=float(delta.max()),\n                            matched=bool(torch.allclose(out.cpu().float(), reference, atol=.002, rtol=.002)),\n                            max_absolute_difference_from_unquantized=float((out.cpu().float() - dense_reference).abs().max()))\n        if not result["nf4"]["finite"] or not result["nf4"]["matched"]:\n            raise ValueError("NF4 CUDA Linear did not match its dequantized reference tolerance")\n        torch.cuda.synchronize()\n    result["cuda_memory"] = dict(max_allocated=torch.cuda.max_memory_allocated(),\n                                 max_reserved=torch.cuda.max_memory_reserved(),\n                                 free_total_after=list(torch.cuda.mem_get_info(0)))\n    result["linear_macs"] = dict(cuda_f16=32768, cuda_nf4=32768, cpu_reference_f32=65536,\n                                quantization_and_other_ops_not_in_linear_macs=True)\n    result["passed"], code = True, 0\nexcept BaseException as error:\n    result["error_type"], result["error"] = type(error).__name__, str(error)\n    result["traceback"] = traceback.format_exc()\nfinally:\n    result["elapsed_seconds"] = time.perf_counter() - started\n    result["process_exit_requires_parent_wait"] = True\n    with result_path.open("x", encoding="utf-8") as f:\n        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)\n        f.write("\\n")\nprint(json.dumps(dict(passed=result["passed"], exit_code=code)), flush=True)\nraise SystemExit(code)\n'
ARTIFACT = Path("ndu_nf4_compat_result.json").resolve()
started = time.perf_counter()
record = dict(schema="hepta.ndu.omni.nf4-compatibility.execution.v1",
              passed=False, automatic_retry=False, model_downloaded=False,
              checkpoint_loaded=False, training_performed=False,
              expected_subprocesses=2, subprocesses=[], wheels=WHEELS)
code = 1

def run(argv, label, timeout, env=None):
    info = dict(label=label, argv=argv, timeout_seconds=timeout,
                actual_exit=None, timed_out=False)
    record["subprocesses"].append(info)
    stdout = Path("ndu_nf4_" + label + ".stdout.log")
    stderr = Path("ndu_nf4_" + label + ".stderr.log")
    begin = time.perf_counter()
    try:
        with stdout.open("xb") as out, stderr.open("xb") as err:
            try:
                process = subprocess.run(argv, stdout=out, stderr=err, env=env,
                                         timeout=timeout, check=False)
                info["actual_exit"] = process.returncode
            except subprocess.TimeoutExpired:
                info["timed_out"] = True
                raise
    finally:
        info["elapsed_seconds"] = time.perf_counter() - begin
        for name, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                raw = path.read_bytes()
                info[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    if info["actual_exit"] != 0:
        raise RuntimeError("Declared subprocess failed without retry: " + label)

try:
    work = Path(tempfile.mkdtemp(prefix="ndu_nf4_compat_"))
    deps, child_path, lock = work / "deps", work / "probe.py", work / "requirements.lock"
    child_path.write_text(CHILD, encoding="utf-8")
    requirements = "".join(w["url"] + " --hash=sha256:" + w["sha256"] + "\n" for w in WHEELS)
    lock.write_text(requirements, encoding="utf-8")
    record["source_material"] = dict(child_sha256=hashlib.sha256(CHILD.encode()).hexdigest(),
                                    lock_sha256=hashlib.sha256(requirements.encode()).hexdigest())
    record["python"] = dict(executable=sys.executable, version=platform.python_version())
    run([sys.executable, "-I", "-B", "-m", "pip", "install", "--no-deps",
         "--only-binary=:all:", "--no-compile", "--no-cache-dir", "--disable-pip-version-check",
         "--require-hashes", "--target", str(deps), "-r", str(lock)], "install", 240)
    env = os.environ.copy()
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONNOUSERSITE="1")
    probe_path = Path("ndu_nf4_probe.json").resolve()
    run([sys.executable, "-I", "-B", str(child_path), str(deps), str(probe_path)], "probe", 120, env)
    raw = probe_path.read_bytes()
    probe = json.loads(raw)
    record["probe"] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), passed=probe["passed"])
    if not probe["passed"]:
        raise RuntimeError("Probe result was not complete and successful")
    record["passed"], code = True, 0
except BaseException as error:
    record["error_type"], record["error"] = type(error).__name__, str(error)
    record["traceback"] = traceback.format_exc()
finally:
    record["created_placeholders"] = []
    attempted = {row["label"] for row in record["subprocesses"]}
    probe_artifact = Path("ndu_nf4_probe.json")
    if not probe_artifact.exists():
        status = "missing_result_after_attempt" if "probe" in attempted else "not_started"
        placeholder = dict(schema="hepta.ndu.omni.nf4-compatibility.not-executed.v1",
                           passed=False, status=status, probe_attempted="probe" in attempted,
                           actual_exit=None, created_by_parent=True)
        with probe_artifact.open("x", encoding="utf-8") as stream:
            json.dump(placeholder, stream, sort_keys=True, indent=2); stream.write("\n")
        record["created_placeholders"].append(dict(path=str(probe_artifact), status=status))
    for label in ("install", "probe"):
        for name in ("stdout", "stderr"):
            path = Path("ndu_nf4_" + label + "." + name + ".log")
            if not path.exists():
                with path.open("xb"):
                    pass
                status = "missing_stream_after_attempt" if label in attempted else "not_started"
                record["created_placeholders"].append(dict(path=str(path), status=status))
    record["retained_artifacts"] = {}
    for path in [probe_artifact] + [Path("ndu_nf4_"+label+"."+name+".log")
                                 for label in ("install", "probe") for name in ("stdout", "stderr")]:
        raw = path.read_bytes()
        record["retained_artifacts"][str(path)] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    record["elapsed_seconds"] = time.perf_counter() - started
    record["parent_exit_requires_provider_terminal"] = True
    record["cleanup_scope"] = "subprocess.run owns direct waits; cloud runtime release is separately observed"
    with ARTIFACT.open("x", encoding="utf-8") as f:
        json.dump(record, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
print(json.dumps(dict(passed=record["passed"], exit_code=code)), flush=True)
raise SystemExit(code)
