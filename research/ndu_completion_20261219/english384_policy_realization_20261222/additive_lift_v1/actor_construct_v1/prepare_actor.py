#!/usr/bin/env python3
"""Fresh source materialization only. Compile, never import candidate modules."""
import sys
import time
START = time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import stat

ROOT = Path("/home/qian-qi/.cache/ndu-actor-additive-joint96-282018-v1")
SOURCE = ROOT / "source_v1"
WORK = {}
FINAL = False
CREATED = False
RECEIPT_PIN = None
IDENTITIES = {}
RESULT = {"schema": "hepta.joint96.additive-preparation.v1", "complete": False,
          "first_error": None, "late_errors": [], "written": {}, "syntax_attempts": 0,
          "syntax_returns": 0, "module_imports": 0, "fits": 0, "Reader_calls": 0}


def need(value, rule):
    if not value:
        raise ValueError(rule)


def tick():
    need(time.monotonic() - START <= (110 if FINAL else 100), "fixed preparation clock")


def bump(key, amount, cap):
    value = WORK.get(key, 0) + amount
    need(value <= cap, "preparation IO cap " + key)
    WORK[key] = value


def raw_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def meta(v):
    return [v.st_dev, v.st_ino, v.st_mode, v.st_uid, v.st_gid, v.st_nlink,
            v.st_size, str(v.st_mtime_ns), str(v.st_ctime_ns)]


def opened(path, flags):
    tick()
    bump("open_attempts", 1, 256)
    fd = os.open(path, flags, 0o600)
    WORK["opens"] = WORK.get("opens", 0) + 1
    return fd


def closed(fd):
    os.close(fd)
    WORK["closes"] = WORK.get("closes", 0) + 1


def same_root(path):
    need(path.resolve(strict=True) == path and str(path) in IDENTITIES, "owned canonical root")
    v = path.stat()
    need(stat.S_ISDIR(v.st_mode) and [v.st_dev, v.st_ino] == IDENTITIES[str(path)],
         "unchanged created directory")


def read(path, expected):
    same_root(path.parent)
    fd = opened(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == expected["bytes"] <= 1 << 20, "prepared file identity")
        chunks, size = [], 0
        while True:
            tick()
            count = min(65536, expected["bytes"] - size + 1)
            bump("read_attempts", 1, 512)
            bump("read_requested_bytes", count, 8 << 20)
            part = os.read(fd, count)
            size += len(part)
            need(size <= expected["bytes"], "whole source EOF")
            if not part:
                break
            chunks.append(part)
        after, named = os.fstat(fd), os.stat(path, follow_symlinks=False)
        raw = b"".join(chunks)
        need(meta(before) == meta(after) == meta(named) and pin(raw) == expected,
             "whole source readback with named/fd metadata")
        return {"pin": expected, "metadata": meta(after)}
    finally:
        closed(fd)


def write(path, raw):
    same_root(path.parent)
    need(0 < len(raw) <= 1 << 20 and not path.exists() and not path.is_symlink(),
         "fresh bounded source output")
    intended = pin(raw)
    RESULT["written"][str(path)] = {"pin": intended, "complete": False}
    fd = opened(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW)
    try:
        position = 0
        while position < len(raw):
            tick()
            part = raw[position:position + 65536]
            bump("write_attempts", 1, 256)
            bump("write_requested_bytes", len(part), 2 << 20)
            n = os.write(fd, part)
            need(0 < n <= len(part), "positive source write")
            position += n
        os.fsync(fd)
    finally:
        closed(fd)
    RESULT["written"][str(path)].update(complete=True, first=read(path, intended))


code = 1
try:
    need(sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
         and len(sys.argv) == 2, "fixed isolated prepare invocation")
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    need(0 < len(raw) <= 1 << 20 and hashlib.sha256(raw).hexdigest() == sys.argv[1],
         "entire Root-fixed stdin pack")
    config = json.loads(raw)
    RESULT["config_pin"] = pin(raw)
    need(config["schema"] == "hepta.joint96.additive-prepare-input.v1"
         and config["root"] == str(ROOT), "fixed new root")
    members = config["files"]
    need(set(members) == set(config["source_freeze"]["files"]) | {"SOURCE_FREEZE.json"},
         "exact source and freeze member set")
    need(len(members) == config["source_count"] and len(members) <= 32,
         "derived exact source count")
    data = {}
    for name, row in sorted(members.items()):
        tick()
        need(Path(name).name == name and name not in ("", ".", ".."), "flat source name")
        value = row["content"].encode("utf-8")
        need(pin(value) == {"bytes": row["bytes"], "sha256": row["sha256"]},
             "entire supplied source pin")
        if name != "SOURCE_FREEZE.json":
            need(pin(value) == config["source_freeze"]["files"][name], "freeze/source binding")
        else:
            need(json.loads(value) == config["source_freeze"], "whole freeze object")
        data[name] = value
        if name.endswith(".py"):
            RESULT["syntax_attempts"] += 1
            compile(value, str(SOURCE / name), "exec")
            RESULT["syntax_returns"] += 1
    need(RESULT["syntax_attempts"] == RESULT["syntax_returns"] == config["python_count"],
         "all actual Python files compile; zero candidate imports")
    need(sum(map(len, data.values())) == config["source_bytes"] < 1 << 20,
         "source bytes within materialization bound")
    need(ROOT.parent.resolve(strict=True) == ROOT.parent and not ROOT.exists()
         and not ROOT.is_symlink(), "new root absent")
    os.umask(0o077)
    for directory in (ROOT, SOURCE):
        directory.mkdir(mode=0o700)
        v = directory.stat()
        IDENTITIES[str(directory)] = [v.st_dev, v.st_ino]
    CREATED = True
    for name, value in sorted(data.items()):
        write(SOURCE / name, value)
    FINAL = True
    for path, row in RESULT["written"].items():
        second = read(Path(path), row["pin"])
        need(second == row["first"], "second full prepared source readback")
        row["second"] = second
    need({p.name for p in SOURCE.iterdir()} == set(data)
         and {p.name for p in ROOT.iterdir()} == {"source_v1"}, "no run directory created")
    for directory in (SOURCE, ROOT):
        same_root(directory)
        fd = opened(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            closed(fd)
    RESULT.update(complete=True, source_count=len(data), source_bytes=sum(map(len, data.values())),
                  source_freeze=pin(data["SOURCE_FREEZE.json"]), future_actual_H=None)
    code = 0
except BaseException as exc:
    RESULT["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
finally:
    FINAL = True
    try:
        need(WORK.get("opens", 0) == WORK.get("closes", 0), "all prepare descriptors closed")
        RESULT["work_before_final_receipt"] = dict(WORK)
        RESULT["elapsed_seconds"] = time.monotonic() - START
        if CREATED:
            receipt = raw_json(RESULT)
            write(ROOT / "PREPARATION_RESULT.json", receipt)
            RECEIPT_PIN = pin(receipt)
        tick()
    except BaseException as exc:
        RESULT["complete"] = False
        RESULT["late_errors"].append({"type": type(exc).__name__, "message": str(exc)[:2000]})
        code = 1
    print(raw_json({"complete": RESULT["complete"] and code == 0,
                    "first_error": RESULT["first_error"], "late_errors": RESULT["late_errors"],
                    "source_count": RESULT.get("source_count"),
                    "source_bytes": RESULT.get("source_bytes"),
                    "syntax_returns": RESULT["syntax_returns"], "work": WORK,
                    "full_receipt_path": str(ROOT / "PREPARATION_RESULT.json"),
                    "receipt_pin": RECEIPT_PIN,
                    "science_calls": 0}).decode("ascii"), flush=True)
raise SystemExit(code)
