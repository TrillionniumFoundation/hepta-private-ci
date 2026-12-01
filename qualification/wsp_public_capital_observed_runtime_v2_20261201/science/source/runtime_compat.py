"""One observed public runtime; source pins and API checks, no model execution."""
import hashlib
import importlib
import importlib.metadata
import inspect
import os
from pathlib import Path
import stat

EXPECTED_RUNTIME = {
    "python": "3.13.16",
    "packages": {
        "torch": "2.11.0+cu130", "transformers": "5.20.2",
        "tokenizers": "0.23.3", "safetensors": "0.8.0",
        "huggingface_hub": "1.33.0",
    },
}
SOURCE_EXPECTATIONS = {
    "torch.serialization": {
        "distribution": "torch",
        "relative": "torch/serialization.py",
        "bytes": 87326,
        "sha256": "ce5bc5ca6a8faa2b5aee2c72ff1f1d4b02c2a2d82e96886de74ae9fc436a7f67"
    },
    "transformers.modeling_utils": {
        "distribution": "transformers",
        "relative": "transformers/modeling_utils.py",
        "bytes": 272636,
        "sha256": "553412f58334f65abba617f3b344828698dbf63615e109159fd03dafd3422d38"
    },
    "transformers.models.qwen2.modeling_qwen2": {
        "distribution": "transformers",
        "relative": "transformers/models/qwen2/modeling_qwen2.py",
        "bytes": 21024,
        "sha256": "1ca484d22356b2efd13ce03faaad818a5fe95d6b374a2192a90709d87b0ec463"
    },
    "transformers.models.auto.auto_factory": {
        "distribution": "transformers",
        "relative": "transformers/models/auto/auto_factory.py",
        "bytes": 35911,
        "sha256": "6ea8d043165e5eb53fda9e178d33a298e95f8db0f5a5b045c81e98175a6507a6"
    },
    "transformers.models.auto.tokenization_auto": {
        "distribution": "transformers",
        "relative": "transformers/models/auto/tokenization_auto.py",
        "bytes": 54420,
        "sha256": "d48384f0f5b3f1c93f249e7eea0ed4d8f7006aa97c7990d144c892b3cb938984"
    },
    "transformers.generation.utils": {
        "distribution": "transformers",
        "relative": "transformers/generation/utils.py",
        "bytes": 242701,
        "sha256": "7944240ff1ee27a7b3acc16571b7a480cc14f16e7222aeb1a79d289ebc96e3ea"
    },
    "transformers.generation.configuration_utils": {
        "distribution": "transformers",
        "relative": "transformers/generation/configuration_utils.py",
        "bytes": 103514,
        "sha256": "90fe297384c13a66eaaaba398705fd372774d5bac77da8b69b90ac017256589f"
    },
    "huggingface_hub.file_download": {
        "distribution": "huggingface_hub",
        "relative": "huggingface_hub/file_download.py",
        "bytes": 94562,
        "sha256": "2ee4e4898858191f67bbcd3667c4ceb3a699cacfecefc5ab69c07e638ab7ca58"
    }
}

SOURCE_EXPECTATIONS["transformers.utils.loading_report"] = {"distribution":"transformers","relative":"transformers/utils/loading_report.py","bytes":11784,"sha256":"2ade91b3101cd8370ca17083e0c33039cde4236d4d4a94295604224269d333e8"}

def admit_runtime(observed, declared):
    selected = {key: observed[key] for key in ("python", "packages")}
    if selected != EXPECTED_RUNTIME or declared["exact_observed_runtime"] != EXPECTED_RUNTIME:
        raise ValueError("observed runtime differs from the one predeclared profile")
    if (observed["machine"] != "x86_64" or observed["byteorder"] != "little"
            or observed.get("missing_packages", [])):
        raise ValueError("one complete observed little-endian x86_64 runtime")
    if declared["implementation_file_pins"] != SOURCE_EXPECTATIONS:
        raise ValueError("one predeclared upstream implementation-file scope")

def read_pin(path):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or first.st_size > 1 << 20:
            raise ValueError("bounded regular public implementation source")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read((1 << 20) + 1)
        last = os.fstat(fd)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > 1 << 20 or any(getattr(first,k) != getattr(last,k) for k in fields):
            raise ValueError("implementation file changed during complete read")
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    finally:
        os.close(fd)

def preinstalled_sources():
    observed = {}
    for name, expected in SOURCE_EXPECTATIONS.items():
        distribution = importlib.metadata.distribution(expected["distribution"])
        path = Path(distribution.locate_file(expected["relative"]))
        actual = read_pin(path)
        observed[name] = dict(actual, path=str(path))
    return {"files": observed, "source_file_count": len(observed),
            "third_party_model_imports_by_this_function": 0,
            "scope": "nine declared files, not a complete transitive dependency closure"}

def loaded_sources():
    observed = {}
    for name, expected in SOURCE_EXPECTATIONS.items():
        module = importlib.import_module(name)
        filename = inspect.getsourcefile(module)
        if filename is None:
            raise ValueError("ordinary source-backed declared implementation module")
        actual = read_pin(filename)
        observed[name] = dict(actual, path=filename)
    return observed

def admit_sources(observed):
    if set(observed) != set(SOURCE_EXPECTATIONS):
        raise ValueError("all nine predeclared implementation files are required")
    for name, expected in SOURCE_EXPECTATIONS.items():
        if {k:observed[name][k] for k in ("bytes", "sha256")} != {k:expected[k] for k in ("bytes", "sha256")}:
            raise ValueError("recorded implementation identity differs: " + name)

def normalize_loading_info(loading):
    expected = {"missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs"}
    if type(loading) is not dict or set(loading) != expected:
        raise ValueError("exact four-field v5 loading report required")
    if (any(type(loading[k]) is not set for k in expected - {"error_msgs"})
            or type(loading["error_msgs"]) is not list
            or any(type(v) is not str for v in loading["error_msgs"])):
        raise ValueError("original v5 set/list loading-report types required")
    fields = {k:sorted(v) if type(v) is set else list(v) for k,v in loading.items()}
    return {"fields": fields, "original_return_types": {k:type(v).__name__ for k,v in loading.items()},
            "normalization": "three sets to sorted lists; no loading issue is dropped",
            "internal_conversion_errors_are_not_returned_by_upstream_to_dict": True}

def admit_generation(model):
    config = model.generation_config
    original = config.to_dict()
    defaults = config._get_default_generation_params()
    effective = {}
    for name in ("num_beams", "num_return_sequences", "use_cache"):
        value = getattr(config, name)
        effective[name] = defaults[name] if value is None else value
    if (type(effective["num_beams"]) is not int or effective["num_beams"] != 1
            or type(effective["num_return_sequences"]) is not int
            or effective["num_return_sequences"] != 1
            or effective["use_cache"] is not True):
        raise ValueError("one cached single-sequence greedy generation configuration")
    for name in ("prefill_chunk_size", "compile_config", "prompt_lookup_num_tokens",
                 "assistant_early_exit", "speculation_type", "constraints",
                 "force_words_ids", "watermarking_config"):
        if getattr(config, name) is not None:
            raise ValueError("nonstandard generation feature is outside this replay: " + name)
    if (config.cache_implementation not in (None, "dynamic")
            or config.is_assistant not in (None, False)
            or config.use_mtp not in (None, False)):
        raise ValueError("one ordinary dynamic cache, no speculative generation")
    generation_module = importlib.import_module("transformers.generation.utils")
    if getattr(model.generate, "__func__", None) is not generation_module.GenerationMixin.generate:
        raise ValueError("original ordinary GenerationMixin.generate is required")
    if model.config._attn_implementation != "eager":
        raise ValueError("observed eager attention configuration")
    # This is a predeclared execution setting, not a weight or task adaptation.
    # The pinned v5.20.2 compile gate returns False immediately for this flag.
    config.disable_compile = True
    return {"original": original, "effective": effective,
            "explicit_disable_compile": True, "prefill_chunk_size": None,
            "eager_attention": True, "ordinary_generate": True,
            "author_prompt_and_evaluator_source_changed": False,
            "weight_words_changed_by_admission": 0}

