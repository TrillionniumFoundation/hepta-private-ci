"""One fixed saved-state stop-readout H; original byte reader/writer and NumPy Epoch.
Twelve synthetic cases, three stop-head fits and one risk-critic fit; no PEN forward,
child Owner, exp, log, archive extraction, old qualification replay or automatic retry.
"""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT = Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
SOURCE = ROOT / "stop_readout_source_v1"
OUTPUT = ROOT / "stop_readout_run_v1"
AUTHORITY = ROOT / "AUTH_stop_readout_v1.json"
START = time.monotonic()
LIMITS = dict(H_seconds=600, work_seconds=480, final_seconds=540,
              memory_bytes=536870912, cpu_percent=100)
BYTE_PIN = dict(bytes=9535, sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
SOURCE_NAMES = {
    "bootstrap.py", "byte_inputs.py", "recovered_runtime.py", "pen_numpy_epoch.py",
    "pen_pair_data.py", "pen_pair_transport.py", "pen_pair_critic.py", "pen_pair_verify.py",
    "pen_constrained_backoff.py", "pen_backoff_saved_inputs.py", "pen_backoff_saved.py",
    "pen_stop_readout.py", "pen_stop_readout_saved.py", "readout_cases.py",
    "run_saved_stop_readout.py", "PREREGISTRATION.json", "INPUTS.json",
    "RECONCILIATION_ACCEPTED.json", "RUNTIME_BINDING.json", "EXECUTION_PLAN.json"}
OUTPUT_CAPS = {"QUALIFICATION.json":65536, "FAMILY.json":16384,
    "HEADS.bin":14168, "RISK.bin":17104, "FIT.json":1048576,
    "CALIBRATION.json":1048576, "SELECTION.json":16384, "TEST.json":2*1048576,
    "RESULT.json":6*1048576, "MANIFEST.json":65536}
READ_BYTES, READ_CALLS, READ_OPENS = 128*1048576, 4096, 192
WRITE_BYTES, WRITE_CALLS = 16*1048576, 16
BOOT = dict(reads=0, requested_bytes=0, returned_bytes=0)
LAST = {}

def need(ok, why):
    if not ok: raise ValueError(why)

def pin(raw):
    return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())

def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,
            s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def snapshot(value):
    return json.loads(json.dumps(value,sort_keys=True,allow_nan=False))

def loads(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"unique_entry_JSON_keys")
            out[key]=value
        return out
    def bad(_): raise ValueError("finite_entry_JSON")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def boot(path, cap):
    need(time.monotonic()<START+30,"bootstrap_deadline")
    before=path.lstat()
