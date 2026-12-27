"""Create-only English384 reference sources; no candidate execution.
Success requires original H0 plus final stdout and the pinned receipt. The receipt
precedes its own final close; any later close/error makes stdout/H fail.
"""
import hashlib
import json
import os
from pathlib import PurePosixPath
import stat
import sys
import time

ROOT = "/dev/shm/ndu-english384-fit-cost-audit-282018167c22-v1"
PARENT = "/dev/shm"
LEAF = "ndu-english384-fit-cost-audit-282018167c22-v1"
SOURCE = ROOT + "/source_v1"
AUTH_NAME = "AUTH.audit.json"
RECEIPT_NAME = "MATERIALIZATION_RECEIPT.json"
BUNDLE_PIN = {"bytes":748692,"sha256":"466af7c0ee5e254528babaa0016e32e95b2467ec77c23a5a4265709a3a662978"}
FREEZE_PIN = {"bytes":3719,"sha256":"3cf6af4ba7980bcd58dadb80d3cf2fca9ba10e440f4b60907b479dbe73bede40"}
AUTH_TEMPLATE_PIN = {"bytes":8551,"sha256":"b1e933c6adee67b6538bf5ccc87b861e5ff8ab92b0ee14d9974edac86014d919"}
INPUT_CAP, READ_CAP, WRITE_CAP = 1 << 20, 4 << 20, 1 << 20
READ_CALL_CAP, WRITE_CALL_CAP, OPEN_CAP = 2048, 256, 512
FSYNC_CAP, STAT_CAP, LIST_CAP, LIVE_FD_CAP = 128, 4096, 128, 16
SOURCE_BYTES, SOURCE_COUNT, PY_COUNT = 688129, 26, 11
START = time.monotonic()
WORK_END, FINAL_END = START + 90, START + 110
IO = {"read_requested_bytes": 0, "read_returned_bytes": 0, "read_calls": 0,
      "write_bytes": 0, "write_calls": 0, "opens": 0, "close_attempts": 0,
      "closes": 0, "fsyncs": 0, "stats": 0, "listings": 0, "peak_owned_fds": 0}
CLEANUP, LIVE, DIRS = [], {}, {}
STATE = {"schema": "hepta.english384.fit-cost-create-only-materialization.v1",
    "materialization_complete": False, "first_error": None, "errors": [],
    "bundle": BUNDLE_PIN, "freeze": FREEZE_PIN, "authority": None,
    "source_publication": None, "compile_only": [], "created": [],
    "root_before": None, "readbacks": {}, "source_files": SOURCE_COUNT,
    "source_bytes": SOURCE_BYTES, "candidate_exec": False, "candidate_import": False,
    "network": False, "subprocesses": 0, "models": 0, "fits": 0,
    "old13_replayed": False, "run_v1_created": False,
    "receipt_is_not_sufficient_without_final_H_and_stdout": True}


def need(ok, rule):
    if not ok:
        raise ValueError(rule)


def clock(deadline):
    need(time.monotonic() < deadline, "absolute_materialization_deadline")


def err(exc):
    row = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    if STATE["first_error"] is None:
        STATE["first_error"] = row
    if len(STATE["errors"]) < 64:
        STATE["errors"].append(row)


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "duplicate_JSON_key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=unique,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_JSON")))


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
