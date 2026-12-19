"""Data-only receipt of one fixed GitHub CI ZIP; never execute archive content."""
import hashlib, json, os, signal, stat, sys, time, zipfile
from pathlib import Path, PurePosixPath
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

START = time.monotonic()
ROOT = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-three-crate-original-50426317393-v1")
SIZE = 11937603
SHA = "6b67f9bf33355618d72856d98a31235463e74cda81e974abe36331e9fca4f547"
LIMIT = 134217728

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def checkpoint():
    need(time.monotonic() - START < 240, "DATA_READ_DEADLINE")

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def publish(name, raw):
    checkpoint()
    path = ROOT / name
    need(path.parent.is_dir() and not path.exists(), "FRESH_OWNED_OUTPUT")
    with path.open("xb") as target:
        need(target.write(raw) == len(raw), "SHORT_WRITE")
        target.flush()
        os.fsync(target.fileno())
    need(path.read_bytes() == raw, "READBACK_MISMATCH")
    return {"path": str(path), **pin(raw)}

def main():
    request = json.loads(sys.stdin.buffer.read(16385))
    need(set(request) == {"download_url"}, "EXACT_INPUT")
    url = request["download_url"]
    need(isinstance(url, str) and len(url) < 16000 and urlsplit(url).scheme == "https", "HTTPS_SIGNED_URL")
    need(ROOT.parent.resolve() == ROOT.parent and ROOT.parent.is_dir() and not os.path.lexists(ROOT), "FRESH_TASK")
    ROOT.mkdir(mode=0o700)
    (ROOT / "files").mkdir(mode=0o700)
    target = ROOT / "artifact.zip"
    count, digest = 0, hashlib.sha256()
    with urlopen(Request(url, headers={"Accept-Encoding": "identity"}), timeout=30) as response:
        need(response.status == 200 and response.headers.get("Content-Encoding", "identity") == "identity", "ZIP_RESPONSE")
        declared = response.headers.get("Content-Length")
        need(declared is None or declared == str(SIZE), "DECLARED_ZIP_SIZE")
        with target.open("xb") as stream:
            while True:
                checkpoint()
                block = response.read(min(65536, SIZE + 1 - count))
                if not block:
                    break
                count += len(block)
                need(count <= SIZE, "ZIP_BYTE_BOUND")
                need(stream.write(block) == len(block), "ZIP_SHORT_WRITE")
                digest.update(block)
            stream.flush()
            os.fsync(stream.fileno())
    need(count == SIZE and digest.hexdigest() == SHA, "ZIP_PUBLISHER_IDENTITY")
    raw_zip = target.read_bytes()
    need(len(raw_zip) == SIZE and hashlib.sha256(raw_zip).hexdigest() == SHA, "ZIP_DISK_IDENTITY")
    archive_pin = pin(raw_zip)
    del raw_zip
    entries, retained, total = [], [], 0
    with zipfile.ZipFile(target) as archive:
        infos = archive.infolist()
        names = [x.filename for x in infos]
        need(len(infos) <= 4096 and len(names) == len(set(names)), "ZIP_COUNT_UNIQUE_NAMES")
        need(sum(x.file_size for x in infos) <= LIMIT, "DECLARED_EXPANDED_BOUND")
        for number, item in enumerate(infos):
            checkpoint()
            name = item.filename
            path = PurePosixPath(name)
            need(name and not path.is_absolute() and ".." not in path.parts and "\\" not in name, "ZIP_PATH")
            mode = item.external_attr >> 16
            need(not stat.S_ISLNK(mode) and not (item.flag_bits & 1), "ZIP_NOT_ENCRYPTED_OR_LINK")
            need(item.file_size <= 16777216, "MEMBER_BOUND")
            body = archive.read(item)
            need(len(body) == item.file_size, "MEMBER_LENGTH")
            total += len(body)
            need(total <= LIMIT, "ACTUAL_EXPANDED_BOUND")
            entry = {"name": name, "compressed_bytes": item.compress_size, "crc32": item.CRC, **pin(body)}
            selected = (name in ("gate/execution_receipt.json", "gate/artifact_manifest.json", "gate/junit.xml",
                                 "workflow_steps.json", "workflow_context.json", "workflow_metadata.sha256")
                        or name.startswith("gate/logs/")
                        or name.startswith("setup/")
                        or (name.startswith("gate/stages/") and name.endswith("/snapshot.json")))
            if selected and not item.is_dir():
                saved = publish("files/%04d.bin" % number, body)
                entry["retained_path"] = saved["path"]
                retained.append(entry)
            entries.append(entry)
    report = {"schema": "hepta.fixed-three-crate-ci-zip-data-reception.v1",
        "run_id": 50426317393, "job_id": 155588655119, "artifact_id": 17289869224,
        "archive": {"path": str(target), **archive_pin},
        "member_count": len(entries), "expanded_bytes": total, "expanded_byte_limit": LIMIT,
        "entries": entries, "retained_members": retained,
        "all_members_crc_and_hash_checked": True,
        "source_or_binary_executed": False, "scientific_computation": False,
        "signed_download_url_retained_in_outputs": False,
        "elapsed_seconds_before_publication": time.monotonic() - START}
    report_raw = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
    need(len(report_raw) <= 2097152, "RECEIPT_BOUND")
    original = publish("RECEPTION.json", report_raw)
    print(json.dumps({"complete": True, "receipt": original, "archive": report["archive"],
                      "member_count": len(entries), "retained_count": len(retained),
                      "expanded_bytes": total}, sort_keys=True))

try:
    main()
except BaseException as exc:
    print(json.dumps({"complete": False, "error_type": type(exc).__name__,
                      "error_code": str(exc) if isinstance(exc, RuntimeError) else None,
                      "source_or_binary_executed": False}, sort_keys=True))
    sys.exit(1)
