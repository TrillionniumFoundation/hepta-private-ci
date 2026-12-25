"""SOURCE ONLY: fixed source/input closure, small evidence and resource observations."""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

SOURCES = ("full_common.py", "import_policy.py", "worker.py", "launch.py", "checkpoint_http.py",
           "text_loop.py", "PROTOCOL_ZH.md", "RUNTIME_GATE_ZH.md", "EXECUTION_PROTOCOL_ZH.md",
           "BASE_RUNTIME.json", "WHEELS.json", "INPUT_BINDINGS.json",
           "torch_wire.py", "torch_overlay.py", "TORCH_WIRE.json", "TORCH_OVERLAY_PROTOCOL_ZH.md",
           "official_wheels.py", "loaded_closure.py", "native_abi.py", "NATIVE_CLOSURE_PROTOCOL_ZH.md",
           "dependency_preflight.py", "shared_anonymous.py", "provider_cuda_copy.py")
AUDIO_SOURCES = ("audio_input.py", "audio_observer.py", "audio_text_request.py", "audio_owner_binding.py",
                 "audio_mailbox.py", "audio_memory.py", "audio_endpoint.py", "audio_owner_control.py")
FILE_LIMIT, LOG_LIMIT = 134217728, 8388608
PYTHON_SHA = "dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f"


def require(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path, cap=FILE_LIMIT):
    p = Path(path)
    require(p.is_file() and not p.is_symlink(), "ordinary_file_required")
    before = p.stat()
    require(before.st_size <= cap, "bounded_file_identity")
    digest, count = hashlib.sha256(), 0
    with p.open("rb") as handle:
        # Read only the initial length; the unchanged final stat rejects growth.
        for block in iter(lambda: handle.read(min(1 << 20, before.st_size - count)), b""):
            count += len(block)
            require(count <= cap, "growing_file_identity")
            digest.update(block)
    after = p.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) and
            count == before.st_size, "file_changed_during_identity")
    return {"bytes": count, "sha256": digest.hexdigest()}


def read_json(path):
    return json.loads(Path(path).read_text("utf-8"))


def write_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")) + "\n").encode()
    require(len(raw) <= FILE_LIMIT, "evidence_file_bound")
    with Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def inventory(root):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), "ordinary_owned_directory")
    paths = sorted(root.rglob("*"))
    require(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in paths),
            "no_link_or_special_member")
    return {str(p.relative_to(root)): identity(p) for p in paths if p.is_file()}


def source_names(fixed):
    if fixed["schema"] == "hepta.omni.fulltext.freeze.v1":
        return SOURCES
    require(fixed["schema"] == "hepta.omni.audio-owned.freeze.v1", "known_source_profile")
    return SOURCES + AUDIO_SOURCES


def verify(source, inputs, freeze_sha):
    source, inputs = Path(source), Path(inputs)
    frozen = source / "SOURCE_FREEZE.json"
    require(identity(frozen)["sha256"] == freeze_sha, "source_freeze_sha256")
    fixed = read_json(frozen)
    names = source_names(fixed)
    audio = fixed["schema"] == "hepta.omni.audio-owned.freeze.v1"
    require(set(fixed["sources"]) == set(names), "complete_science_source_set")
    observed = inventory(source)
    require(set(observed) == set(names) | {"SOURCE_FREEZE.json"}, "closed_science_directory")
    actual = {name: observed[name] for name in names}
    require(actual == fixed["sources"], "fixed_science_bytes")
    declared = read_json(source / "INPUT_BINDINGS.json")
    require(declared["schema"] == ("hepta.omni.audio-owned.inputs.v1" if audio else "hepta.omni.fulltext.inputs.v1") and
            declared["input_has_checkpoint_tensors"] is False and
            len(declared["files"]) == (31 if audio else 30), "input_declaration")
    got_inputs = inventory(inputs)
    require(got_inputs == declared["files"] == fixed["inputs"], "fixed_complete_input_bytes")
    require(identity(frozen)["sha256"] == freeze_sha, "freeze_stable")
    return {"source_freeze_sha256": freeze_sha, "sources": actual, "inputs": got_inputs}


def environment(capacity=True):
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 13, 18)
            and sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize,
            "fixed_isolated_python")
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "linux_x86_64")
    executable = identity(Path(sys.executable).resolve(), 16 << 20)
    require(executable == {"bytes": 6536120, "sha256": PYTHON_SHA}, "actual_python_identity")
    limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in
              ("RLIMIT_FSIZE", "RLIMIT_AS", "RLIMIT_DATA", "RLIMIT_RSS", "RLIMIT_CPU", "RLIMIT_NOFILE")}
    require(limits["RLIMIT_FSIZE"] == [FILE_LIMIT, FILE_LIMIT], "unchanged_official_fsize")
    mem = {line.split(":")[0]: int(line.split()[1]) * 1024 for line in
           Path("/proc/meminfo").read_text().splitlines()
           if line.split(":")[0] in ("MemAvailable", "MemTotal", "SwapFree", "SwapTotal")}
    available, cgroups = mem["MemAvailable"], {}
    groups = [x.split(":", 2)[2] for x in Path("/proc/self/cgroup").read_text().splitlines()
              if x.startswith("0::")]
    mount = Path("/sys/fs/cgroup")
    group = mount / groups[0].lstrip("/") if len(groups) == 1 else None
    observable = (group is not None and ".." not in Path(groups[0]).parts and group.is_dir())
    if not observable:
        # Retained ordinary Colab reported /../../jupyter-children.
        # Do not traverse outside the mount or claim a cgroup guarantee.
        cgroups["current_scope_unresolved"] = groups
    while observable and group.is_relative_to(mount):
        row = {}
        for name in ("memory.max", "memory.current", "memory.peak"):
            p = group / name
            if p.is_file():
                value = p.read_text().strip()
                row[name] = value if value == "max" else int(value)
        if isinstance(row.get("memory.max"), int):
            require(isinstance(row.get("memory.current"), int), "cgroup_memory_current")
            available = min(available, row["memory.max"] - row["memory.current"])
        cgroups[str(group.relative_to(mount))] = row
        if group == mount:
            break
        group = group.parent
    if capacity:
        require(available >= 6 << 30, "effective_available_cpu_memory")
    return {"executable": executable, "python": sys.version, "platform": platform.platform(),
            "rlimits": limits, "meminfo": mem, "cgroups": cgroups,
            "effective_available_observed": available, "observed_monotonic": time.monotonic(),
            "resource_limits_modified": False, "current_cgroup_observable": observable,
            "hidden_provider_constraints_not_ruled_out": True}


def seal(directory):
    files = inventory(directory)
    require("MANIFEST.json" not in files, "create_only_manifest")
    write_json(Path(directory) / "MANIFEST.json", {"schema": "hepta.omni.fulltext.evidence.v1", "files": files})
    return identity(Path(directory) / "MANIFEST.json")
