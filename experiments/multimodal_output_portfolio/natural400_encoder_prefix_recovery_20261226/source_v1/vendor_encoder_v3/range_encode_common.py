"""Public-only input identities and normal terminal gates; no private payload access."""
from hashlib import sha256
from pathlib import Path
import re
from fresh_io import canonical, parse, stable, relative

SHA = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
SELECTED_SHA = "7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"
OLD_SOURCE_SHA = "2d7a0c1eba544116a1ce00bad1c5effdbc302061ceb8d4467a70b04b29146018"
SAVED_SOURCE_SHA = "ad479f93d1821ea40e3b88ffdfb532f54f675bd14e35370816c1bb213c69434b"
REMAINING_SOURCE_SHA = "c36ab08aa3a11c1f9751ec9f7b220ea3060e5c8ff040fd5bc2cf88257c4b9d22"
SAVED_COMMIT = "9466edd8c13636842806cc3efaabc985d031e930"
ENVIRONMENT_SOURCE_SHA = "e1a9d43e1fb20d83d1f18b9523bf8a223b82116d771c05ebce130b59ea5b1d38"
ENVIRONMENT_COMMIT = "6b430486434a8ed21b4817a257b54056b7a03f9e"
MODEL_SOURCE_SHA = "33aaa27262e62b103d2034b46c8824c2f401c9e5dd7e8466d2ef54b507206e8c"
MODEL_COMMIT = "fbb45c396c3575fd10f9e44608cf58a3dd79fb80"
TASKS = "/home/qian-qi/HeptaRuntimeTasks/"
SAVED_ROOT = TASKS + "ndu-saved-range-window-admission-29c21622-20261226-v2/first_readback_v2"
REMAINING_ROOT = TASKS + "ndu-remaining-range-windows-29c21622-20261226-v3"
ENVIRONMENT_ROOT = TASKS + "ndu-embeddinggemma2-recovery-20261226-v4/environment_v4"
MODEL_ROOT = TASKS + "ndu-embeddinggemma2-bounded-model-resume-20261226-v3/first_resume_v3"
PYTHON = ENVIRONMENT_ROOT + "/venv/bin/python"
PYTHON_SHA = "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
ORDER = ("P25_05", "P30_113", "P18_08", "P31_06", "P29_02", "P05_08", "P35_103", "P27_101",
         "P10_03", "P19_06", "P21_01", "P01_103", "P20_04", "P23_02", "P13_05", "P24_01")

def need(value, message):
    if not value:
        raise ValueError(message)

def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def pin(value):
    need(type(value) is dict and set(value) == {"bytes", "sha256"}, "Exact byte identity")
    need(type(value["bytes"]) is int and value["bytes"] >= 0
         and type(value["sha256"]) is str and SHA.fullmatch(value["sha256"]), "Canonical byte identity")
    return value

def plain_json(raw):
    value = parse(raw)
    # Accept either the exact normal SDK JSON body or its retained MCP envelope.
    if type(value) is dict and "content" in value:
        need(value.get("isError") is False, "Successful original normal tool envelope")
        if value.get("structuredContent") is not None:
            return value["structuredContent"]
        texts = [r["text"] for r in value["content"] if r.get("type") == "text"]
        need(len(texts) == 1, "One original normal JSON body")
        value = parse(texts[0])
    need(type(value) is dict, "Original JSON object")
    return value

def normal_pair(status_raw, logs_raw, expected_job):
    status, logs = plain_json(status_raw), plain_json(logs_raw)
    need(type(expected_job) is str and expected_job, "Actual producer normal job")
    need(status.get("job_id") == expected_job == logs.get("job_id")
         and status.get("state") == "succeeded" and type(status.get("exit_code")) is int
         and status["exit_code"] == 0 and status.get("timed_out") is False
         and status.get("cancelled") is False and status.get("automatic_retry") is False,
         "Original normal successful terminal, without retry")
    need(status.get("output_complete") is True and status.get("output_durable") is True
         and status.get("terminal_publication_confirmed") is True, "Complete durable terminal")
    stream_ids = {}
    for name in ("stdout", "stderr"):
        row = logs[name]
        need(type(row) is dict and row.get("offset") == 0 and row.get("eof") is True
             and type(row.get("size")) is int and 0 <= row["size"] <= 1048576,
             "One complete bounded original stream")
        words = row.get("bytes_hex")
        need(type(words) is str and re.fullmatch(r"(?:[0-9a-f]{2})*", words) is not None,
             "Canonical stream original hex")
        raw = bytes.fromhex(words)
        need(len(raw) == row["size"] == row["next_offset"]
             and raw.decode("utf8") == row.get("text"), "Original stream byte/text agreement")
        need(status["log_bytes"][name] == {"seen": len(raw), "stored": len(raw)}
             and status["log_synced"][name] is True
             and status["log_truncated"][name] is False
             and status["log_errors"][name] is None, "No missing or truncated normal stream")
        stream_ids[name] = identity(raw)
    return {"job_id": expected_job, "exit_code": 0, "complete": True, "durable": True,
            "status": identity(status_raw), "logs": identity(logs_raw), "streams": stream_ids}

class PublicReader:
    """Every complete public read is retained before hash/schema assertions."""
    def __init__(self, output):
        self.output = output
        self.sequence = 0
        self.control_bytes = 0
        self.payload_bytes = 0

    def retain(self, label, raw, payload=False):
        self.sequence += 1
        name = label if payload else "admitted_inputs/%04d_%s" % (self.sequence, label)
        self.output.put(name, raw)
        if payload:
            self.payload_bytes += len(raw)
            need(self.payload_bytes <= 128 * 1024**2, "Fixed public payload read budget")
        else:
            self.control_bytes += len(raw)
            need(self.control_bytes <= 32 * 1024**2, "Fixed public control read budget")
        return raw

    def absolute(self, record, label, cap=2*1024**2):
        need(type(record) is dict and set(record) == {"path", "bytes", "sha256"},
             "Pinned public absolute input")
        need(type(record["path"]) is str and "private" not in Path(record["path"]).parts,
             "Private path is outside encoder input capability")
        self.output.check()
        raw = stable(record["path"], cap)
        self.retain(label, raw)
        need(identity(raw) == {k: record[k] for k in ("bytes", "sha256")}, "Public absolute original differs")
        return raw

    def relative(self, root, name, record, label, cap=8*1024**2, payload=False):
        pin(record)
        need("private" not in name.split("/"), "Private relative path is outside encoder capability")
        self.output.check()
        raw = stable(relative(root, name), cap)
        self.retain(label, raw, payload=payload)
        need(identity(raw) == record, "Public original differs: " + name)
        return raw

    def normal(self, record, label):
        need(type(record) is dict and set(record) == {"job_id", "status", "logs"}, "Exact normal binding")
        status = self.absolute(record["status"], label + "_normal_status.json")
        logs = self.absolute(record["logs"], label + "_normal_logs.json", 4*1024**2)
        return normal_pair(status, logs, record["job_id"])

def archive_authority(authority, receipt, normal):
    need(type(authority) is dict and set(authority) == {
        "archive", "normal_job_id", "complete_archive_verified_by_root",
        "source_and_payloads_verified_by_root", "private_target_binding_verified_by_root"},
        "Explicit root predecessor authority")
    pin(authority["archive"])
    need(authority["normal_job_id"] == normal["job_id"]
         and authority["complete_archive_verified_by_root"] is True
         and authority["source_and_payloads_verified_by_root"] is True
         and authority["private_target_binding_verified_by_root"] is True,
         "Root must first independently accept full original producer archive")
    need({k: receipt[k] for k in ("bytes", "sha256")} == authority["archive"],
         "Actual archive receipt and root authority differ")
    return {"archive": authority["archive"], "normal_job_id": normal["job_id"],
            "scope": "Root verified the full private archive; this consumer reads only public controls and payloads.",
            "consumer_read_private_archive": False, "cryptographic_attestation": False}

def member_map(value):
    members = value.get("members")
    if type(members) is list:
        out = {}
        for row in members:
            need(type(row) is dict and set(row) == {"name", "bytes", "sha256"}, "Exact member record")
            name = row["name"]
            need(name not in out, "Unique member")
            out[name] = pin({k: row[k] for k in ("bytes", "sha256")})
        return out
    need(type(members) is dict, "Original complete member map")
    for value in members.values():
        need(type(value) is dict and set(value) >= {"bytes", "sha256"}, "Complete member byte identity")
        pin({k: value[k] for k in ("bytes", "sha256")})
    return {k: {w: v[w] for w in ("bytes", "sha256")} for k, v in members.items()}

def joined_membership(members, controls, exempt=()):
    for name, record in controls.items():
        if name not in exempt:
            need(members.get(name) == record, "Public control lacks original archive membership: " + name)
