"""Offline-only qualification support; no provider or installed-runtime access."""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import uuid

INPUT_MANIFEST_SHA = "e1571e0fd26aa0d2ee4dae9f9d9678339961a5abefaaa3d33ae42053b0893eac"
START = time.monotonic()
LIMIT = 20.0
AS_BYTES = 256 * 1024 * 1024
FORBIDDEN_ATTEMPTS = []

def unique(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("DUPLICATE_JSON_KEY")
        out[key] = value
    return out

def decode(raw):
    return json.loads(raw, object_pairs_hook=unique)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()

def need(value, code):
    if not value:
        raise ValueError(code)

def deadline():
    need(time.monotonic() - START <= LIMIT, "OFFLINE_INNER_DEADLINE")

def resource_gate():
    need(hasattr(os, "sched_getaffinity") and len(os.sched_getaffinity(0)) == 1,
         "ONE_CPU_REQUIRED")
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    need(0 < soft <= AS_BYTES and 0 < hard <= AS_BYTES, "AS_256_MIB_REQUIRED")
    return {"cpu_affinity": sorted(os.sched_getaffinity(0)),
            "rlimit_as_soft": soft, "rlimit_as_hard": hard,
            "inner_seconds": LIMIT, "outer_seconds_required": 25,
            "outer_supervision_must_be_bound_by_separate_receipt": True}

class Run:
    def __init__(self, kind):
        parser = argparse.ArgumentParser()
        parser.add_argument("--root", type=Path, required=True)
        parser.add_argument("--output", type=Path, required=True)
        self.args = parser.parse_args()
        self.root = self.args.root.resolve(strict=True)
        need(self.root.is_dir(), "INPUT_ROOT")
        self.output = self.args.output.absolute()
        self.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.output.open("xb") as stream:
            stream.write(b"{}\n")
        self.result = {"schema": "hepta.hcsn.r14.absence-offline-qualification.v1",
            "kind": kind, "execution_id": str(uuid.uuid4()), "accepted": False,
            "status": "running", "checks": {}, "cases": [], "counts": {},
            "inputs": [], "failures": [], "live_provider_calls": 0,
            "live_ledger_writes": 0, "scientific_replays": 0, "deployed": False,
            "original_scientific_state": "unknown", "original_scientific_counts": None}
        self.texts = {}
        self.tick("executions_started")
        self.checkpoint()
        try:
            self.result["resources"] = resource_gate()
            self.checkpoint()
        except BaseException as exc:
            self.fail(exc)
            raise

    def tick(self, name, amount=1):
        deadline()
        need(type(amount) is int and amount >= 0, "COUNT_ARGUMENT")
        self.result["counts"][name] = self.result["counts"].get(name, 0) + amount

    def checkpoint(self):
        self.result["elapsed_seconds"] = time.monotonic() - START
        raw = json.dumps(self.result, ensure_ascii=False, sort_keys=True, indent=2).encode() + b"\n"
        need(len(raw) <= 1024 * 1024, "OFFLINE_OUTPUT_CAP")
        temporary = self.output.with_name(self.output.name + ".pending")
        with temporary.open("wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.output)

    def check(self, name, condition, detail=None):
        deadline()
        need(name not in self.result["checks"], "DUPLICATE_CHECK")
        row = {"passed": bool(condition)}
        if detail is not None:
            row["detail"] = detail
        self.result["checks"][name] = row
        self.checkpoint()
        need(condition, name)

    def read(self, relative, *, expected=None, cap=1048576):
        self.tick("input_read_attempts")
        path = self.root / relative
        need(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "INPUT_RELATIVE_PATH")
        resolved = path.resolve(strict=True)
        need(resolved == path and self.root in resolved.parents, "INPUT_PATH_NOT_CANONICAL")
        info = path.lstat()
        need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= cap, "INPUT_SIZE_OR_TYPE")
        raw = path.read_bytes()
        need(len(raw) == info.st_size, "INPUT_LENGTH_CHANGED")
        if expected is not None:
            need(len(raw) == expected["bytes"] and digest(raw) == expected["sha256"], "INPUT_IDENTITY")
        self.tick("input_reads_completed")
        self.tick("input_bytes", len(raw))
        return raw

    def inputs(self):
        relative = ("tools/hcsn/parameter_taylor_field_20261231_r14/runtime_contract_audit/"
                    "absence_retirement_candidate/offline_qualification/INPUTS.json")
        raw = self.read(relative, cap=65536)
        self.check("input_manifest_identity", digest(raw) == INPUT_MANIFEST_SHA)
        manifest = decode(raw)
        need(manifest["schema"] == "hepta.hcsn.r14.absence-offline-inputs.v1", "MANIFEST_SCHEMA")
        rows = manifest["files"]
        need(type(rows) is list and len(rows) == 35, "FIXED_35_INPUTS")
        need(len({item["path"] for item in rows}) == len(rows), "INPUT_NAMES_UNIQUE")
        for row in rows:
            body = self.read(row["path"], expected=row)
            self.texts[row["path"]] = body.decode("utf-8")
            self.result["inputs"].append(dict(row))
        self.manifest = manifest
        self.prefix = manifest["candidate_root"] + "/"
        self.check("all_35_inputs_exact", len(self.texts) == 35)

    def finish(self, expected_check_count):
        self.check("source_and_fixture_postflight", all(
            digest(self.read(row["path"], expected=row)) == row["sha256"]
            for row in self.manifest["files"]))
        self.check("exact_check_count", len(self.result["checks"]) == expected_check_count - 1)
        self.result["accepted"] = all(row["passed"] for row in self.result["checks"].values())
        self.result["status"] = "complete"
        self.result["resources"]["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
        self.result["counts"]["executions_completed"] = 1
        self.checkpoint()
        return 0 if self.result["accepted"] else 2

    def fail(self, exc):
        self.result["accepted"] = False
        self.result["status"] = "failed"
        self.result["failures"].append({"type": type(exc).__name__,
            "code": str(exc) if isinstance(exc, ValueError) else None})
        self.checkpoint()
        return 2

def offline_audit(event, arguments):
    if (event.startswith("socket.") or event.startswith("subprocess.")
            or event in {"os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty",
                         "sqlite3.connect", "sqlite3.connect/handle"}):
        FORBIDDEN_ATTEMPTS.append(event)
        raise RuntimeError("OFFLINE_EXTERNAL_OPERATION_FORBIDDEN")
