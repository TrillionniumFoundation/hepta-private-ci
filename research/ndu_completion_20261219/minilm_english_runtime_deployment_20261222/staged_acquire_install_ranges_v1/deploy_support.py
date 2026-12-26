"""Bounded local deployment observations; existing caches and environments untouched."""
from hashlib import sha256
from pathlib import Path
import importlib.util
import json
import os
import re
import stat
import sys
import sysconfig
import time
import byte_inputs as io

ROOT = io.ROOT
need = io.require
LIMIT = 2 << 30
RESERVE = 2 << 30

def fresh(path):
    path = Path(path)
    need(path.parent.resolve(strict=True) == path.parent and not path.exists()
         and not path.is_symlink(), "fresh_owned_path:" + str(path))
    path.mkdir(mode=0o700)

def read_json(path, deadline, limit=32 << 20):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate_json_key")
            result[key] = value
        return result
    pin, raw, stamp = io.read_file(path, deadline, limit, keep=True)
    return json.loads(raw, object_pairs_hook=pairs), pin, stamp

def bound_abi(auth, deadline):
    row = auth["abi"]
    path = Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1/observations_v1/ABI.json")
    need(row["path"] == str(path) and row["accepted_by_Root"] is True
         and type(row["H"]) is dict and row["H"].get("exit_code") == 0
         and row["H"].get("complete") is True and row["H"].get("durable") is True
         and row["H"].get("terminal") is True
         and type(row["H"].get("job_id")) is str and row["H"]["job_id"]
         and type(row["H"].get("request_digest")) is str
         and len(row["H"]["request_digest"]) == 64,
         "actual_abi_authority")
    value, pin, stamp = read_json(path, deadline, 65536)
    need(pin == row["pin"] and value["schema"] ==
         "hepta.minilm.cpython314-eligibility-observation.v1"
         and value["eligible_for_fixed_wheel_proposal"] is True
         and value["numeric_epoch_admitted"] is False
         and value["checks"] and all(x is True for x in value["checks"].values()),
         "complete_actual_abi_probe")
    need(value["executable"] == sys.executable == "/usr/bin/python3.14"
         and value["version"] == sys.version and value["prefix"] == sys.prefix
         and value["exec_prefix"] == sys.exec_prefix
         and sys.implementation.name == "cpython" and sys.version_info[:2] == (3, 14)
         and sys.flags.isolated == sys.flags.no_site == 1 and sys.dont_write_bytecode,
         "same_current_cpython314")
    actual, _, meta = io.read_file(Path(sys.executable), deadline, 32 << 20, single=False)
    need(actual == auth["python_pin"], "current_interpreter_full_pin")
    return {"probe": value, "pin": pin, "metadata": stamp,
            "python": {"pin": actual, "metadata": meta}}

def bootstrap_inventory(abi, roots, deadline):
    need(type(roots) is list and 1 <= len(roots) <= 4
         and all(type(p) is str and Path(p).is_absolute() for p in roots),
         "explicit_stdlib_bootstrap_read_roots")
    allowed = [Path(p).resolve(strict=False) for p in roots]
    stdlib = Path(sysconfig.get_path("stdlib")).resolve(strict=True)
    need(all(p == stdlib or stdlib in p.parents or p == Path("/usr/share/python-wheels")
             for p in allowed), "stdlib_or_exact_system_wheels_only")
    def permitted(path):
        return any(path == p or p in path.parents for p in allowed)
    modules, source_text = {}, {}
    for name in ("venv", "ensurepip"):
        spec = importlib.util.find_spec(name)
        expected = abi["probe"]["stdlib_specs"][name]
        need(spec is not None and expected is not None and spec.origin == expected["origin"]
             and type(spec.origin) is str, "actual_stdlib_module:" + name)
        path = Path(spec.origin)
        need(path.is_absolute() and path.resolve(strict=True) == path
             and permitted(path), "only_approved_stdlib_bootstrap_source")
        pin, raw, stamp = io.read_file(path, deadline, 2 << 20, keep=True)
        source_text[name] = raw.decode("utf-8")
        modules[name] = {"path": str(path), "pin": pin, "metadata": stamp}
    # Read the fixed CPython selector's inputs without importing ensurepip.
    # Root also reviews the exact source; installation later verifies pip's version.
    configured = sysconfig.get_config_var("WHEEL_PKG_DIR")
    listed = []
    selected = None
    if configured:
        directory = Path(configured)
        need(directory.is_absolute() and directory.resolve(strict=True) == directory
             and permitted(directory), "explicit_system_wheel_directory")
        with os.scandir(directory) as iterator:
            for entry in iterator:
                io.check_time(deadline)
                need(len(listed) < 256, "system_wheel_directory_entry_cap")
                listed.append(entry.name)
        choices = sorted(n for n in listed if n.startswith("pip-") and n.endswith(".whl"))
        if choices:
            selected = directory / choices[-1]
    if selected is None:
        versions = re.findall(r"""^_PIP_VERSION\s*=\s*['"]([0-9.]+)['"]\s*$""",
                              source_text["ensurepip"], re.MULTILINE)
        need(len(versions) == 1 and 0 < len(versions[0]) <= 64,
             "explicit_local_ensurepip_version")
        version = versions[0]
        selected = Path(modules["ensurepip"]["path"]).parent / "_bundled" / (
            "pip-" + version + "-py3-none-any.whl")
    need(permitted(selected) and selected.resolve(strict=True) == selected
         and selected.name.startswith("pip-") and selected.name.endswith("-py3-none-any.whl"),
         "fixed_existing_local_pip_wheel")
    pin, _, stamp = io.read_file(selected, deadline, 16 << 20)
    for row in modules.values():
        need(io.file_identity(row["path"], deadline, 2 << 20) == row["pin"]
             and list(io.stamp(Path(row["path"]).stat())) == row["metadata"],
             "stable_bootstrap_source")
    return {"schema": "hepta.minilm.local-bootstrap-observation.v1",
            "modules": modules, "configured_wheel_directory": configured,
            "directory_names": sorted(listed), "selected_pip": {
                "path": str(selected), "pin": pin, "metadata": stamp,
                "version": selected.name[len("pip-"):].split("-")[0]},
            "selector_contract": "CPython314_WHEEL_PKG_DIR_then_literal_PIP_VERSION",
            "bootstrap_executed": False}

class Disk:
    def __init__(self):
        self.last_completed_ns = self.last_completed_source = None
        self.free_last_ns = None
        self.free_attempted = 0
        self.free_minimum = None
        self.samples = []
        self.maximum_free_observation_gap_ns = 0

    def check_free(self, deadline, reason, force=False):
        io.check_time(deadline)
        now = time.monotonic_ns()
        if not force and self.free_last_ns is not None and now - self.free_last_ns < 1_000_000_000:
            return
        previous = self.free_last_ns
        self.free_attempted += 1
        value = os.statvfs(ROOT)
        available = value.f_bavail * value.f_frsize
        self.free_last_ns = time.monotonic_ns()
        if previous is not None:
            self.maximum_free_observation_gap_ns = max(
                self.maximum_free_observation_gap_ns, self.free_last_ns - previous)
        self.free_minimum = available if self.free_minimum is None else min(self.free_minimum, available)
        need(available >= RESERVE, "deployment_two_GiB_free_reserve")

    def sample(self, root, deadline, strict=False):
        need(Path(root) == ROOT and ROOT.resolve(strict=True) == ROOT,
             "only_owned_deployment_disk")
        total = count = 0
        def failed(exc):
            if strict or not isinstance(exc, FileNotFoundError):
                raise exc
        for directory, dirs, names in os.walk(ROOT, followlinks=False, onerror=failed):
            io.check_time(deadline)
            for name in list(dirs):
                path = Path(directory) / name
                if path.is_symlink():
                    need(path == ROOT / "venv_v1" / "lib64" and os.readlink(path) == "lib"
                         and path.resolve(strict=True) == ROOT / "venv_v1" / "lib",
                         "only_venv_lib64_alias")
                    dirs.remove(name)
            count += len(dirs)
            for name in names:
                path = Path(directory) / name
                try:
                    st = path.lstat()
                except FileNotFoundError:
                    if strict:
                        raise
                    continue
                need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1
                     and st.st_uid == os.getuid(), "owned_regular_deployment_file")
                count += 1
                total += st.st_size
                need(count <= 30000 and total <= LIMIT, "bounded_owned_deployment_tree")
        self.check_free(deadline, "full_disk_sample", force=True)
        completed = time.monotonic_ns()
        row = {"root": str(ROOT), "bytes": total, "entries": count,
               "complete": True, "completed_ns": completed, "strict": strict}
        self.samples.append(row)
        need(len(self.samples) <= 640, "deployment_sample_cap")
        self.last_completed_ns, self.last_completed_source = completed, row
        return total

    def admit(self, deadline):
        size = self.sample(ROOT, deadline, strict=True)
        fs = os.statvfs(ROOT)
        need(fs.f_bavail * fs.f_frsize >= LIMIT - size + RESERVE,
             "deployment_growth_plus_reserve")

    def report(self):
        return {"limit_bytes": LIMIT, "free_reserve_bytes": RESERVE,
                "samples": self.samples, "free_attempted": self.free_attempted,
                "free_minimum": self.free_minimum,
                "maximum_free_observation_gap_ns": self.maximum_free_observation_gap_ns,
                "continuous_or_exclusive_space_guarantee": False}

def inventory(root, deadline, byte_cap=1 << 30, count_cap=20000):
    root = Path(root)
    result, total = {}, 0
    def failed(exc):
        raise exc
    for directory, dirs, names in os.walk(root, followlinks=False, onerror=failed):
        io.check_time(deadline)
        for name in list(dirs):
            path = Path(directory) / name
            if path.is_symlink():
                need(path == ROOT / "venv_v1" / "lib64" and os.readlink(path) == "lib"
                     and path.resolve(strict=True) == ROOT / "venv_v1" / "lib",
                     "only_final_venv_alias")
                dirs.remove(name)
                result[path.relative_to(root).as_posix()] = {"kind": "symlink", "target": "lib"}
        for name in sorted(names):
            path = Path(directory) / name
            pin, _, stamp = io.read_file(path, deadline, 512 << 20)
            total += pin["bytes"]
            need(total <= byte_cap and len(result) < count_cap, "complete_inventory_cap")
            result[path.relative_to(root).as_posix()] = {"kind": "file", "pin": pin, "metadata": stamp}
    return {"root": str(root), "files": result, "regular_bytes": total, "complete": True}
