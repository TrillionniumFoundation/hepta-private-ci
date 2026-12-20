"""External byte pins, exact source loading and append-free result creation."""

import hashlib
import json
from pathlib import Path
from types import ModuleType

SOURCES = {
    "emitter_ops.py",
    "limb_emitter.py",
    "generate_source.py",
    "source_capsule.py",
    "build.py",
    "native_runtime.py",
    "verify_native.py",
    "protocol.json",
    "CONTRACT.md",
    "README.md",
    "temporal_identification_q8.hepta",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def read_capsule(source, manifest_path, expected_pin, names=None):
    source, manifest_path = Path(source).resolve(), Path(manifest_path).resolve()
    manifest_raw = manifest_path.read_bytes()
    require(
        hashlib.sha256(manifest_raw).hexdigest() == expected_pin,
        "external manifest pin",
    )
    manifest = json.loads(manifest_raw)
    commit = manifest["publication_commit"]
    require(
        isinstance(commit, str)
        and len(commit) == 40
        and all(x in "0123456789abcdef" for x in commit),
        "publication receipt must name a full commit; caller verifies its publication",
    )
    names = SOURCES if names is None else set(names)
    require(set(manifest["files"]) == names, "exact source closure")
    content = {}
    for name in sorted(names):
        require(Path(name).name == name, "flat source name")
        raw = (source / name).read_bytes()
        entry = manifest["files"][name]
        require(
            hashlib.sha256(raw).hexdigest() == entry["sha256"]
            and len(raw) == entry["bytes"],
            "source bytes: " + name,
        )
        content[name] = raw
    return dict(
        root=source,
        manifest=manifest,
        manifest_bytes=manifest_raw,
        pin=expected_pin,
        content=content,
        manifest_path=manifest_path,
    )


def unchanged(capsule):
    require(
        capsule["manifest_path"].read_bytes() == capsule["manifest_bytes"],
        "external manifest changed",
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
    exec(compile(capsule["content"][filename], str(path), "exec"), module.__dict__)
    require(Path(module.__file__).resolve() == path, "loaded module origin")
    return module
