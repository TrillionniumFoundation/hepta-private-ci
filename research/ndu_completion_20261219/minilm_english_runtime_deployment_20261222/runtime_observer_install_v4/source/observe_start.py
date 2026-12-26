"""Fixed first gate for one Owner and one zero-forward MiniLM load observation."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4")
SOURCE = ROOT / "source_v1"
BOOT = {"started_monotonic": time.monotonic(), "opens": 0, "requested_bytes": 0, "returned_bytes": 0,
        "files": {}, "cleanup_errors": []}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def stamp(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, s.st_mtime_ns, s.st_ctime_ns)


def read(path, cap):
    need(time.monotonic() < BOOT_DEADLINE and path.is_absolute()
         and path.resolve(strict=True) == path, "canonical_bootstrap_input")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
         and 0 <= before.st_size <= cap, "ordinary_bounded_bootstrap_input")
    BOOT["opens"] += 1
    BOOT["requested_bytes"] += before.st_size + 1
    need(BOOT["opens"] <= 36 and BOOT["requested_bytes"] <= 8 << 20,
         "bootstrap_complete_IO_cap")
    stream, primary = None, None
    try:
        stream = os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")
        need(stamp(os.fstat(stream.fileno())) == stamp(before), "boot_open_identity")
        raw = stream.read(before.st_size + 1)
        BOOT["returned_bytes"] += len(raw)
        need(len(raw) == before.st_size and stamp(os.fstat(stream.fileno())) == stamp(before),
             "complete_bootstrap_read")
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as exc:
                BOOT["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
                if primary is None:
                    raise
    need(stamp(path.lstat()) == stamp(before), "boot_after_identity")
    pin = {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
    BOOT["files"][str(path)] = {"pin": pin, "metadata": list(stamp(before))}
    return raw, pin


def decode(raw):
    def pairs(items):
        result = {}
        for name, value in items:
            need(name not in result, "unique_bootstrap_JSON_keys")
            result[name] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def main():
    need(len(sys.argv) == 5 and sys.argv[1] == "--stage"
         and sys.argv[2] in ("observe", "numeric") and sys.argv[3] == "--auth-sha256",
         "fixed_observation_stage_and_AUTH_pin")
    mode, auth_sha = sys.argv[2], sys.argv[4]
    need(Path(__file__) == SOURCE / "observe_start.py", "fixed_entry_path")
    need(__debug__ and sys.flags.isolated == sys.flags.no_site ==
         sys.flags.dont_write_bytecode == 1 and sys.byteorder == "little",
         "isolated_no_site_no_bytecode_little_endian")
    raw, auth_pin = read(ROOT / "transport_v1/AUTH.observe.json", 65536)
    need(auth_pin["sha256"] == auth_sha, "Root_selected_observation_AUTH")
    auth = decode(raw)
    need(auth["schema"] == "hepta.minilm.runtime-observation-authority.v4"
         and auth["approved"] is True and auth["source"] == str(SOURCE)
         and auth["output"] == str(ROOT / "run_v1")
         and auth["numeric_epoch_admitted"] is False, "Root_explicit_observation_only")
    raw, freeze_pin = read(SOURCE / "SOURCE_FREEZE.json", 65536)
    need(freeze_pin == auth["source_freeze"], "approved_complete_source_freeze")
    freeze = decode(raw)
    need(freeze["schema"] == "hepta.minilm.runtime-observer-freeze.v1"
         and freeze["source_root"] == str(SOURCE)
         and 1 <= len(freeze["files"]) <= 32, "fixed_source_scope")
    for name, pin in sorted(freeze["files"].items()):
        path = PurePosixPath(name)
        need(not path.is_absolute() and str(path) == name and "\\" not in name
             and all(x not in ("", ".", "..", ".git") for x in path.parts),
             "safe_source_member")
        _, actual = read(SOURCE / name, 2 << 20)
        need(actual == pin, "whole_source_before_import:" + name)
    need(not BOOT["cleanup_errors"], "bootstrap_handles_closed")
    sys.path.insert(0, str(SOURCE))
    module = importlib.import_module("observe_numeric" if mode == "numeric" else "run_observe")
    return module.main(auth, auth_pin, freeze, freeze_pin, BOOT)


if __name__ == "__main__":
    BOOT_DEADLINE = BOOT["started_monotonic"] + 30
    raise SystemExit(main())
