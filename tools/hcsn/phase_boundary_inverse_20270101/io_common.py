"""File identities and immutable upstream imports for the phase cold consumer."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import types


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def read_json(path):
    raw = Path(path).read_bytes()
    def reject(text):
        raise ValueError("nonfinite JSON value: " + text)
    return json.loads(raw, object_pairs_hook=unique_pairs, parse_constant=reject)


def write_new(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else canonical(value)
    with path.open("xb") as handle:
        handle.write(raw)
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}


def load_upstream(source_root):
    """Import exact source bytes without replacing any production installation."""
    root = Path(source_root).resolve()
    module_root = root / "tools/hcsn/phase_type_stem_20270101"
    expected = {
        "model.py": "1359527c40dabc4d2aab06b4dd2d1ff5e726154f",
        "independent_oracle.py": "7c3974c41c83a6e8004fb4e4bf63b354db8d0dd9",
        "qualify.py": "8628396492335499d1ad21d01c731bda157079c1",
    }
    for name, wanted in expected.items():
        if git_blob((module_root / name).read_bytes()) != wanted:
            raise ValueError("upstream Git blob mismatch: " + name)
    package = types.ModuleType("frozen_phase_source")
    package.__path__ = [str(module_root)]
    sys.modules["frozen_phase_source"] = package
    model = importlib.import_module("frozen_phase_source.model")
    oracle = importlib.import_module("frozen_phase_source.independent_oracle")
    qualify = importlib.import_module("frozen_phase_source.qualify")
    return model, oracle, qualify


def process_identity():
    return {"pid": os.getpid(), "parent_pid": os.getppid(),
            "python": sys.version, "executable": sys.executable}
