"""Externally pinned source bytes and exclusive result creation for native IV."""

import hashlib
import json
from pathlib import Path
from types import ModuleType

SOURCES = {
    "emitter_ops.py",
    "small_limbs.py",
    "wide_products.py",
    "iv_entry.py",
    "generate_source.py",
    "source_capsule.py",
    "compiler_gate.py",
    "build.py",
    "native_runtime.py",
    "verify_native.py",
    "protocol.json",
    "CONTRACT.md",
    "README.md",
    "temporal_iv_w_q8.hepta",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def read_capsule(source, manifest_path, expected_pin, names=None):
    source, manifest_path = Path(source).resolve(), Path(manifest_path).resolve()
    manifest_raw = manifest_path.read_bytes()
    require(
        hashlib.sha256(manifest_raw).hexdigest() == expected_pin,
        "external source manifest pin",
    )
    manifest = json.loads(manifest_raw)
    require(isinstance(manifest, dict), "manifest object")
    commit = manifest.get("publication_commit")
    require(
        isinstance(commit, str)
        and len(commit) == 40
        and all(c in "0123456789abcdef" for c in commit),
        "full publication commit; caller independently verifies publication",
    )
    names = SOURCES if names is None else set(names)
    require(
        isinstance(manifest.get("files"), dict) and set(manifest["files"]) == names,
        "exact source closure",
    )
    content = {}
    for name in sorted(names):
        require(Path(name).name == name, "flat source filename")
        raw, entry = (source / name).read_bytes(), manifest["files"][name]
        require(
            isinstance(entry, dict)
            and type(entry.get("bytes")) is int
            and hashlib.sha256(raw).hexdigest() == entry.get("sha256")
            and len(raw) == entry["bytes"],
            "source bytes: " + name,
        )
        content[name] = raw
    return {
        "root": source,
        "manifest": manifest,
        "manifest_bytes": manifest_raw,
        "manifest_path": manifest_path,
        "pin": expected_pin,
        "content": content,
    }


def unchanged(capsule):
    require(
        capsule["manifest_path"].read_bytes() == capsule["manifest_bytes"],
        "external source manifest changed",
    )
    for name, raw in capsule["content"].items():
        require((capsule["root"] / name).read_bytes() == raw, "source changed: " + name)


def snapshot(capsule, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in capsule["content"].items():
        (output / name).write_bytes(raw)


def load(capsule, filename, name):
    path = capsule["root"] / filename
    module = ModuleType(name)
    module.__file__ = str(path)
    exec(compile(capsule["content"][filename], str(path), "exec"), module.__dict__)  # noqa: S102 -- compile exact externally verified bytes
    require(Path(module.__file__).resolve() == path, "loaded source origin")
    return module
