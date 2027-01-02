"""Fetch the 136 preselected original JPEG members; no pixel decoding or models."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import signal
import struct
import threading
import time
import urllib.request
import zlib

BASE = Path("/home/qian-qi/ndu-future-source-recovery-288d085a-20270102-v1")
OUT = BASE / "fetch_v1"
PLAN_SHA = "c45df9d36da4f1d74442be9c9c57182cbba92578bc0c1cb220651a261eae82f8"
ROOT_CAP = 33554432
WORKERS = 8
LOCK = threading.Lock()
STOP = threading.Event()
START = time.monotonic()
ROWS = []


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def put_json(path, obj):
    with path.open("x", encoding="utf-8") as file:
        json.dump(obj, file, sort_keys=True, indent=2)
        file.write("\n")


def deadline(signum, frame):
    STOP.set()
    raise TimeoutError("predeclared 550 second fetch deadline")


def fetch_one(index, member, plan):
    row = {"index": index, "name": member["name"], "status": "FAILED",
           "http_attempts": 0, "body_bytes": 0, "jpeg_bytes": 0,
           "seconds": 0, "pixels_decoded": 0, "model_calls": 0}
    begin = time.monotonic()
    try:
        if STOP.is_set():
            row["status"] = "NOT_STARTED"
            return row
        start = member["local_header_offset"]
        end = min(start + 30 + member["filename_bytes"] + 65535 +
                  member["compressed_bytes"] - 1, plan["central_directory_offset"] - 1)
        wanted = end - start + 1
        assert 0 <= start <= end < plan["object_bytes"] and wanted <= 8519680
        row.update(start=start, end=end, body_bytes_expected=wanted)
        req = urllib.request.Request(plan["url"], headers={
            "Range": f"bytes={start}-{end}", "If-Match": plan["etag"],
            "Accept-Encoding": "identity", "User-Agent": "Hepta-original-input-recovery/1",
        })
        row["http_attempts"] = 1
        with urllib.request.urlopen(req, timeout=25) as response:
            row.update(http_status=response.status, etag=response.headers.get("ETag"),
                       content_range=response.headers.get("Content-Range"))
            assert response.status == 206 and response.url == plan["url"]
            assert response.headers.get("ETag") == plan["etag"]
            assert response.headers.get("Content-Encoding") in (None, "identity")
            assert response.headers.get("Content-Range") == f"bytes {start}-{end}/{plan['object_bytes']}"
            assert int(response.headers["Content-Length"]) == wanted
            raw = response.read(wanted + 1)
            row["body_bytes"] = len(raw)
            assert len(raw) == wanted
        row["range_sha256"] = digest(raw)
        with (OUT / "ranges" / f"{index:03d}.bin").open("xb") as file:
            file.write(raw)
        h = struct.unpack_from("<4s5H3L2H", raw)
        assert h[0] == b"PK\x03\x04"
        assert h[2] == member["flags"] and h[3] == member["method"]
        name_n, extra_n = h[9], h[10]
        assert name_n == member["filename_bytes"] and extra_n <= 65535
        assert raw[30:30 + name_n] == member["name"].encode("ascii")
        if not (h[2] & 8):
            assert list(h[6:9]) == [member["crc32"], member["compressed_bytes"], member["uncompressed_bytes"]]
        offset = 30 + name_n + extra_n
        compressed = raw[offset:offset + member["compressed_bytes"]]
        assert len(compressed) == member["compressed_bytes"]
        if member["method"] == 0:
            jpeg = compressed
        else:
            inflater = zlib.decompressobj(-15)
            jpeg = inflater.decompress(compressed, member["uncompressed_bytes"] + 1)
            assert inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail
        assert len(jpeg) == member["uncompressed_bytes"]
        assert zlib.crc32(jpeg) & 0xffffffff == member["crc32"]
        assert jpeg[:2] == b"\xff\xd8" and jpeg[-2:] == b"\xff\xd9"
        with (OUT / "jpeg" / f"{index:03d}.jpg").open("xb") as file:
            file.write(jpeg)
        row.update(status="PASSED", jpeg_bytes=len(jpeg), jpeg_sha256=digest(jpeg),
                   compressed_bytes=len(compressed), local_extra_bytes=extra_n,
                   zip_member_inflated=member["method"] == 8)
    except Exception as exc:
        row.update(error_type=type(exc).__name__, error=str(exc))
    finally:
        row["seconds"] = time.monotonic() - begin
        with LOCK:
            with (OUT / "EVENTS.jsonl").open("a", encoding="utf-8") as events:
                events.write(json.dumps(row, sort_keys=True) + "\n")
                events.flush()
        put_json(OUT / "receipts" / f"{index:03d}.json", row)
    return row


def main():
    raw = (BASE / "index" / "MEMBER_PLAN.json").read_bytes()
    assert len(raw) == 57516 and digest(raw) == PLAN_SHA
    plan = json.loads(raw)
    assert len(plan["members"]) == 136 and plan["planned_transfer_bytes_cap"] == 26591230
    assert plan["planned_transfer_bytes_cap"] <= ROOT_CAP
    assert plan["etag"] == '"74b4f757-585a1da143ce4"'
    OUT.mkdir(exist_ok=False)
    for name in ("ranges", "jpeg", "receipts"):
        (OUT / name).mkdir()
    with (OUT / "MEMBER_PLAN.json").open("xb") as file:
        file.write(raw)
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(550)
    status = "FAILED"
    error = None
    try:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            pending = [pool.submit(fetch_one, i, member, plan)
                       for i, member in enumerate(plan["members"])]
            for future in as_completed(pending):
                ROWS.append(future.result())
        assert len(ROWS) == 136
        assert sum(r["http_attempts"] for r in ROWS) <= 136
        assert sum(r["body_bytes"] for r in ROWS) <= plan["planned_transfer_bytes_cap"]
        status = "PASSED" if all(r["status"] == "PASSED" for r in ROWS) else "PARTIAL"
    except BaseException as exc:
        STOP.set()
        error = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        signal.alarm(0)
        records = [json.loads(p.read_text()) for p in sorted((OUT / "receipts").glob("*.json"))]
        result = {"schema": "hepta.future-original-fetch.v1", "status": status,
                  "source_plan_sha256": PLAN_SHA, "rows": sorted(records, key=lambda x: x["index"]),
                  "workers": WORKERS, "retry_limit_per_member": 0, "error": error,
                  "http_attempts": sum(x["http_attempts"] for x in records),
                  "body_bytes": sum(x["body_bytes"] for x in records),
                  "passed_members": sum(x["status"] == "PASSED" for x in records),
                  "seconds": time.monotonic() - START, "pixels_decoded": 0,
                  "model_calls": 0, "training": False,
                  "future_original_sha_acceptance": "pending separate fixed decoder step"}
        put_json(OUT / "FETCH_RESULT.json", result)
        print(json.dumps({k:v for k,v in result.items() if k != "rows"}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
