"""Fixed stdlib first gate. No payload import before complete flat-source SHA checks."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-exact-f64-simplex-q52-native-282018167c22-v1")
SOURCE = ROOT/"source_v1"
OBS = {"opens": 0, "requested_bytes": 0, "returned_bytes": 0, "files": {}}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_uid,
            s.st_gid, s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read(path, cap):
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_bootstrap_file")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= cap,
         "bounded_single_link_bootstrap")
    OBS["opens"] += 1
    OBS["requested_bytes"] += before.st_size+1
    need(OBS["opens"] <= 68 and OBS["requested_bytes"] <= 16 << 20, "bootstrap_IO_cap")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "bootstrap_open_identity")
        raw = stream.read(before.st_size+1)
        OBS["returned_bytes"] += len(raw)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
             "whole_bootstrap_read")
    need(stamp(path.lstat()) == stamp(before), "bootstrap_after_identity")
    pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    OBS["files"][str(path)] = {"pin": pin, "metadata": list(stamp(before))}
    return raw, pin


def main():
    need(len(sys.argv) == 3, "fixed_freeze_and_AUTH_pins")
    freeze_sha, auth_sha = sys.argv[1:]
    need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
         sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little"
         and sys.executable == "/usr/bin/python3.14", "isolated_fixed_startup")
    raw, freeze_pin = read(SOURCE/"SOURCE_FREEZE.json", 65536)
    need(freeze_pin["sha256"] == freeze_sha, "Root_selected_freeze")
    freeze = json.loads(raw)
    need(freeze["schema"] == "hepta.q52-native.source-freeze.v1"
         and freeze["source_root"] == str(SOURCE) and len(freeze["files"]) <= 32,
         "fixed_Q52_source")
    actual = list(SOURCE.iterdir())
    need(len(actual) <= 33 and {p.name for p in actual} ==
         set(freeze["files"]) | {"SOURCE_FREEZE.json"}, "exact_source_inventory")
    syntax = []
    for name, pin in sorted(freeze["files"].items()):
        need(Path(name).name == name, "flat_fixed_basename")
        raw, observed = read(SOURCE/name, 4 << 20)
        need(observed == pin, "frozen_source_SHA:" + name)
        if name.endswith(".py"):
            compile(raw, str(SOURCE/name), "exec", dont_inherit=True)
            syntax.append(name)
    _, pin = read(ROOT/"AUTH_v1.json", 65536)
    need(pin["sha256"] == auth_sha, "Root_selected_AUTH")
    OBS["compile_only_source_names"] = syntax
    sys.path.insert(0, str(SOURCE))
    module = importlib.import_module("run_q52_native")
    return module.main(freeze, freeze_pin, auth_sha, OBS)


if __name__ == "__main__":
    try:
        status = main()
    except BaseException as exc:
        print(json.dumps({"schema": "hepta.q52-native.bootstrap-failure.v1",
            "first_error": {"type": type(exc).__name__, "message": str(exc)},
            "bootstrap": OBS, "candidate_started_by_bootstrap": False},
            sort_keys=True, separators=(",", ":"), allow_nan=False))
        raise
    raise SystemExit(status)
