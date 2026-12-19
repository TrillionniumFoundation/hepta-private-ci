"""Independently verify the complete original encoder metadata archive; no model code."""
import base64
import hashlib
import json
from pathlib import Path
import resource
import stat
import sys
import time
import zipfile

ARCHIVE_SHA = "fe7e43a491a4b5f6ab980c7116ddd75650fc55f3efd2c113bc7f016e0f7f4a46"
RECEIPT_SHA = "3433c17dcd3227874871c29297f5e015c2eaccb33bf62028024d5b9f84b2653c"
ARCHIVE_GIT = "00f9387834dbe2c586b3d061accf05cebaa51ec6"
VERSION = "2050:56756911:323862:1797611858333025107:1797611858371023871"

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path, cap):
    need(path.is_file() and not path.is_symlink(), "regular local input")
    need(path.stat().st_size <= cap, "input cap")
    data = path.read_bytes()
    need(len(data) <= cap, "read cap")
    return data

def main(root):
    started = time.monotonic()
    delivery_raw = read(root / "RECEPTION_DELIVERY.json", 10000)
    need(sha(delivery_raw) == "bb5cbb53ef5154612c217655a509f188c3c1f784afdcc11bc434ed27964f77dc", "delivery identity")
    delivery = json.loads(delivery_raw)
    for row in delivery["metadata"]["raw_records"]:
        data = read(root / "raw_h" / row["name"], 100000)
        need(len(data) == row["bytes"] and sha(data) == row["sha256"], "original transport identity")
    status = json.loads(read(root / "raw_h/ARCHIVE_STATUS.h_original.json", 2000))
    need(status["job_id"] == "1a28a0417d9-774e-5dc6" and status["state"] == "succeeded" and status["exit_code"] == 0, "terminal job")
    need(status["output_complete"] and status["output_durable"] and status["terminal_publication_confirmed"], "durable terminal")
    need(not status["timed_out"] and not status["cancelled"], "no timeout")
    output = read(root / "archive_stdout.original.json", 20000)
    need(len(output) == 14070 and sha(output) == "8241f00c850f820b7e7b32361dde0cc4a9bac065ed51bac9002ac42b78c45b49", "archive stdout")
    transport = json.loads(read(root / "raw_h/ARCHIVE_READ.h_original.json", 50000))
    need(transport["job_id"] == status["job_id"], "read job")
    stream = transport["stdout"]
    need(stream["offset"] == 0 and stream["next_offset"] == stream["size"] == len(output) and stream["eof"], "full stdout")
    need(bytes.fromhex(stream["bytes_hex"]) == output == stream["text"].encode(), "lossless stdout")
    err = transport["stderr"]
    need(err["offset"] == err["next_offset"] == err["size"] == 0 and err["eof"] and err["bytes_hex"] == err["text"] == "", "empty stderr")
    receipt = json.loads(output)
    need(receipt["complete"] and receipt["upstream_metadata_complete"] and receipt["upstream_dependency_closure"] and not receipt["science_executed"], "archive receipt scope")
    parts = []
    offset = 0
    for i in range(5):
        item = json.loads(read(root / ("raw_h/ZIP_CHUNK_%03d.h_original.json" % i), 100000))
        data = base64.b64decode(item["data_base64"], validate=True)
        need(item["version"] == VERSION and item["size"] == 323862 and item["offset"] == offset, "same original version and cursor")
        need(sha(data) == item["chunk_sha256"] and item["next_offset"] == offset + len(data), "chunk hash and cursor")
        offset += len(data)
        need(item["eof"] == (i == 4), "chunk EOF")
        parts.append(data)
    archive = read(root / "original_metadata.zip", 400000)
    need(archive == b"".join(parts) and len(archive) == 323862 and sha(archive) == ARCHIVE_SHA, "full original archive")
    need(hashlib.sha1(b"blob " + str(len(archive)).encode() + b"\0" + archive).hexdigest() == ARCHIVE_GIT, "Git object identity")
    declared = {row["name"]: row for row in receipt["files"]}
    need(len(declared) == len(receipt["files"]) == 63 and receipt["raw_bytes"] == 1083436, "exact declared members")
    rows = []
    with zipfile.ZipFile(root / "original_metadata.zip") as z:
        infos = z.infolist()
        need(len(infos) == 63 and len({i.filename for i in infos}) == 63 and set(z.namelist()) == set(declared), "exact ZIP members")
        need(sum(i.file_size for i in infos) == 1083436, "raw total")
        for i in infos:
            need("/" not in i.filename and "\\" not in i.filename and not i.is_dir(), "flat regular member")
            need(not stat.S_ISLNK(i.external_attr >> 16) and i.file_size <= 150000, "member bound")
            data = z.read(i)
            row = declared[i.filename]
            need(len(data) == row["bytes"] and sha(data) == row["sha256"], "member CRC, bytes and full SHA")
            rows.append({"path": i.filename, "bytes": len(data), "sha256": sha(data), "crc_read": True})
        metadata_raw = z.read("metadata_receipt.json")
        need(len(metadata_raw) == 112477 and sha(metadata_raw) == RECEIPT_SHA, "actual metadata receipt")
        meta = json.loads(metadata_raw)
        originals = {r["path"]: r for r in meta["originals"]}
        need(len(originals) == len(meta["originals"]) == 62 and set(originals) | {"metadata_receipt.json"} == set(declared), "original manifest exact")
        for name, row in originals.items():
            need(row["bytes"] == declared[name]["bytes"] and row["sha256"] == declared[name]["sha256"], "both original manifests")
        need(len(meta["packages"]) == 38 and meta["metadata_complete"] and meta["dependency_closure"], "actual package metadata")
        need(meta["failures"] == [] and meta["dependency_violations"] == [], "metadata result")
        need(not meta["environment_prepared"] and not meta["model_loaded"] and not meta["encoder_accepted"], "no scientific overclaim")
    return {"schema": "hepta.encoder.metadata-archive.root-reception.v1", "accepted": True,
            "job_id": status["job_id"], "archive_bytes": len(archive), "archive_sha256": ARCHIVE_SHA,
            "archive_git": ARCHIVE_GIT, "member_count": len(rows), "raw_bytes": 1083436,
            "lossless_original_chunks": 5, "exact_original_manifest": True,
            "metadata_packages": 38, "dependency_closure": True, "files": rows,
            "model_or_science_executed": False, "environment_installation_accepted": False,
            "elapsed_seconds": time.monotonic() - started,
            "cpu_seconds": resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime}

if __name__ == "__main__":
    need(len(sys.argv) == 2, "one evidence directory")
    print(json.dumps(main(Path(sys.argv[1])), ensure_ascii=False, sort_keys=True, indent=2))
