"""Saved-only two-stage PEN training H; original Reader/writer and NumPy Epoch.
Eight frozen pure checks, B256 three ridge solves, cal128 and four fixed saved references.
No PEN forward, child Owner, HEADS refit, UJI/test-shard read, exp/log or automatic retry.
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
SOURCE = ROOT / "dynamic_saved_source_v1"
OUTPUT = ROOT / "dynamic_saved_run_v1"
AUTHORITY = ROOT / "AUTH_dynamic_saved_v1.json"
START = time.monotonic()
LIMITS = dict(H_seconds=600, work_seconds=480, final_seconds=540,
              memory_bytes=536870912, cpu_percent=100)
BYTE_PIN = dict(bytes=9535, sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
SOURCE_NAMES = {
    "bootstrap.py", "byte_inputs.py", "recovered_runtime.py", "pen_numpy_epoch.py",
    "pen_pair_data.py", "pen_pair_transport.py", "pen_pair_critic.py", "pen_pair_verify.py",
    "pen_constrained_backoff.py", "pen_backoff_saved_inputs.py", "pen_stop_readout.py",
