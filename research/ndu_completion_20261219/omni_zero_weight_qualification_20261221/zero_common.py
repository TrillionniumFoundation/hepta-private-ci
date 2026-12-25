"""SOURCE ONLY. Byte identities, evidence files and finite environment scope."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

SCHEMA = "hepta.omni.zero-weight-qualification.v1"
SOURCES = ("zero_common.py", "dependency_gate.py", "qualify_zero.py", "owned_run.py", "run_once.py",
           "WHEELS.json", "INPUT_BINDINGS.json", "BASE_RUNTIME.json", "PROTOCOL_ZH.md")
LIMITS = {"wall_seconds": 840, "pip_seconds": 180, "qualification_seconds": 300,
          "file_bytes": 134217728, "output_bytes": 8388608,
          "minimum_available_cpu_bytes": 4294967296, "minimum_free_disk_bytes": 805306368}
PYTHON = (3, 13, 18)

def require(ok, code):
    if not ok:
        raise ValueError(code)

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def identity(path):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), "regular_file_" + str(p))
    st = p.stat()
    return {"bytes": st.st_size, "sha256": sha(p)}

def write_json(path, value):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def checked_under(root, relative):
    p = Path(relative)
    require(not p.is_absolute() and p.parts and all(x not in ("..", ".") for x in p.parts),
            "relative_input_name")
    root = Path(root).resolve(strict=True)
    result = root / p
    for parent in (result, *result.parents):
        if parent == root:
            break
        require(not parent.is_symlink(), "input_symlink")
    require(result.resolve(strict=True).is_relative_to(root), "input_root")
    return result

def verify(source, inputs, freeze_sha):
    source, inputs = Path(source).resolve(strict=True), Path(inputs).resolve(strict=True)
    frozen_path = source / "SOURCE_FREEZE.json"
    require(sha(frozen_path) == freeze_sha, "source_freeze_sha256")
    fixed = read_json(frozen_path)
    require(fixed["schema"] == "hepta.omni.zero-weight-source-freeze.v1" and
            set(fixed["sources"]) == set(SOURCES), "source_inventory")
    actual = {name: identity(source / name) for name in SOURCES}
    require(actual == fixed["sources"], "source_bytes")
    bindings = read_json(source / "INPUT_BINDINGS.json")
    actual_inputs = {name: identity(checked_under(inputs, name)) for name in bindings["files"]}
    require(actual_inputs == bindings["files"], "fixed_input_bytes")
    actual_set = {str(p.relative_to(inputs)) for p in inputs.rglob("*") if p.is_file()}
    require(actual_set == set(actual_inputs), "no_unlisted_input_file")
    require(sha(frozen_path) == freeze_sha, "freeze_changed_during_verification")
    return {"source_freeze_sha256": freeze_sha, "sources": actual, "inputs": actual_inputs}

def environment(require_capacity=True):
    require(sys.flags.optimize == 0, "assertions_enabled")
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == PYTHON,
            "fixed_cpython")
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "fixed_linux_x86_64")
    limit_names = ("RLIMIT_FSIZE", "RLIMIT_AS", "RLIMIT_DATA", "RLIMIT_RSS", "RLIMIT_CPU", "RLIMIT_NOFILE")
    limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in limit_names}
    require(limits["RLIMIT_FSIZE"][0] == LIMITS["file_bytes"], "unchanged_research_file_limit")
    mem = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        name, rest = line.split(":", 1)
        if name in ("MemAvailable", "MemTotal", "SwapFree", "SwapTotal"):
            mem[name] = int(rest.split()[0]) * 1024
    cg, available = {}, mem.get("MemAvailable", 0)
    self_cgroup = Path("/proc/self/cgroup").read_text().splitlines()
    v2 = [line.split(":", 2)[2] for line in self_cgroup if line.startswith("0::")]
    mount = Path("/sys/fs/cgroup")
    if len(v2) == 1 and mount.is_dir():
        group = mount / v2[0].lstrip("/")
        if not group.is_dir() and v2[0] != "/":
            cg["unresolved_current_group"] = v2[0]
        else:
            while group.is_relative_to(mount):
                values = {}
                for name in ("memory.max", "memory.current", "memory.peak"):
                    p = group / name
                    if p.exists():
                        value = p.read_text().strip()
                        values[name] = value if value == "max" else int(value)
                cg[str(group.relative_to(mount))] = values
                if isinstance(values.get("memory.max"), int):
                    require(isinstance(values.get("memory.current"), int), "cgroup_current_missing")
                    available = min(available, values["memory.max"] - values["memory.current"])
                if group == mount:
                    break
                group = group.parent
    else:
        cg["v2_memory_observation_unavailable"] = True
    if require_capacity:
        require(available >= LIMITS["minimum_available_cpu_bytes"], "zero_weight_available_cpu_memory")
    return {"python": sys.version, "executable": identity(Path(sys.executable).resolve()),
            "platform": platform.platform(), "rlimits": limits, "meminfo": mem,
            "current_cgroup_observation": cg, "effective_available_observed": available,
            "unobserved_provider_or_nested_constraints_not_ruled_out": True,
            "resource_limits_modified": False, "observed_monotonic": time.monotonic()}

def manifest(directory):
    directory = Path(directory)
    files = {str(p.relative_to(directory)): identity(p) for p in sorted(directory.rglob("*"))
             if p.is_file() and p != directory / "MANIFEST.json"}
    write_json(directory / "MANIFEST.json", {"schema": SCHEMA + ".manifest", "files": files})
    return identity(directory / "MANIFEST.json")

def check_manifest(directory):
    directory = Path(directory)
    fixed = read_json(directory / "MANIFEST.json")["files"]
    actual = {str(p.relative_to(directory)): identity(p) for p in sorted(directory.rglob("*"))
              if p.is_file() and p != directory / "MANIFEST.json"}
    require(actual == fixed, "complete_output_manifest")
    return identity(directory / "MANIFEST.json")
