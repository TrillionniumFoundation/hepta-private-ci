#!/usr/bin/env python3
"""Create-only local private diagnostic inputs. No compile/import/cloud operation."""
import sys
import time
START = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path("/home/qian-qi/.cache/ndu-colab-loaded-origin-probe-282018-v1")
FINAL = False
CREATED = False
ROOT_ID = None
IO = {"opens": 0, "closes": 0, "read_bytes": 0, "written_bytes": 0}
RESULT = {"schema": "hepta.colab-loaded-origin-prepare.v1", "complete": False,
          "first_error": None, "late_errors": [], "files": {}, "compiles": 0,
          "cloud_calls": 0, "provider_imports": 0, "science_calls": 0}


def need(value, rule):
    if not value:
        raise ValueError(rule)


def tick():
    need(time.monotonic() - START <= (55 if FINAL else 45), "fixed prepare clock")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def meta(v):
    return [v.st_dev, v.st_ino, v.st_mode, v.st_uid, v.st_gid, v.st_nlink,
            v.st_size, str(v.st_mtime_ns), str(v.st_ctime_ns)]


def same_root():
    value = ROOT.stat()
    need(ROOT.resolve(strict=True) == ROOT and stat.S_ISDIR(value.st_mode)
         and (value.st_dev, value.st_ino) == ROOT_ID, "same fresh private directory")


def read(name, expected):
    tick()
    same_root()
    path = ROOT / name
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    IO["opens"] += 1
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_uid == os.geteuid() and not before.st_mode & 0o077
             and before.st_size == expected["bytes"] <= 262144, "private source identity")
        raw = b""
        while True:
            tick()
            part = os.read(fd, min(65536, expected["bytes"] - len(raw) + 1))
            raw += part
            IO["read_bytes"] += len(part)
            need(len(raw) <= expected["bytes"] and IO["read_bytes"] <= 2 << 20,
                 "bounded whole materialized read")
            if not part:
                break
        after, named = os.fstat(fd), path.lstat()
        need(meta(before) == meta(after) == meta(named) and pin(raw) == expected,
             "complete source bytes and metadata")
        return {"pin": expected, "metadata": meta(after)}
    finally:
        os.close(fd)
        IO["closes"] += 1


def write(name, raw):
    tick()
    same_root()
    need(Path(name).name == name and name not in ("", ".", "..")
         and 0 < len(raw) <= 262144, "bounded flat new member")
    path = ROOT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    IO["opens"] += 1
    try:
        pos = 0
        while pos < len(raw):
            tick()
            count = os.write(fd, raw[pos:pos + 65536])
            need(count > 0, "positive prepare write")
            pos += count
            IO["written_bytes"] += count
            need(IO["written_bytes"] <= 1 << 20, "prepare write cap")
        os.fsync(fd)
    finally:
        os.close(fd)
        IO["closes"] += 1
    return read(name, pin(raw))


code = 1
receipt_pin = None
try:
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
         and len(sys.argv) == 2, "isolated fixed prepare")
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    need(0 < len(raw) <= 1 << 20 and hashlib.sha256(raw).hexdigest() == sys.argv[1],
         "whole reviewed prepare input")
    config = json.loads(raw)
    RESULT["config_pin"] = pin(raw)
    need(config["schema"] == "hepta.colab-loaded-origin-prepare-input.v1"
         and config["root"] == str(ROOT) and len(config["files"]) == 8,
         "eight fixed new local members")
    expected_names = {"loaded_origin_probe.py", "probe.json", "private-input-manifest.json",
                      "OFFICIAL_PLAN_ARGUMENTS.json", "PLAN_REQUEST.json", "EXECUTE_REQUEST.json",
                      "INSPECT_REQUEST.json", "COLLECT_REQUEST.json"}
    need(set(config["files"]) == expected_names, "fixed complete source/request set")
    data = {}
    for name, member in config["files"].items():
        body = member["content"].encode("utf-8")
        need(pin(body) == {"bytes": member["bytes"], "sha256": member["sha256"]},
             "whole source member pin")
        data[name] = body
    manifest = json.loads(data["private-input-manifest.json"])
    need(manifest["schema"] == "hepta-private-input-manifest-v1"
         and manifest["owning_task"] == config["task_id"] and manifest["is_private"] is True
         and manifest["license_name"] == "CC0-1.0"
         and manifest["total_bytes"] == len(data["probe.json"])
         and manifest["files"] == [{"name": "probe.json", "path": str(ROOT / "probe.json"),
                                    **pin(data["probe.json"])}], "one tiny task-owned input")
    need(ROOT.parent.resolve(strict=True) == ROOT.parent and not ROOT.exists()
         and not ROOT.is_symlink(), "fresh local root")
    os.umask(0o077)
    ROOT.mkdir(mode=0o700)
    stat_root = ROOT.stat()
    ROOT_ID = (stat_root.st_dev, stat_root.st_ino)
    CREATED = True
    for name, body in sorted(data.items()):
        RESULT["files"][name] = {"complete": False, "pin": pin(body)}
        RESULT["files"][name].update(first=write(name, body), complete=True)
    FINAL = True
    for name, row in RESULT["files"].items():
        second = read(name, row["pin"])
        need(second == row["first"], "second whole source readback")
        row["second"] = second
    need({p.name for p in ROOT.iterdir()} == expected_names, "exact fresh private namespace")
    need(IO["opens"] == IO["closes"], "all prepare descriptors closed")
    RESULT.update(complete=True, task_id=config["task_id"], source_bytes=sum(map(len, data.values())),
                  source_count=8, private_input_files=1, private_input_bytes=len(data["probe.json"]))
    code = 0
except BaseException as exc:
    RESULT["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:1500]}
finally:
    FINAL = True
    try:
        RESULT["io_before_receipt"] = dict(IO)
        RESULT["elapsed_seconds"] = time.monotonic() - START
        if CREATED:
            raw = canonical(RESULT)
            write("MATERIALIZATION_RESULT.json", raw)
            receipt_pin = pin(raw)
        need(IO["opens"] == IO["closes"], "final prepare descriptors closed")
        tick()
    except BaseException as exc:
        RESULT["complete"] = False
        RESULT["late_errors"].append({"type": type(exc).__name__, "message": str(exc)[:1000]})
        code = 1
    print(canonical({"complete": RESULT["complete"] and code == 0,
                     "first_error": RESULT["first_error"], "late_errors": RESULT["late_errors"],
                     "receipt_pin": receipt_pin, "source_count": RESULT.get("source_count"),
                     "private_input_files": 1, "cloud_calls": 0, "compiles": 0,
                     "science_calls": 0}).decode("ascii"), flush=True)
raise SystemExit(code)
