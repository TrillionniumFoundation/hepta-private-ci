"""Local consistency of complete formal Kaggle bytes; never a provider authority."""
import hashlib
import json
import re
import cloud_collection as C

PROFILE_PIN = dict(bytes=8115, sha256="1fe44cb8e162a04f5494c32185a3e159dc87839c22217236f3aa9760ae53bac9")
CREATION = "SaveKernel.targetless-new-title.v1"
IDENTITY = ("request_id", "input_digest", "notebook_ref", "notebook_version")
MANIFEST = "KAGGLE_MANIFEST.json"


def canonical(value):
    # Exact official kaggle_jobs.canonical: ensure_ascii=False and NO newline.
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def hashed(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def count(x, target=None):
    return type(x) is int and x >= 0 and (target is None or x == target)


def valid_pin(row):
    if (not isinstance(row, dict) or set(row) != {"bytes", "sha256"}
            or not count(row["bytes"]) or not isinstance(row["sha256"], str)
            or not C.HEX.fullmatch(row["sha256"])):
        raise ValueError("complete exact size/SHA pin")
    return row


def original(raw, expected, work, budget):
    C.tick(work, budget, "kaggle_original_receipts_attempted")
    if len(raw) > 2<<20 or C.pin(raw) != valid_pin(expected):
        raise ValueError("whole original formal response bytes")
    envelope = C.decode(raw)
    if envelope.get("ok") is not True or not isinstance(envelope.get("result"), dict):
        raise ValueError("original official CLI operation not successful")
    C.tick(work, budget, "kaggle_original_receipts_completed")
    return envelope["result"]


def path_name(name):
    if (not isinstance(name, str) or not name or name.startswith("/")
            or any(c in name for c in ("\\", "\0", ":"))
            or any(p in ("", ".", "..") for p in name.split("/"))):
        raise ValueError("complete relative original artifact name")
    return name


def bind(originals, expected, profile_raw, job, work, budget):
    if C.pin(profile_raw) != PROFILE_PIN:
        raise ValueError("exact frozen four-original-batch Kaggle execution profile")
    p = C.decode(profile_raw)
    i = expected["ordinal"]
    if type(i) is not int or not 0 <= i < 4:
        raise ValueError("original four-job ordinal")
    item = p["jobs"][i]
    if (p["status"] != "FROZEN_FOR_FOUR_ORIGINAL_KAGGLE_BATCHES"
            or (item["fit"], item["domain"], item["original_code"]) != (job["fit"], job["domain"], job["code"])
            or expected["request_id"] != item["provider_request_id"]
            or expected["provider_source_files"] != p["provider_source_files"]
            or expected["official_wrapper"] != p["official_wrapper"]):
        raise ValueError("old scientific program and independent provider-source identity")
    rows = {k: original(originals[k], expected["receipts"][k], work, budget)
            for k in ("submit", "status", "download")}
    submit, status, download = (rows[k] for k in ("submit", "status", "download"))
    intent = dict(source_sha256=valid_pin(expected["provider_code"])["sha256"],
        timeout_seconds=600, accelerator="cpu", internet=True, kernel_type="script", language="python",
        is_private=True, dataset_sources=[], kernel_sources=[], model_sources=[], competition_sources=[])
    for row in (submit, status):
        account = row["account"]
        if (row["schema"] != "hepta-kaggle-job-v1" or row["request_id"] != expected["request_id"]
                or canonical(row["intent"]) != canonical(intent) or row["input_digest"] != hashed(intent)
                or row["creation_protocol"] != CREATION or row["submission_state"] != "ACCEPTED"
                or row["remote_submission_state"] != "ACKNOWLEDGED" or row["remote_effect_unknown"] is not False
                or row.get("invalid_inputs") or not count(row["notebook_version"], 1)
                or not count(row["kernel_id"]) or row["kernel_id"] <= 0
                or account["authenticated"] is not True or not isinstance(account["username"], str)
                or hashlib.sha256(account["username"].casefold().encode()).hexdigest()
                    != p["official_wrapper"]["expected_account_casefold_sha256"]
                or not re.fullmatch(re.escape(account["username"])+r"/hepta-[a-z0-9-]+", row["notebook_ref"])):
            raise ValueError("original targetless private CPU/version1 job binding")
    if (any(status[k] != submit[k] for k in IDENTITY+("kernel_id",))
            or (submit.get("kernel_session_id") is not None and status.get("kernel_session_id") != submit["kernel_session_id"])
            or status["remote_state"] != "COMPLETE" or status["identity_verified"] is not True
            or status.get("observed_remote") is not True):
        raise ValueError("original observed COMPLETE and full private/source identity")
    if (download["schema"] != "hepta-kaggle-download-v1"
            or any(download[k] != status[k] for k in IDENTITY)
            or not count(download["notebook_version"], 1)
            or download["remote_manifest_verified"] is not True or download["remote_manifest_name"] != MANIFEST
            or download["verification_policy"] != "manifest-and-http-v1"
            or not count(download["total_bytes"]) or download["total_bytes"] > 512<<20):
        raise ValueError("original full HTTP/manifest collection, no cache provenance substitution")
    files = download["files"]
    if not isinstance(files, list) or not 1 <= len(files) <= 128 or download["files_manifest_sha256"] != hashed(files):
        raise ValueError("complete official file-list canonical commitment")
    seen = {}
    for f in files:
        name = path_name(f["path"])
        pin = valid_pin({k:f[k] for k in ("bytes", "sha256")})
        if (name in seen or pin["bytes"] > 128<<20 or f["http_content_length_verified"] is not True
                or not count(f["http_content_length"]) or f["http_content_length"] != pin["bytes"]):
            raise ValueError("every complete fixed-version artifact needs original verified HTTP length")
        seen[name] = pin
    if MANIFEST not in seen or sum(x["bytes"] for x in seen.values()) != download["total_bytes"]:
        raise ValueError("whole output coverage and cumulative byte budget")
    C.tick(work, budget, "kaggle_complete_provider_chains_verified")
    return dict(profile=p, records=rows, files=seen)


def console(original_pages, pins, status, work, budget):
    """Authenticate every original page and the complete unsanitized stream-array snapshot."""
    if not 1 <= len(original_pages) == len(pins) <= 1024:
        raise ValueError("one complete bounded original log snapshot")
    chunks = []; offset = 0; identity = None; generation = None
    for index, (raw, pin) in enumerate(zip(original_pages, pins)):
        r = original(raw, pin, work, budget)
        if any(r[k] != status[k] for k in ("request_id", "notebook_ref", "notebook_version")):
            raise ValueError("same original fixed-version provider console")
        if (r["redacted"] is not False or not isinstance(r["text"], str)
                or not isinstance(r["cursor"], str) or not re.fullmatch(r"\d+:\d+", r["cursor"])
                or not re.fullmatch(r"\d+:\d+", r["next_cursor"])):
            raise ValueError("complete original unredacted UTF8 log pages")
        g, start = map(int, r["cursor"].split(":")); ng, end = map(int, r["next_cursor"].split(":"))
        snapshot = valid_pin({"bytes":r["snapshot_bytes"], "sha256":r["snapshot_sha256"]})
        if identity is None: identity, generation = snapshot, g
        data = r["text"].encode()
        if (identity != snapshot or g != generation or ng != generation or start != offset
                or end != offset+len(data) or end > snapshot["bytes"] or snapshot["bytes"] > 8<<20
                or type(r["eof"]) is not bool or r["eof"] != (end == snapshot["bytes"])
                or (r["eof"] and index != len(original_pages)-1)):
            raise ValueError("one original gap-free immutable provider snapshot")
        chunks.append(data); offset=end
    raw = b"".join(chunks)
    if offset != identity["bytes"] or C.pin(raw) != identity:
        raise ValueError("whole provider console SHA and EOF")
    streams = C.decode(raw)
    if not isinstance(streams, list):
        raise ValueError("actual Kaggle provider console stream-array format")
    stdout = []
    for item in streams:
        if not isinstance(item, dict) or item.get("stream_name") not in ("stdout", "stderr") or not isinstance(item.get("data"), str):
            raise ValueError("original provider log stream record")
        if item["stream_name"] == "stdout": stdout.append(item["data"])
    ack = []
    for line in "".join(stdout).splitlines():
        if not line.strip(): continue
        try: row = C.decode(line)
        except (ValueError, UnicodeError): continue
        if isinstance(row, dict) and row.get("schema") == "hepta-upper-kaggle-final-ack-v1": ack.append(row)
    if len(ack) != 1 or ack[0]["request_id"] != status["request_id"] or ack[0]["complete_provider_terminal_required"] is not True:
        raise ValueError("one actual matching outer console final ACK")
    C.tick(work, budget, "kaggle_whole_console_snapshots_verified")
    return ack[0], identity
