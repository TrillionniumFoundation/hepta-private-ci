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
