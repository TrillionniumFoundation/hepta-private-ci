"""Read-only validation and complete archiving of the original CAS process bytes."""

import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import tarfile
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def main():
    wall, cpu = time.perf_counter(), time.process_time()
    root = Path(__file__).resolve().parent
    run = root / "execution-v1"
    files = {}
    for path in sorted(run.rglob("*")):
        if path.is_symlink():
            raise ValueError("unexpected link in actual evidence")
        if path.is_file():
            raw = path.read_bytes()
            files[path.relative_to(run).as_posix()] = dict(sha256=sha(raw), bytes=len(raw))
    plan_raw = (run / "PLAN.json").read_bytes()
    plan = json.loads(plan_raw)
    summary = json.loads((run / "RESULT.json").read_bytes())
    joined = json.loads((run / "ALL-ORIGINAL-OUTCOMES.json").read_bytes())
    raw_requests = [raw for batch in plan["batches"] for raw in batch]
    database = sqlite3.connect((run / "world.sqlite").as_uri()+"?mode=ro", uri=True)
    try:
        if database.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("actual SQLite integrity failure")
        rows = list(database.execute("SELECT sequence,request_id,raw_utf8,raw_sha256,response FROM exposures_v2 ORDER BY sequence"))
        stored = list(database.execute("SELECT request_id,raw_sha256,receipt,quarantined FROM requests_v2 ORDER BY request_id"))
    finally:
        database.close()
    if len(rows) != 23 or len(stored) != 19 or sum(row[3] for row in stored) != 1:
        raise ValueError("original exposure/history denominator differs")
    for index, request_id, text, raw_sha, response_text in rows:
        original = json.loads(response_text)
        if text != raw_requests[index-1] or raw_sha != sha(text.encode()) or json.loads(text)["request_id"] != request_id:
            raise ValueError("database request differs from frozen actual bytes")
        matches = list(run.glob(f"worker-*/ATTEMPT-{index:02}.json"))
        if len(matches) != 1:
            raise ValueError("pre-call attempt missing or duplicated")
        attempt = json.loads(matches[0].read_bytes())
        if (attempt["raw_request_utf8"] != text or attempt["raw_request_sha256"] != raw_sha
                or attempt["plan_sha256"] != sha(plan_raw) or attempt["index"] != index):
            raise ValueError("original attempt does not join")
        full = joined[index-1]
        if full["response"] != original or full["pid"] != attempt["pid"]:
            raise ValueError("original outcome/process does not join")
        if index != 17:
            reply = matches[0].with_name(f"RESPONSE-{index:02}.json")
            if json.loads(reply.read_bytes()) != full:
                raise ValueError("normal caller response differs")
        elif matches[0].with_name("RESPONSE-17.json").exists() or full["handler_cpu_ns"] is not None:
            raise ValueError("lost response or unknown handler cost was overwritten")
    historical = json.loads((run / "RECONCILE-RESULT.json").read_bytes())["original"]
    if historical["receipt"] != joined[16]["response"]["receipt"] or historical["resolution"] != "historical_only":
        raise ValueError("lost original receipt readback differs")
    for worker, process in enumerate(summary["processes"], 1):
        folder = run / f"worker-{worker:02}"
        if process != json.loads((folder / "PROCESS.json").read_bytes()):
            raise ValueError("original process summary differs")
        for name in ("stdout", "stderr"):
            if sha((folder / (name.upper()+".bin")).read_bytes()) != process[name+"_sha256"]:
                raise ValueError("complete original process stream differs")
        if worker == 7 and ((folder / "STDOUT.bin").read_bytes() or process["response_status"] != "NO_REPLY_UNKNOWN"):
            raise ValueError("original UNKNOWN reply was erased")
    if sha((run / "world.sqlite").read_bytes()) != files["world.sqlite"]["sha256"]:
        raise ValueError("read-only audit changed original database")
    archive = root / "execution-v1-full.tar.gz"
    with archive.open("xb") as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as packed:
            with tarfile.open(fileobj=packed, mode="w") as tar:
                for relative, meta in files.items():
                    path = run / relative
                    raw = path.read_bytes()
                    if sha(raw) != meta["sha256"]:
                        raise ValueError("original changed before complete archive")
                    tar.addfile(tar.gettarinfo(str(path), arcname=relative), io.BytesIO(raw))
        stream.flush()
        os.fsync(stream.fileno())
    with tarfile.open(archive, "r:gz") as tar:
        restored = {member.name: dict(sha256=sha(tar.extractfile(member).read()), bytes=member.size)
            for member in tar.getmembers() if member.isfile()}
    if restored != files:
        raise ValueError("complete original archive differs")
    raw = archive.read_bytes()
    result = dict(schema="hepta.stage-cas-v2-complete-original-index.v1", files=files,
        file_count=len(files), original_bytes=sum(value["bytes"] for value in files.values()),
        archive_file=archive.name, archive_bytes=len(raw), archive_sha256=sha(raw), original_status=summary["status"],
        original_unknown_replies_preserved=1, original_handler_cost_unknown_calls=[17],
        additional_tool_calls=0, additional_worker_processes=0, additional_model_derivations=0,
        independent_science_n=0, native_authority=False,
        cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall)
    with (root / "COMPLETE-ORIGINAL-INDEX.json").open("x") as stream:
        stream.write(canonical(result)+"\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(canonical({key: value for key, value in result.items() if key != "files"}))


if __name__ == "__main__":
    main()
