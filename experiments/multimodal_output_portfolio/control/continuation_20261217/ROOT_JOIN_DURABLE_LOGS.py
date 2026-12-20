#!/usr/bin/env python3
"""Join original durable read ranges without rerunning any process."""
import hashlib
import json
import sys
from pathlib import Path

def unwrap(value):
    if isinstance(value.get("structuredContent"), dict) and value["structuredContent"]:
        return value["structuredContent"]
    texts = [x["text"] for x in value.get("content", []) if x.get("type") == "text"]
    for text in texts:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    raise ValueError("missing normal JSON tool payload")

def run(root):
    original = json.loads((root / "ROOT_ORIGINALS.json").read_text())
    status = unwrap(original["status"])
    if not (status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"]):
        raise ValueError("no complete terminal log publication")
    summary = {"normal": True, "job_id": status["job_id"], "exit_code": status["exit_code"], "streams": {}}
    for stream in ("stdout", "stderr"):
        assembled = bytearray()
        for raw in original["reads"]:
            response = unwrap(raw)
            if response["job_id"] != status["job_id"]:
                raise ValueError("job identity mismatch")
            row = response[stream]
            data = bytes.fromhex(row["bytes_hex"])
            if data != row["text"].encode("utf-8"):
                raise ValueError("text/bytes mismatch")
            start, end = row["offset"], row["next_offset"]
            if end != start + len(data) or start > len(assembled):
                raise ValueError("noncontiguous original byte ranges")
            overlap = min(len(data), len(assembled) - start)
            if assembled[start:start + overlap] != data[:overlap]:
                raise ValueError("conflicting original overlap")
            assembled.extend(data[overlap:])
        if len(assembled) != status["log_bytes"][stream]["stored"] or status["log_truncated"][stream]:
            raise ValueError("incomplete or truncated log")
        if not status["log_synced"][stream] or status["log_errors"][stream] is not None:
            raise ValueError("log persistence failure")
        path = root / (stream.upper() + ".txt")
        data = bytes(assembled)
        if path.exists():
            if path.read_bytes() != data:
                raise FileExistsError(str(path))
        else:
            path.write_bytes(data)
        summary["streams"][stream] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    target = root / "ROOT_COMPLETE_LOGS.json"
    text = json.dumps(summary, indent=2) + "\n"
    if target.exists():
        if target.read_text() != text:
            raise FileExistsError(str(target))
    else:
        target.write_text(text)
    print(json.dumps({"root": str(root), **summary}))

for arg in sys.argv[1:]:
    run(Path(arg))
