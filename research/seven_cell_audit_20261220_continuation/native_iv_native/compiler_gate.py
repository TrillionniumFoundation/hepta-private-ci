"""Track actual compiler imports against the fixed Git revision, including lazy ones."""

import hashlib
import subprocess
import sys
from pathlib import Path

REVISION = "ef784f65c50bcc3c72ffffbb715caadcf0f96b44"
BOOTSTRAP_SHA = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"
DRIVER_SHA = "09160d19c49d537af90df8f22e9649699e5b40f8bcade96556c4ed5cc62c800d"


def command(root, *argv):
    return subprocess.check_output(argv, cwd=root)


def clean_revision(root):
    if command(root, "git", "rev-parse", "HEAD").decode().strip() != REVISION:
        raise ValueError("compiler revision")
    if command(root, "git", "status", "--porcelain").strip():
        raise ValueError("compiler tracked/untracked source changed")


def prepare(root, bootstrap, cache_prefix):
    root, bootstrap = Path(root).resolve(), Path(bootstrap).resolve()
    clean_revision(root)
    raw = bootstrap.read_bytes()
    if len(raw) != 679927 or hashlib.sha256(raw).hexdigest() != BOOTSTRAP_SHA:
        raise ValueError("qualified B3 bootstrap bytes")
    driver = (root / "tools/qualify_hia_selfhost.py").read_bytes()
    if hashlib.sha256(driver).hexdigest() != DRIVER_SHA:
        raise ValueError("compiler driver bytes")
    if any(
        name in ("hepta", "tools") or name.startswith(("hepta.", "tools."))
        for name in sys.modules
    ):
        raise ValueError("fresh compiler process required")
    cache_prefix = Path(cache_prefix).resolve()
    if cache_prefix.exists():
        raise ValueError("fresh import-cache namespace required")
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(cache_prefix)
    sys.path.insert(0, str(root))
    return raw


def loaded_sources(root, snapshot=None):
    """Call after assembly AND after native compilation to include late imports."""
    root = Path(root).resolve()
    clean_revision(root)
    records = {}
    for name, module in tuple(sys.modules.items()):
        if not (name in ("hepta", "tools") or name.startswith(("hepta.", "tools."))):
            continue
        filename = getattr(module, "__file__", None)
        if filename is None:
            paths = list(getattr(module, "__path__", []))
            if (
                name != "tools"
                or not paths
                or any(not Path(p).resolve().is_relative_to(root) for p in paths)
            ):
                raise ValueError("unexpected compiler namespace origin: " + name)
            continue
        path = Path(filename).resolve()
        if not path.is_relative_to(root) or path.suffix != ".py":
            raise ValueError("actual compiler module origin: " + name)
        relative = path.relative_to(root).as_posix()
        raw = path.read_bytes()
        pinned = command(root, "git", "show", REVISION + ":" + relative)
        if raw != pinned:
            raise ValueError(
                "loaded compiler source differs from Git blob: " + relative
            )
        record = records.setdefault(
            relative,
            {
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "modules": [],
            },
        )
        record["modules"].append(name)
        if snapshot is not None:
            output = Path(snapshot) / relative
            if output.exists():
                if output.read_bytes() != raw:
                    raise ValueError("compiler snapshot changed")
            else:
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(raw)
    for record in records.values():
        record["modules"].sort()
    return records
