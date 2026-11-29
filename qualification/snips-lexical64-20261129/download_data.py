"""Download only the 14 pinned public source files; do not rewrite mismatches."""
import concurrent.futures
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMIT = "b86ac7f1577868c42158d0dec77db50956046696"

def acquire(entry):
    started = time.perf_counter_ns()
    target = ROOT / "raw" / entry["path"]
    cached = target.exists()
    if cached:
        raw = target.read_bytes()
    else:
        url = f"https://raw.githubusercontent.com/sonos/nlu-benchmark/{COMMIT}/{entry['path']}"
        with urllib.request.urlopen(url, timeout=60) as response:
            if response.status != 200:
                raise ValueError(f"HTTP {response.status}: {entry['path']}")
            raw = response.read()
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if len(raw) != entry["size"] or actual != entry["sha"]:
        raise ValueError(f"source integrity failure, retaining destination unchanged: {entry['path']}")
    if not cached:
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(target.name + ".download")
        with temp.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, target)
    return {
        "path": entry["path"], "bytes": len(raw), "git_blob": actual,
        "sha256": hashlib.sha256(raw).hexdigest(), "cached": cached,
        "wall_ns": time.perf_counter_ns() - started,
    }

if __name__ == "__main__":
    wall_start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    entries = json.loads((ROOT / "SOURCE_FILES.json").read_text())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(acquire, entries))
    result = {
        "schema": "snips.lexical64.data-acquisition.v1", "source_commit": COMMIT,
        "wall_ns": time.perf_counter_ns() - wall_start,
        "cpu_ns": time.process_time_ns() - cpu_start,
        "files": results,
    }
    (ROOT / "DATA_ACQUISITION.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
