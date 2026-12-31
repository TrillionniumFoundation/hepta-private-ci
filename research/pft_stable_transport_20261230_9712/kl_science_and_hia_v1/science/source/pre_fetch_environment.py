"""Exact distribution and official-source envelope before any asset acquisition."""
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import platform
import sys
import time

OFFICIAL = {
 "transformers.models.gpt_neox.configuration_gpt_neox.GPTNeoXConfig":"models/gpt_neox/configuration_gpt_neox.py",
 "transformers.models.gpt_neox.modeling_gpt_neox.GPTNeoXForCausalLM":"models/gpt_neox/modeling_gpt_neox.py",
 "transformers.models.gpt_neox.tokenization_gpt_neox.GPTNeoXTokenizer":"models/gpt_neox/tokenization_gpt_neox.py"}


def require(value, code):
    if not value:
        raise ValueError(code)


def read(path, cap, rec):
    rec["read_attempted"] += 1
    with Path(path).open("rb") as stream:
        raw = stream.read(cap+1)
    rec["read_returned"] += 1
    rec["bytes_returned"] += len(raw)
    require(len(raw) <= cap,"ENVIRONMENT_SOURCE_READ_CAP")
    return raw


def verify_environment(source, freeze, receipt):
    started, cpu = time.monotonic(), time.process_time()
    rec = {"status":"checking","packages":{},"official_source_files":{},
        "read_attempted":0,"read_returned":0,"bytes_returned":0,
        "source_or_distribution_metadata_only":True,
        "scientific_model_tokenizer_or_numeric_operations":0,
        "actual_resolved_classes_checked_again_inside_science":True}
    receipt["pre_fetch_environment"] = rec
    try:
        numeric_names = ("numpy","torch","transformers","safetensors","tokenizers")
        module_before = {name:id(sys.modules[name]) if name in sys.modules else None for name in numeric_names}
        rec["preexisting_numeric_packages"] = {name:value is not None for name,value in module_before.items()}
        raw = read(source/"data/SOFTWARE_LOCK.json",65536,rec)
        pin = freeze["files"]["data/SOFTWARE_LOCK.json"]
        require({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()} == pin,
                "ENVIRONMENT_SOFTWARE_LOCK_PIN")
        lock = json.loads(raw)
        rec["python"],rec["machine"] = platform.python_version(),platform.machine()
        for name in ("numpy","torch","transformers","tokenizers","safetensors"):
            rec["packages"][name] = importlib.metadata.version(name)
        require(all(rec[k] == lock[k] for k in ("python","machine","packages")),
                "ENVIRONMENT_EXACT_VERSIONS")
        require(set(lock["official_class_source_sha256"]) == set(OFFICIAL),
                "ENVIRONMENT_OFFICIAL_ROSTER")
        spec = importlib.util.find_spec("transformers")
        require(spec is not None and spec.origin is not None,"ENVIRONMENT_TRANSFORMERS_SPEC")
        root = Path(spec.origin).resolve().parent
        for key, relative in OFFICIAL.items():
            path = root/relative
            require(path.resolve().is_relative_to(root),"ENVIRONMENT_SOURCE_ESCAPE")
            raw = read(path,131072,rec)
            rec["official_source_files"][key] = {"relative":relative,"bytes":len(raw),
                "sha256":hashlib.sha256(raw).hexdigest()}
            require(rec["official_source_files"][key]["sha256"] == lock["official_class_source_sha256"][key],
                    "ENVIRONMENT_OFFICIAL_SOURCE_PIN")
        require({name:id(sys.modules[name]) if name in sys.modules else None for name in numeric_names} == module_before,
                "ENVIRONMENT_HELPER_CHANGED_NUMERIC_IMPORTS")
        rec["status"] = "matched_readonly_environment_envelope"
        return rec
    except BaseException as error:
        rec["status"] = "failed_before_acquisition"
        rec["error_type"] = type(error).__name__
        rec["error_code"] = str(error) if isinstance(error,ValueError) else None
        raise
    finally:
        rec["wall_seconds_before_return"] = time.monotonic()-started
        rec["cpu_seconds_before_return"] = time.process_time()-cpu
        rec["cost_scope"] = "parent subset; not additive to complete operator self CPU"
