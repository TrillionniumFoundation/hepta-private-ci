"""Bounded I/O and runtime observation for the fixed additive HIA actor."""
from __future__ import annotations
import ctypes
import dataclasses
import errno
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import stat
import struct
import subprocess
import sys
import tempfile
import threading
import time
import types
import typing
import warnings

ROOT = Path("/home/qian-qi/.cache/ndu-hia-additive-actor-update-282018-v1")
SOURCE = ROOT / "source_v1"
INPUTS = ROOT / "inputs_v1"
TRANSPORT = ROOT / "transport_v1"
PYTHON = "/usr/bin/python3.14"
LINKER = "/usr/bin/ld"
MAX_FILE = 64 * 1024 * 1024
MAX_READ = 512 * 1024 * 1024
MAX_WRITE = 96 * 1024 * 1024
MAX_FILES = 256
MAX_MODULES = 256


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def meta(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink,
            s.st_size, str(s.st_mtime_ns), str(s.st_ctime_ns)]


class Guard:
    def __init__(self, seconds, output, limit=MAX_WRITE):
        self.begin = time.monotonic()
        self.deadline = self.begin + seconds
        self.output = output
        self.limit = limit
        self.io = {"reads": 0, "read_bytes": 0, "writes": 0, "write_bytes": 0,
                   "opens": 0, "closes": 0}
        self.created = []

    def tick(self):
        need(time.monotonic() < self.deadline, "shared stage work deadline")

    def read(self, path, expected=None, cap=MAX_FILE):
        self.tick()
        path = Path(path)
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap,
             "bounded regular non-symlink input")
        need(self.io["read_bytes"] + before.st_size <= MAX_READ,
             "stage whole-read byte cap")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        self.io["opens"] += 1
        try:
            need(meta(os.fstat(fd)) == meta(before), "opened input identity")
            pieces, left = [], before.st_size
            while left:
                self.tick()
                block = os.read(fd, min(left, 65536))
                need(block, "whole input")
                pieces.append(block)
                left -= len(block)
                self.io["read_bytes"] += len(block)
            need(os.read(fd, 1) == b"", "whole input EOF")
            need(meta(os.fstat(fd)) == meta(before) == meta(path.lstat()),
                 "unchanged open and named input")
            raw = b"".join(pieces)
            if expected is not None:
                need(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")},
                     "whole input pin")
            self.io["reads"] += 1
            return raw, dict(path=str(path), **pin(raw), metadata=meta(before))
        finally:
            os.close(fd)
            self.io["closes"] += 1

    def save(self, name, raw):
        self.tick()
        need(type(raw) is bytes and type(name) is str
             and re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None,
             "new simple output name")
        need(len(raw) <= MAX_FILE and self.io["write_bytes"] + len(raw) <= self.limit
             and sum(x["bytes"] for x in self.created) + len(raw) <= self.limit,
             "bounded stage output")
        path = self.output / name
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
                     | os.O_NOFOLLOW, 0o600)
        self.io["opens"] += 1
        self.io["writes"] += 1
        record = {"name": name, **pin(raw), "complete": False}
        self.created.append(record)
        try:
            offset = 0
            while offset < len(raw):
                self.tick()
                count = os.write(fd, raw[offset:offset + 65536])
                need(count > 0, "whole output write")
                offset += count
                self.io["write_bytes"] += count
            os.fsync(fd)
        finally:
            os.close(fd)
            self.io["closes"] += 1
        _, observed = self.read(path, pin(raw))
        record.update(complete=True, metadata=observed["metadata"])
        return dict(name=name, **pin(raw), metadata=observed["metadata"])

    def save_json(self, name, value):
        return self.save(name, encoded(value))

    def retain(self, name, expected):
        need(not any(x["name"] == name for x in self.created), "distinct original output")
        raw, info = self.read(self.output / name, expected)
        need(sum(x["bytes"] for x in self.created) + len(raw) <= self.limit,
             "all retained outputs byte cap")
        self.created.append(dict(name=name, **pin(raw), metadata=info["metadata"],
                                 complete=True, produced_by_original_api=True))
        return info

    def finish(self, result, seconds=10.0):
        # Finalization only; no science work is admitted under this allowance.
        self.deadline = time.monotonic() + seconds
        result["io_before_final"] = dict(self.io)
        result["elapsed_before_final"] = time.monotonic() - self.begin
        result["outputs_before_result"] = list(self.created)
        result_pin = self.save_json("RESULT.json", result)
        self.save_json("OUTPUT_MANIFEST.json", {
            "schema": "hepta.hia.actor-output-manifest.v1", "files": list(self.created)})
        directory_fd = os.open(self.output, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return result_pin


def fresh_output(name):
    need(name in ("prepare_v1", "native_v1", "reference_v1"), "fixed stage directory")
    need(ROOT.resolve(strict=True) == ROOT and SOURCE.is_dir(), "actual private root")
    output = ROOT / name
    output.mkdir(mode=0o700)
    return output


def load_contracts(guard, freeze_pin, policy_pin, runtime_pin):
    freeze_raw, freeze_observed = guard.read(TRANSPORT / "EXECUTION_FREEZE.json", freeze_pin)
    policy_raw, policy_observed = guard.read(TRANSPORT / "POLICY.json", policy_pin)
    runtime_raw, runtime_observed = guard.read(TRANSPORT / "RUNTIME_OBSERVED.json", runtime_pin)
    freeze, policy, runtime = map(json.loads, (freeze_raw, policy_raw, runtime_raw))
    need(freeze["schema"] == "hepta.hia.actor-execution-freeze.v1"
         and policy["schema"] == "hepta.hia.actor-execution-policy.v1"
         and runtime["schema"] == "hepta.hia.actor-observed-runtime-binding.v1",
         "exact outer contracts")
    need(policy["root"] == str(ROOT) and policy["source_count"] == len(freeze["files"]),
         "fixed root and source count")
    return freeze, policy, runtime, [freeze_observed, policy_observed, runtime_observed]


def source_check(guard, freeze):
    observed, seen = [], set()
    for spec in freeze["files"]:
        relative = spec["path"]
        need(type(relative) is str and relative not in seen
             and not Path(relative).is_absolute()
             and all(x not in ("", ".", "..") for x in Path(relative).parts),
             "safe unique source relative path")
        seen.add(relative)
        path = SOURCE / relative
        need(path.resolve(strict=True) == path, "no source symlink")
        _, info = guard.read(path, spec)
        observed.append(info)
    return observed


def observed_runtime_check(guard, observed):
    current = []
    for expected in observed["files"]:
        given = Path(expected["path"])
        before = meta(given.lstat())
        resolved = given.resolve(strict=True)
        need(str(resolved) == expected["resolved"]
             and before == expected["path_metadata"], "observed named runtime identity")
        _, info = guard.read(resolved, expected)
        need(info["metadata"] == expected["metadata"], "observed runtime metadata")
        current.append(info)
    return current


def selector_check(policy):
    current = {name: os.environ.get(name) for name in policy["selectors"]}
    need(current == policy["selectors"], "exact observed native-owner selectors")
    return current


def install_paths():
    # Real package and pyproject; no __file__ rewriting, import removal or stubs.
    paths = [SOURCE / "actor", SOURCE / "reference", SOURCE / "project"]
    for path in reversed(paths):
        need(path.is_dir() and path.resolve(strict=True) == path, "actual private import path")
        sys.path.insert(0, str(path))


def loaded_snapshot(guard, freeze, observed, elf=None):
    known_sources = {str(SOURCE / s["path"]): s for s in freeze["files"]}
    known_runtime = {s["resolved"]: s for s in observed["files"]}
    names = sorted(sys.modules)
    need(len(names) <= MAX_MODULES, "module inventory cap")
    modules, paths = [], set()
    for name in names:
        module = sys.modules.get(name)
        origin = getattr(module, "__file__", None)
        spec = getattr(module, "__spec__", None)
        modules.append({"name": name, "file": origin,
                        "spec_origin": getattr(spec, "origin", None)})
        if type(origin) is str and origin.startswith("/"):
            paths.add(origin)
    guard.tick()
    fd = os.open("/proc/self/maps", os.O_RDONLY | os.O_CLOEXEC)
    guard.io["opens"] += 1
    try:
        chunks, size = [], 0
        while True:
            block = os.read(fd, 16384)
            if not block:
                break
            size += len(block)
            guard.io["read_bytes"] += len(block)
            guard.tick()
            need(size <= 131072 and guard.io["read_bytes"] <= MAX_READ,
                 "bounded process maps and stage reads")
            chunks.append(block)
    finally:
        os.close(fd)
        guard.io["closes"] += 1
    maps = b"".join(chunks)
    mapped = sorted(set(line.split(None, 5)[5] for line in maps.decode("utf-8").splitlines()
                        if len(line.split(None, 5)) == 6
                        and line.split(None, 5)[5].startswith("/")))
    need(all(not p.endswith(" (deleted)") for p in mapped), "live mapped file identities")
    paths.update(mapped)
    need(len(paths) <= MAX_FILES, "loaded-file cap")
    files, extensions = [], []
    for name in sorted(paths):
        given = Path(name)
        resolved = given.resolve(strict=True)
        key = str(resolved)
        expected = known_sources.get(str(given)) or known_runtime.get(key)
        category = "source" if str(given) in known_sources else "observed_runtime"
        if elf is not None and key == elf["path"]:
            expected, category = elf, "this_exact_target_ELF"
        if expected is None:
            # Record actual additions from this same interpreter's stdlib.
            # They were not part of the earlier zero-HIA observation.
            need(resolved.is_relative_to(Path("/usr/lib/python3.14"))
                 and given == resolved, "unadmitted loaded path")
            category = "actual_stdlib_extension"
        _, info = guard.read(resolved, expected)
        info.update(module_path=str(given), category=category)
        files.append(info)
        if category == "actual_stdlib_extension":
            extensions.append(info)
    need(names == sorted(sys.modules), "observer does not import during observation")
    return {"modules": modules, "files": files, "mapped_paths": mapped,
            "maps": pin(maps), "actual_stdlib_extensions": extensions}


def snapshot_unchanged(guard, snapshot):
    checked = []
    for spec in snapshot["files"]:
        _, current = guard.read(spec["path"], spec)
        need(current["metadata"] == spec["metadata"], "whole loaded runtime before/after")
        checked.append(current)
    return checked


def admit_h_acceptance(value, phase, policy):
    need(type(value) is dict and value["schema"] == "hepta.hia.actor-stage-acceptance.v1"
         and value["phase"] == phase and value["stage_accepted"] is True
         and value["accepted_by"] == "runtime_hia_under_Root_conditional_authorization",
         "authorized preceding actual stage acceptance")
    status, start = value["status"], value["start"]
    job = start["job"]
    need(job["host"] == "rog" and job["id"] == status["job_id"]
         and job["idempotency_key"] == policy["keys"][phase]
         and job["request_digest"] == value["request_digest"]
         and job["executable"] == PYTHON,
         "preceding original H identity")
    need(status["exit_code"] == 0 and status["output_complete"] is True
         and status["output_durable"] is True
         and status["terminal_publication_confirmed"] is True
         and status["timed_out"] is False and status["cancelled"] is False
         and status["log_truncated"] == {"stdout": False, "stderr": False}
         and status["log_errors"] == {"stdout": None, "stderr": None},
         "preceding complete successful original H")
    need(value["stdout_eof"] is True and value["stderr_eof"] is True
         and value["stderr"] == pin(b"")
         and status["log_bytes"]["stdout"]["stored"] == value["stdout"]["bytes"]
         and status["log_bytes"]["stderr"]["stored"] == 0,
         "whole dual-EOF original H capture")
    return value
