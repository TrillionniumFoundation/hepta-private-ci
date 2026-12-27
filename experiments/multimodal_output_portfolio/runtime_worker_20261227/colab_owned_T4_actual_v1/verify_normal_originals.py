"""Verify retained normal control/stream originals; no remote operations."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent

def exact_write(path, raw):
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError("Existing evidence differs: " + str(path))
        return
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise ValueError("Evidence readback differs")

def tool(path):
    value = json.loads(path.read_bytes())
    if value.get("isError"):
        raise ValueError("Tool error preserved: " + str(path))
    texts = [x["text"] for x in value["content"] if x["type"] == "text"]
    if len(texts) != 1:
        raise ValueError("One original tool text required")
    return json.loads(texts[0])

def verify(name):
    root = ROOT / "queries" / name
    request = json.loads((root / "REQUEST.json").read_bytes())
    start = tool(root / "START.tool.json")
    status = tool(root / "STATUS.tool.json")
    logs = tool(root / "LOGS.tool.json")
    job = start["job"]
    for key in ("args", "cwd", "executable", "host", "idempotency_key"):
        if job[key] != request[key]:
            raise ValueError("Normal request identity mismatch: " + key)
    if status["job_id"] != job["id"] or logs["job_id"] != job["id"]:
        raise ValueError("Normal job identity mismatch")
    if status["state"] not in ("succeeded", "failed") or status["exit_code"] is None:
        raise ValueError("Terminal result required")
    if not status["output_complete"] or not status["output_durable"] or not status["terminal_publication_confirmed"]:
        raise ValueError("Complete durable terminal required")
    streams = {}
    for channel in ("stdout", "stderr"):
        row = logs[channel]
        raw = bytes.fromhex(row["bytes_hex"])
        if not (row["offset"] == 0 and row["next_offset"] == row["size"] == len(raw) and row["eof"] is True):
            raise ValueError("Incomplete original stream")
        if raw != row["text"].encode("utf-8"):
            raise ValueError("Text and raw stream differ")
        if status["log_bytes"][channel] != {"seen": len(raw), "stored": len(raw)}:
            raise ValueError("Terminal stream counts differ")
        if status["log_errors"][channel] is not None or status["log_truncated"][channel] or not status["log_synced"][channel]:
            raise ValueError("Stream not complete")
        exact_write(root / (channel + ".original"), raw)
        streams[channel] = {"name": channel + ".original", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    result = {"schema": "ndu.prospective-resource.normal-originals.v1", "name": name,
        "job_id": job["id"], "state": status["state"], "exit_code": status["exit_code"],
        "automatic_retry": status["automatic_retry"], "cancelled": status["cancelled"],
        "timed_out": status["timed_out"], "streams": streams,
        "source": {f: {"bytes": (root/f).stat().st_size, "sha256": hashlib.sha256((root/f).read_bytes()).hexdigest()}
            for f in ("REQUEST.json", "START.tool.json", "STATUS.tool.json", "LOGS.tool.json")}}
    exact_write(root / "NORMAL_VERIFICATION.json", (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode())
    return result

if __name__ == "__main__":
    print(json.dumps([verify(name) for name in sys.argv[1:]], sort_keys=True))
