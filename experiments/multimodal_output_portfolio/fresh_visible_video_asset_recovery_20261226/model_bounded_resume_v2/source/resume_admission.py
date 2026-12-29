"""Fixed successful HEAD admission and actual whole-prefix verification before GET."""
import hashlib
import io
import os
from pathlib import Path
import stat
from urllib.parse import urlsplit
import zipfile
from origin_io import (canonical, digest, encoded, identity_key, parse, require,
                       stable, sync_directory, write_all)

def stream_identity(path, cap, *, exact=None):
    path = canonical(path)
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                "one regular retained object")
        require(0 <= before.st_size <= cap, "bounded retained object")
        if exact is not None:
            require(before.st_size == exact, "exact retained extent")
        while True:
            raw = source.read(1048576)
            if not raw:
                break
            h.update(raw)
            size += len(raw)
        after = os.fstat(source.fileno())
    require(identity_key(before) == identity_key(after)
            and identity_key(after) == identity_key(path.stat())
            and size == before.st_size, "stable complete retained read")
    return {"bytes": size, "sha256": h.hexdigest()}

def _read_bound(g, path, expected, saved_name, *, private=False):
    raw = stable(path, expected["bytes"])
    record = g.private("prior_metadata", raw) if private else g.put_raw(saved_name, raw)
    require(len(raw) == expected["bytes"] and digest(raw) == expected["sha256"],
            "fixed prior original bytes")
    return raw, record

def admit_head(g):
    p = g.plan["head"]
    root = canonical(p["root"])
    originals = {}
    for name, identity in p["public_members"].items():
        raw, _ = _read_bound(g, root / name, identity, "inputs/head/" + name)
        originals[name] = raw
    handoff_raw, _ = _read_bound(g, p["handoff_path"], p["handoff"],
                               "inputs/HEAD_ACTUAL_HANDOFF.original.json")
    handoff = parse(handoff_raw)
    files = handoff["files"]
    for name, raw in originals.items():
        require(files["science/" + name].encode("utf8") == raw,
                "exact normal handoff public-member binding")
    status = parse(files["OPERATOR_STATUS.original.json"])
    logs = parse(files["OPERATOR_LOGS.original.json"])
    start = parse(files["OPERATOR_START.original.json"])
    require(status["job_id"] == p["job_id"] and status["state"] == "succeeded"
            and status["exit_code"] == 0 and status["output_complete"] is True
            and status["output_durable"] is True and not status["timed_out"]
            and not status["cancelled"], "root-bound actual normal HEAD success")
    require(start["job"]["id"] == p["job_id"] and start["reused"] is False,
            "original single HEAD job")
    require(logs["job_id"] == p["job_id"], "normal logs bind original job")
    for stream in ("stdout", "stderr"):
        row = logs[stream]
        data = bytes.fromhex(row["bytes_hex"])
        require(row["offset"] == 0 and row["eof"] is True
                and row["next_offset"] == row["size"] == len(data)
                and data.decode("utf8") == row["text"]
                and status["log_bytes"][stream]["seen"] == len(data)
                and status["log_bytes"][stream]["stored"] == len(data)
                and status["log_synced"][stream] is True
                and status["log_truncated"][stream] is False
                and status["log_errors"][stream] is None,
                "complete durable normal HEAD streams")
    archive_raw, _ = _read_bound(g, p["archive"]["path"], p["archive"],
                                "inputs/HEAD_PUBLIC_ARCHIVE.original.zip")
    manifest = parse(originals["CONTROL_MANIFEST.json"])
    require(manifest["finalization_errors"] == [], "prior manifest has no seal error")
    with zipfile.ZipFile(io.BytesIO(archive_raw), "r") as archive:
        names = archive.namelist()
        expected_names = sorted([name for name, row in manifest["members"].items()
                                 if not row["private"]] + ["CONTROL_MANIFEST.json"])
        require(sorted(names) == expected_names and len(set(names)) == len(names)
                and archive.testzip() is None, "whole public HEAD archive CRC/closure")
        for name in names:
            require(not name.startswith("/") and ".." not in Path(name).parts
                    and not name.startswith("private/"), "public archive names")
            raw = archive.read(name)
            if name == "CONTROL_MANIFEST.json":
                require(raw == originals[name], "manifest exact archive binding")
            else:
                identity = manifest["members"][name]
                require(len(raw) == identity["bytes"] and digest(raw) == identity["sha256"],
                        "complete archived HEAD member identity")
        require(digest(archive.read("source/SOURCE_MANIFEST.json")) ==
                p["source_manifest_sha256"], "prior HEAD frozen source identity")
    result = parse(originals["RESULT.json"])
    process = parse(originals["PROCESS.json"])
    receipt = parse(originals["RECEIPT.json"])
    admission = parse(originals["ADMISSION.json"])
    require(result["status"] == process["status"] == receipt["status"] == "PASSED",
            "successful prior HEAD inner closure")
    require(process["error"] is None and receipt["error"] is None
            and process["finalization_errors"] == receipt["finalization_errors"] == [],
            "prior HEAD errors absent")
    for obj in (result, receipt, admission):
        require(obj["actual_source_commit"] == p["source_commit"]
                and obj["source_manifest_sha256"] == p["source_manifest_sha256"],
                "prior source identity consistent")
    require(process["job_before"] == process["job_after"] == p["job_id"],
            "prior HEAD job identity unchanged")
    require(receipt["public_archive"] ==
            {"bytes": p["archive"]["bytes"], "sha256": p["archive"]["sha256"]},
            "prior archive receipt identity")
    journal = originals["JOURNAL.jsonl"]
    close = parse(originals["JOURNAL_CLOSE.json"])
    rows = [parse(line) for line in journal.splitlines()]
    require(close["bytes"] == len(journal) and close["sha256"] == digest(journal)
            and close["events"] == len(rows) == 8
            and [r["sequence"] for r in rows] == list(range(1, 9))
            and rows[-1]["tag"] == close["last_tag"] == "ROLE_FINISHED",
            "complete prior HEAD journal")
    returned = result["result"]
    require(returned == parse(originals["RETURNED_HEAD_RESULT.json"])
            and returned["official_HEAD_authorized_and_identity_matched"] is True,
            "successful original HEAD return")
    require(returned["counts"] == process["counts"] == receipt["counts"] ==
            {"GET_requests": 0, "automatic_retries": 0, "opener_calls_started": 1,
             "opener_normal_returns": 1, "redirects_authorized": 1,
             "request_intents": 2, "responses_observed": 2, "responses_retained": 2},
            "fixed one-opener HEAD-only execution")
    private = {}
    for key in ("private_request", "private_response"):
        record = p[key]
        require(manifest["members"][record["path"]]["private"] is True
                and {k: manifest["members"][record["path"]][k]
                     for k in ("bytes", "sha256")} ==
                    {k: record[k] for k in ("bytes", "sha256")},
                "private prior metadata manifest binding")
        raw, saved = _read_bound(g, root / record["path"], record, "", private=True)
        private[key] = parse(raw)
    request, response = private["private_request"], private["private_response"]
    require(request["method"] == response["request_method"] == "HEAD"
            and response["status"] == 200
            and request["url"] == response["request_url"] == response["response_url"],
            "actual successful HEAD endpoint and method")
    u = urlsplit(response["response_url"])
    model = g.plan["model"]
    require(u.scheme == "https" and u.hostname == "us.aws.cdn.hf.co"
            and u.path == model["model_cdn_path"] and u.port in (None, 443)
            and u.username is None and u.password is None and not u.fragment,
            "same fixed model endpoint")
    headers = {}
    for key, value in response["headers"]:
        headers.setdefault(key.lower(), []).append(value)
    require(headers.get("etag") == [model["model_strong_etag"]]
            and headers.get("content-length") == [str(model["model_bytes"])]
            and headers.get("accept-ranges") == ["bytes"]
            and headers.get("content-encoding", []) in ([], ["identity"]),
            "actual HEAD length strong ETag and identity encoding")
    # The signed query remains private. Each new request uses the fixed official origin.
    answer = {"status": "PASSED", "head_job": p["job_id"],
              "head_source_commit": p["source_commit"],
              "strong_etag": model["model_strong_etag"],
              "model_bytes": model["model_bytes"], "cdn_path": model["model_cdn_path"],
              "old_prefix_verified_here": False, "old_signed_query_reused": False}
    g.put("HEAD_ADMISSION.json", answer)
    return answer

def copy_verified_prefix(g):
    p = g.plan["prefix"]
    original = canonical(p["path"])
    target = g.root / "assets/model.safetensors.partial"
    target.parent.mkdir(mode=0o700, exist_ok=True)
    h = hashlib.sha256()
    count = 0
    target_fd = os.open(str(target), os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
    before = after = None
    try:
        with original.open("rb") as source:
            before = os.fstat(source.fileno())
            require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                    and before.st_size == p["bytes"], "exact original prefix extent")
            while True:
                g.gate()
                raw = source.read(1048576)
                if not raw:
                    break
                write_all(target_fd, raw)
                require(os.pread(target_fd, len(raw), count) == raw,
                        "new prefix complete-write readback")
                h.update(raw)
                count += len(raw)
                g.add_payload(len(raw), new_network=False)
            after = os.fstat(source.fileno())
        os.fsync(target_fd)
    finally:
        try:
            os.fsync(target_fd)
        finally:
            os.close(target_fd)
    sync_directory(target.parent)
    answer = {"path": str(original), "bytes_read_and_copied": count,
              "sha256": h.hexdigest(),
              "expected_bytes": p["bytes"], "expected_sha256": p["sha256"],
              "before": list(identity_key(before)), "after": list(identity_key(after)),
              "new_partial": str(target), "old_file_modified": False}
    g.put("PREFIX_VERIFICATION.json", answer)
    require(identity_key(before) == identity_key(after)
            and identity_key(after) == identity_key(original.stat())
            and count == p["bytes"] and h.hexdigest() == p["sha256"],
            "actual entire old prefix identity before any GET")
    g.prefix_stat = identity_key(after)
    g.prefix_verified = True
    g.event("PREFIX_VERIFIED_BEFORE_NETWORK", {
        "bytes": count, "sha256": h.hexdigest(), "old_file_modified": False})
    return target
