"""Metadata-only original identity observation. Never imports candidate/compiler."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time

ROOT = Path(__file__).resolve().parent
CANDIDATE = ROOT.parent / "candidate-v1"
MANIFEST_SHA = "25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
COMPILER = Path("/home/qian-qi/hepta-seven-cell-4f93-ordinary26/compiler_source")
BOOTSTRAP = COMPILER.parent / "compiler_bootstrap_round3/B3.image.bin"
RECOVERY = COMPILER.parent / "compiler_bootstrap_round3/RECOVERY_BUILD_RESULT.json"
RECOVERY_SHA = "785f230c6c259db086d93242549bb21e2658496413d4fd770e9995e80e6f1fda"
BOOTSTRAP_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
RENDER_OUTPUT = ROOT.parent / "render-once-v1"
RENDER_CACHE_PREFIX = ROOT / "render-empty-cache-prefix-v1"
OVERRIDE_KEYS = ("LD_PRELOAD", "LD_LIBRARY_PATH", "PYTHONHOME", "PYTHONPATH",
                 "PYTHONOPTIMIZE", "PYTHONPYCACHEPREFIX", "PYTHONINSPECT", "PYTHONSTARTUP")


def require(value, label):
    if not value:
        raise ValueError(label)


def identity(path, limit=16 << 20):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= limit,
            "bounded regular original " + str(path))
    for parent in path.parents:
        require(not parent.is_symlink(), "no symlink parent " + str(parent))
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        require((opened.st_dev, opened.st_ino) == (before.st_dev, before.st_ino), "same opened original")
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    after = path.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(fields(before) == fields(after), "original changed while hashing")
    return {"path": str(path), "bytes": before.st_size, "sha256": digest.hexdigest(),
            "device": before.st_dev, "inode": before.st_ino,
            "mtime_ns": before.st_mtime_ns, "ctime_ns": before.st_ctime_ns}


def put(name, value):
    data = (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()
    path = ROOT / name
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def observe():
    require(__debug__ and platform.system() == "Linux" and platform.machine() == "x86_64",
            "metadata host profile")
    manifest_pin = identity(CANDIDATE / "SOURCE_MANIFEST_V1.json")
    require(manifest_pin["sha256"] == MANIFEST_SHA, "source manifest")
    manifest = json.loads((CANDIDATE / "SOURCE_MANIFEST_V1.json").read_bytes())
    require(manifest["total_files"] == len(manifest["source_files"]) == 23, "23 source files")
    source_before = {}
    directories = set()
    for item in manifest["source_files"]:
        relative = Path(item["path"])
        require(not relative.is_absolute() and ".." not in relative.parts, "relative source path")
        path = CANDIDATE / relative
        actual = identity(path)
        require(actual["bytes"] == item["bytes"] and actual["sha256"] == item["sha256"], "candidate source")
        source_before[str(relative)] = actual
        if path.suffix == ".py":
            directories.add(path.parent)
    recovery_pin = identity(RECOVERY)
    require(recovery_pin["sha256"] == RECOVERY_SHA, "original recovery receipt")
    recovery = json.loads(RECOVERY.read_bytes())
    require(recovery["status"] == "PASS"
            and recovery["compiler_revision"] == "ef784f65c50bcc3c72ffffbb715caadcf0f96b44",
            "original compiler recovery")
    mapping = recovery["source_manifest"]
    require(type(mapping) is dict and len(mapping) == 254, "complete254 compiler files")
    compiler_before = {}
    for name, expected in mapping.items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts, "relative compiler source")
        path = COMPILER / relative
        actual = identity(path)
        require(actual["sha256"] == expected, "compiler original " + name)
        compiler_before[name] = actual
        if path.suffix == ".py":
            directories.add(path.parent)
    bootstrap = identity(BOOTSTRAP)
    require(bootstrap["bytes"] == 679927 and bootstrap["sha256"] == BOOTSTRAP_SHA, "original B3 image")
    python = identity(Path(sys.executable).resolve())
    present_caches = []
    for directory in sorted(directories):
        cache = directory / "__pycache__"
        if cache.exists() or cache.is_symlink():
            state = cache.lstat()
            present_caches.append({"path": str(cache), "mode": state.st_mode,
                                   "mtime_ns": state.st_mtime_ns, "note": "not read, deleted or imported"})
    require(not RENDER_OUTPUT.exists() and not RENDER_OUTPUT.is_symlink(), "future render output absent")
    require(not RENDER_CACHE_PREFIX.exists() and not RENDER_CACHE_PREFIX.is_symlink(),
            "future render cache prefix absent")
    for relative, before in source_before.items():
        require(identity(CANDIDATE / relative) == before, "candidate changed after observation")
    for relative, before in compiler_before.items():
        require(identity(COMPILER / relative) == before, "compiler changed after observation")
    require(identity(RECOVERY) == recovery_pin and identity(BOOTSTRAP) == bootstrap, "recovery/B3 drift")
    source_pin = put("SOURCE_IDENTITIES.json", source_before)
    compiler_pin = put("COMPILER_IDENTITIES.json", compiler_before)
    return {"status": "PASS_METADATA_ONLY", "source_manifest": manifest_pin,
            "source_files": source_pin, "source_count": 23,
            "compiler_files": compiler_pin, "compiler_count": 254,
            "bootstrap": bootstrap, "recovery": recovery_pin, "python": python,
            "python_version": sys.version, "python_executable_text": sys.executable,
            "observer_pycache_prefix": sys.pycache_prefix, "dont_write_bytecode": sys.dont_write_bytecode,
            "override_keys_nonempty": [k for k in OVERRIDE_KEYS if os.environ.get(k)],
            "existing_source_cache_directories": present_caches,
            "render_output": str(RENDER_OUTPUT), "render_output_absent": True,
            "render_cache_prefix": str(RENDER_CACHE_PREFIX), "render_cache_prefix_absent": True,
            "render_cache_control": "Actual R1 must use -I -S -B -X pycache_prefix=<new empty prefix>. Existing source caches remain untouched.",
            "limits": {n: list(resource.getrlimit(getattr(resource, "RLIMIT_" + n)))
                       for n in ("CPU", "AS", "STACK", "FSIZE", "NOFILE", "CORE")},
            "script": identity(Path(__file__).resolve()),
            "actual_new_execution": {"candidate_import": 0, "compiler_import": 0, "render": 0,
                                    "assembler": 0, "B3": 0, "application": 0, "Rust": 0, "formal_data": 0}}


if __name__ == "__main__":
    start = time.monotonic_ns()
    try:
        value = observe()
    except BaseException as error:
        import traceback
        put("METADATA_FAILURE.json", {"status": "FAIL_METADATA_ONLY", "error": repr(error),
                                     "traceback": traceback.format_exc(),
                                     "wall_ns": time.monotonic_ns() - start})
        raise
    value["wall_ns"] = time.monotonic_ns() - start
    receipt = put("METADATA_RESULT.json", value)
    print(json.dumps(receipt))
