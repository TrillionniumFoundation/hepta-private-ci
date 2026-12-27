"""Create only the frozen split preparation source. No Owner/compiler/model/network."""
from pathlib import Path
from hashlib import sha256
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE = ROOT / "prepare_source_v1"
OUT = ROOT / "prepare_materialization_v1"
BUNDLE = Path("/home/qian-qi/.cache/ndu-mm384-split-preparation-282018-v2.bundle.json")
BUNDLE_PIN = {"bytes":5529375,"sha256":"9ce26756cc2d9c1921bf09737e9b72f3e1d0c30d4fdb7fcebdfc82215bc4bb74"}
FREEZE_PIN = {"bytes":2000,"sha256":"62d1fb580876b764f6ef615b9b0f8de17eb835c94225fcbcbccacd92ec52ed2b"}
SOURCE_NAMES = ["CACHE_LINK_PAIRS.json","COMMON_FIXED_BUNDLE.json","MATERIALS.json","SOURCE_DELTA_BUNDLE.json","SOURCE_MAP.template.json","owned_command.py","run_split_prepare.py","split_build_transfer.py","split_git_export.py","split_install.py","split_materials.py","split_pack.py","split_prepare_io.py"]
STAGING = ("prepare_inputs_v1", "received_material_parts_v1", "received_build_parts_v1")
STARTED = time.monotonic()
WORK = STARTED + 90
FINAL = STARTED + 110
DEADLINE = WORK
STATE = {"schema": "hepta.minilm.split-prepare-materialization.v1",
         "complete": False, "first_error": None, "cleanup_errors": [],
         "late_error": None, "inputs": {}, "outputs": [], "compile_only": [],
         "old_top": None, "after_top": None, "root_created": False, "created_dirs": [],
         "source_publication": None, "host": None,
         "read_bytes": 0, "requested_bytes": 0, "read_calls": 0,
         "write_bytes": 0, "write_calls": 0, "opens": 0,
         "metadata_calls": 0, "fsync_calls": 0, "free_calls": 0,
         "candidate_calls": 0, "Owner_calls": 0, "compiler_calls": 0,
         "model_calls": 0, "AUTH_files_created": 0}


def need(ok, rule):
    if not ok:
        raise RuntimeError(rule)


def check():
    need(time.monotonic() < DEADLINE, "absolute_materialization_deadline")


def error(exc, late=False):
    value = {"type": type(exc).__name__, "message": str(exc)[:1600]}
    field = "late_error" if late else "first_error"
    if STATE[field] is None:
        STATE[field] = value
    else:
        STATE["cleanup_errors"].append(value)


def close_all(fds, primary=None):
    raised = primary
    for fd in fds:
        if fd is None:
            continue
        try:
            os.close(fd)
        except BaseException as exc:
            STATE["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)[:512]})
            if raised is None:
                raised = exc
    if primary is None and raised is not None:
        raise raised


def sync(fd):
