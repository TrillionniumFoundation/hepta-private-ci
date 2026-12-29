"""Bounded read-only original-file and normal-envelope checks."""
from collections import Counter
import hashlib
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import zipfile
import zlib
from saved_words import json_bytes, require, sha, strict_json, same_json_words

ZIP_BYTES = 23530095
ZIP_SHA = "c672fbd4fea4b3e288ef08f8f13a8e4b8eb0bc093028b79aa2117428cd34e91e"
JOB = "1a2ba953e08-49c7-3072"
PROFILE = "ndu.portable-controlled-raw-state.public-cpu600.v1"
OUTPUT_CAP = 32 * 1024 ** 2


def pin(path):
    h, size = hashlib.sha256(), 0
    with Path(path).open("rb") as f:
        for data in iter(lambda: f.read(1024 * 1024), b""):
            h.update(data)
            size += len(data)
    return {"path": str(path), "bytes": size, "sha256": h.hexdigest()}


def match_pin(raw, value):
    return len(raw) == value["bytes"] and sha(raw) == value["sha256"]


class Audit:
    def __init__(self, out):
        self.out, self.written, self.checks = out, 0, 0
        self.groups = Counter()
    def check(self, condition, label, group="identity"):
        self.checks += 1
        self.groups[group] += 1
        require(condition, label)
    def write(self, name, data):
        rel = PurePosixPath(name)
        require(type(data) is bytes and not rel.is_absolute() and ".." not in rel.parts,
                "Original bytes and relative output path required")
        require(self.written + len(data) <= OUTPUT_CAP, "Readonly output hard cap")
        path = self.out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            require(f.write(data) == len(data), "Short audit write")
            f.flush()
            os.fsync(f.fileno())
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self.written += len(data)
        return {"path": str(path), "bytes": len(data), "sha256": sha(data)}
    def json(self, name, value):
        return self.write(name, json_bytes(value))


def unwrap(value):
    require(type(value) is dict, "Original mapping")
    if "content" not in value:
        return value
    require(value.get("isError") is False, "MCP error")
    texts = [x["text"] for x in value["content"] if x.get("type") == "text"]
    require(len(texts) == 1, "Exactly one original MCP JSON text")
    decoded = strict_json(texts[0])
    structured = value.get("structuredContent")
    require(structured is None or same_json_words(decoded, structured), "MCP content disagreement")
    return decoded


def normal(a, inputs):
    req = strict_json(inputs["normal_request"])
    start = unwrap(strict_json(inputs["normal_start"]))
    status = unwrap(strict_json(inputs["normal_status"]))
    logs = unwrap(strict_json(inputs["normal_logs"]))
    job = start["job"]
    a.check(job["id"] == status["job_id"] == logs["job_id"] == JOB, "Actual normal job")
    a.check(req["idempotency_key"] == job["idempotency_key"]
            == "ndu-portable-controlled-raw-state-local-qualification-29c21622-v1r2", "Actual normal key")
    for key in ("host", "executable", "args", "cwd"):
        a.check(same_json_words(req[key], job[key]), "Normal original request " + key)
    a.check(req["host"] == "rog" and req["timeout_seconds"] == 600
            and req["memory_max_bytes"] == 805306368 and req["cpu_quota_percent"] == 100
            and req["nice"] == 15, "Original outer resource profile")
    a.check(start["reused"] is False and job["launch_state"] == "launched"
            and start["launch"]["ok"] is True, "Original launch")
    a.check(status["state"] == "succeeded" and type(status["exit_code"]) is int
            and status["exit_code"] == 0 and status["output_complete"] is True
            and status["output_durable"] is True and status["timed_out"] is False
            and status["cancelled"] is False and status["automatic_retry"] is False,
            "Complete successful normal")
    for key in ("stdout", "stderr"):
        value = logs[key]
        raw = bytes.fromhex(value["bytes_hex"])
        a.check(value["offset"] == 0 and value["size"] == value["next_offset"] == len(raw)
                and value["eof"] is True, "Normal full stream " + key)
        a.check(status["log_bytes"][key] == {"seen": len(raw), "stored": len(raw)}
                and status["log_truncated"][key] is False and status["log_synced"][key] is True
                and status["log_errors"][key] is None, "Normal durable stream " + key)
        a.write("normal/" + key + ".original.bin", raw)
        if key == "stderr":
            a.check(raw == b"", "Original stderr empty")
        else:
            summary = strict_json(raw)
    a.check(summary["profile"] == PROFILE and summary["execution_revision"] == "v1r2"
            and summary["passed"] is True and summary["receipt_error"] is None,
            "Normal stdout result projection")
    return {"job_id": JOB, "request_digest": job["request_digest"], "host": "rog",
            "stdout_summary": summary, "cloud_execution_claimed": False}


def archive(a, path, receipt):
    whole = pin(path)
    a.check(whole["bytes"] == ZIP_BYTES and whole["sha256"] == ZIP_SHA, "Whole original ZIP identity")
    old = receipt["archive"]
    a.check(old["archive"]["bytes"] == ZIP_BYTES and old["archive"]["sha256"] == ZIP_SHA,
            "Receipt whole ZIP identity")
    with Path(path).open("rb") as f:
        f.seek(-22, os.SEEK_END)
        end = f.read(22)
    sig, disk, cddisk, ndisk, n, size, offset, comment = struct.unpack("<4s4H2LH", end)
    a.check(sig == b"PK\x05\x06" and disk == cddisk == comment == 0
            and ndisk == n == 18 and offset + size + 22 == ZIP_BYTES,
            "EOCD and physical EOF, no trailing bytes")
    rows, small = [], {}
    with zipfile.ZipFile(path) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        a.check(names == sorted(names) and len(set(names)) == len(names) == 18
                and names == [v["name"] for v in old["members"]], "Exact ordered archive inventory")
        for info, expected in zip(infos, old["members"]):
            rel = PurePosixPath(info.filename)
            a.check(not rel.is_absolute() and ".." not in rel.parts and "\\" not in info.filename
                    and not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16)
                    and info.compress_type == zipfile.ZIP_STORED and not (info.flag_bits & 1),
                    "Regular original archive member")
            h, crc, count = hashlib.sha256(), 0, 0
            chunks = [] if info.filename != "records/RETURNS.bin" else None
            with z.open(info) as stream:
                for data in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(data)
                    crc = zlib.crc32(data, crc)
                    count += len(data)
                    if chunks is not None:
                        chunks.append(data)
            a.check(count == info.file_size == expected["bytes"] and h.hexdigest() == expected["sha256"]
                    and (crc & 0xffffffff) == info.CRC and expected["CRC_and_EOF_checked"] is True,
                    "Whole member SHA/CRC/EOF " + info.filename)
            rows.append({"name": info.filename, "bytes": count, "sha256": h.hexdigest(),
                         "crc32": info.CRC, "eof": True})
            if chunks is not None:
                a.check(count <= 2 * 1024 ** 2, "Small-member memory cap")
                small[info.filename] = b"".join(chunks)
    a.check(sum(r["bytes"] + 512 + 2 * len(r["name"].encode()) for r in rows) + 65536
            == old["predeclared_uncompressed_bound"], "Original archive size bound")
    a.check(old["members_count"] == 18 and old["complete_member_sha_and_CRC_EOF"] is True,
            "Complete archive receipt")
    a.json("COMPLETE_ARCHIVE_READBACK.json", {"archive": whole, "members": rows})
    return small
