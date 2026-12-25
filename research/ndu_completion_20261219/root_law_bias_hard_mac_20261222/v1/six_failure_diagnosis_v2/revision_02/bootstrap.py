"""Pinned stdlib and source admission for one saved-data diagnostic; never dispatches a child."""
import sys
import time
STARTED = (time.monotonic_ns(), time.process_time_ns())
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parent
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
COST = dict(source_reads=0, source_bytes=0, runtime_reads=0, runtime_bytes=0)
CLOSING = False


def need(ok, name):
    if not ok:
        raise ValueError(name)


def checkpoint():
    need(time.monotonic_ns() - STARTED[0] < (895 if CLOSING else 870) * 1000000000,
         "metadata_cooperative_deadline")


def read(path, pin=None, runtime=False):
    checkpoint()
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
         and (before.st_nlink >= 1 if runtime else before.st_nlink == 1)
         and before.st_size <= (1 << 24 if runtime else 1 << 22), "ordinary_pinned_file")
    prefix, cap, count = ("runtime", 1 << 26, 320) if runtime else ("source", 1 << 25, 128)
    need(COST[prefix + "_reads"] < count and COST[prefix + "_bytes"] + before.st_size + 1 <= cap,
         "reserved_metadata_read")
    COST[prefix + "_reads"] += 1
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        need(all(getattr(before, k) == getattr(opened, k) for k in FIELDS), "same_opened_metadata_file")
        raw = stream.read(before.st_size + 1)
        COST[prefix + "_bytes"] += len(raw)
        ended = os.fstat(stream.fileno())
    after = path.lstat()
    need(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k) ==
         getattr(ended, k) for k in FIELDS), "stable_complete_metadata_read")
    observed = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    need(pin is None or observed == pin, "metadata_complete_identity")
    return raw, observed


def document(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(type(key) is str and key not in out, "unique_metadata_JSON_key")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("nonfinite_metadata_JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def verify_source(expected):
    raw, pin = read(ROOT / "SOURCE_FREEZE.json")
    need(pin["sha256"] == expected, "explicit_source_freeze_binding")
    freeze = document(raw)
    need(freeze["schema"] == "hepta.six-failure.diagnostic-source.v1", "diagnostic_source_schema")
    members = set(freeze["files"]) | {"SOURCE_FREEZE.json"}
    actual = set()
    for path in ROOT.rglob("*"):
        info = path.lstat()
        need(not stat.S_ISLNK(info.st_mode), "no_source_symlink")
        if stat.S_ISREG(info.st_mode):
            actual.add(str(path.relative_to(ROOT)))
        else:
            need(stat.S_ISDIR(info.st_mode), "ordinary_source_tree")
    need(actual == members, "closed_complete_source_inventory")
    for name, identity in sorted(freeze["files"].items()):
        need(not Path(name).is_absolute() and ".." not in Path(name).parts, "safe_source_member")
        read(ROOT / name, identity)
    return freeze


def verify_runtime(catalog):
    need(catalog["schema"] == "hepta.hard-mac.stdlib-runtime.v1"
         and catalog["interpreter"] == "/usr/bin/python3.14"
         and str(Path(sys.executable).resolve()) == catalog["interpreter"]
         and list(sys.version_info[:3]) == catalog["python_version"]
         and len(catalog["files"]) == 158, "fixed_actual_158_runtime")
    for path, pin in sorted(catalog["files"].items()):
        read(path, pin, True)


def module_gate(catalog, source):
    allowed = set(catalog["files"]) | {str(ROOT / n) for n in source["files"]}
    for name, module in list(sys.modules.items()):
        spec = getattr(module, "__spec__", None)
        value = getattr(spec, "origin", None) or getattr(module, "__file__", None)
        if value is None or value in ("built-in", "frozen"):
            continue
        path = Path(value).resolve()
        if path.suffix == ".pyc":
            path = Path(importlib.util.source_from_cache(str(path))).resolve()
        need(str(path) in allowed, "imported_module_in_frozen_diagnostic_closure:" + name)


def run():
    need(__debug__ and len(sys.argv) == 2 and sys.flags.isolated == 1
         and sys.flags.no_site == 1 and sys.dont_write_bytecode is True,
         "fixed_isolated_unoptimized_diagnostic_entry")
    expected = sys.argv[1]
    need(len(expected) == 64 and all(c in "0123456789abcdef" for c in expected), "expected_freeze_SHA")
    source = verify_source(expected)
    catalog = document(read(ROOT / "RUNTIME_BINDINGS.json", source["files"]["RUNTIME_BINDINGS.json"])[0])
    inputs = document(read(ROOT / "FIXED_INPUTS.json", source["files"]["FIXED_INPUTS.json"])[0])
    need(sys.pycache_prefix == inputs["output"] + "/fresh_pycache"
         and not Path(sys.pycache_prefix).exists(), "fresh_ignored_pycache_location")
    verify_runtime(catalog)
    sys.path.insert(0, str(ROOT / "source"))
    import diagnosis_run
    module_gate(catalog, source)
    def final_metadata():
        need(verify_source(expected) == source, "final_complete_source_unchanged")
        verify_runtime(catalog)
        module_gate(catalog, source)
    return diagnosis_run.main(inputs, STARTED, COST, final_metadata)


if __name__ == "__main__":
    raise SystemExit(run())
