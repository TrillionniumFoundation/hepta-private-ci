"""Acquire fixed official SCAN replay inputs; does not execute a model or edit."""
from __future__ import annotations
import hashlib
import json
import pathlib
import resource
import sys
import time
import traceback

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "upstream"))
from weightcode.examples import fetch
from weightcode.examples import scan
from weightcode.data import scan as data

start = time.monotonic()
before = resource.getrusage(resource.RUSAGE_SELF)
receipt = {
    "event": "weightcode_scan_public_input_acquisition_r1",
    "upstream_commit": "297c24db4b63c09a78d3552ac5f90865eaf95c9a",
    "hf_revision": fetch.HF_REVISION,
    "scan_revision": data.SCAN_COMMIT,
    "model_forwards": 0,
    "weight_program_executions": 0,
    "agent_api_calls": 0,
    "tls_verification": True,
}
try:
    out = ROOT / "official_replay"
    hf = fetch.hf_files([f"weights/instances/{scan.INSTANCE_ID}/", *scan.SESSION_PREFIXES], out / "downloads" / "hf")
    raw = fetch.checked_files(
        {path: scan.SCAN_RAW_URL.format(commit=data.SCAN_COMMIT, path=path) for path in data.RAW_SHA256},
        data.RAW_SHA256,
        out / "downloads" / "scan",
    )
    receipt["status"] = "complete"
    receipt["files"] = [
        {"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size,
         "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in sorted(set(hf.values()) | set(raw.values()))
    ]
except Exception:
    receipt["status"] = "failed"
    receipt["traceback"] = traceback.format_exc()
finally:
    after = resource.getrusage(resource.RUSAGE_SELF)
    receipt.update(wall_seconds=time.monotonic() - start,
                   self_user_seconds=after.ru_utime - before.ru_utime,
                   self_system_seconds=after.ru_stime - before.ru_stime,
                   peak_rss_kib=after.ru_maxrss)
    (ROOT / "prefetch_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2), flush=True)
sys.exit(0 if receipt["status"] == "complete" else 1)
