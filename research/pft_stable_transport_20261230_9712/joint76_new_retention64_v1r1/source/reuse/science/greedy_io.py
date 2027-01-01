"""Identity and append-only evidence helpers; no model imports."""
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import platform


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    data = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True,
                       allow_nan=False) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def read_bound(path, expected):
    if sha(path) != expected:
        raise ValueError("bound_file_sha256_mismatch")
    return json.loads(Path(path).read_text())


def array_sha(array):
    return hashlib.sha256(array.tobytes(order="C")).hexdigest()


def array_record(array):
    return {"shape": list(array.shape), "dtype": str(array.dtype),
            "bytes": int(array.nbytes), "sha256": array_sha(array)}


def file_record(path):
    path = Path(path)
    return {"path": path.name, "bytes": path.stat().st_size, "sha256": sha(path)}


def verify_roster(root, manifest, required=(), allow_symlink=False):
    root = Path(root)
    found = {}
    for entry in manifest["files"]:
        rel = Path(entry["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel) in found:
            raise ValueError("invalid_or_duplicate_roster_path")
        path = root / rel
        if (path.is_symlink() and not allow_symlink) or not path.is_file():
            raise ValueError("roster_file_missing_or_symlink")
        if path.stat().st_size != entry["bytes"] or sha(path) != entry["sha256"]:
            raise ValueError("roster_file_identity_mismatch")
        found[str(rel)] = entry["sha256"]
    if not set(required).issubset(found):
        raise ValueError("executing_source_not_covered")
    return found


def software_identity(model_class, tokenizer_class, config_class):
    packages = ("numpy", "torch", "transformers", "tokenizers", "safetensors")
    sources, aliases = {}, {}
    for requested, cls in (("GPTNeoXForCausalLM", model_class),
                           ("GPTNeoXTokenizerFast", tokenizer_class),
                           ("GPTNeoXConfig", config_class)):
        resolved = cls.__module__ + "." + cls.__name__
        digest = sha(inspect.getfile(cls))
        sources[resolved] = digest
        aliases["transformers." + requested] = {"resolved_class": resolved,
                                                "source_sha256": digest}
    return {"python": platform.python_version(), "machine": platform.machine(),
            "packages": {p: importlib.metadata.version(p) for p in packages},
            "official_class_source_sha256": sources,
            "requested_official_aliases": aliases}


def source_module_bindings(root, modules):
    root = Path(root).resolve()
    result = {}
    for module, filename in modules:
        expected = root / filename
        if Path(module.__file__).resolve() != expected:
            raise ValueError("executing_module_outside_sealed_source")
        spec = getattr(module, "__spec__", None)
        origin = getattr(spec, "origin", None)
        if origin is not None and Path(origin).resolve() != expected:
            raise ValueError("executing_module_origin_outside_sealed_source")
        result[filename] = sha(expected)
    return result


def append_event(path, event):
    line = json.dumps(event, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
    with Path(path).open("a", encoding="utf-8") as stream:
        stream.write(line)
        stream.flush()


def sanitized_error(error):
    message = str(error)
    safe = isinstance(error, (ValueError, AssertionError)) and len(message) < 160 and "/" not in message
    return {"type": type(error).__name__,
            "reason": message if safe else "see_private_controller_log"}
