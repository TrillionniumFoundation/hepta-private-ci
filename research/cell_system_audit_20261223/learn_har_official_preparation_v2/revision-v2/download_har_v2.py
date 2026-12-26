#!/usr/bin/env python3
"""One official archive acquisition. Requires a separately reviewed root GO."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = Path("/home/qian-qi/hepta-cell-fcf2-har-download-plan-20261223-v1")
OUT = ROOT / "download-attempt-v2"
PAGE = "https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones"
URL = "https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip"
CURATOR_MANIFEST = "818e71113ea0dc4b4a500e7534e6301d198e050e98c7c450031a0ca9fa2b6a88"
DESIGN_FREEZE = "54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd"
METADATA_SHA = "394254a9d98119527bebc9f244aad2a9d25411f665c87441b959c3ce4b03e9d2"
HTML_SHA = "b4d33e8a57ca637400598a45ea4f1c051d6fe2e2d567dd4cfb401cbe80312ae0"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
HEAD_SHA = "e5e8d0da10363d135bb5977a2b1057633669eb4b9d3f8c4b5e4c9b25a1af042c"
PRIOR_FAILURE_SHA = "1698c75481094cc6fbd472ba591da3bd417508c536a6c94a35c8c3f4207d1b05"
MAX_ARCHIVE = 80 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
CHUNK = 65536
CHANNELS = ("body_acc_x", "body_acc_y", "body_acc_z", "body_gyro_x", "body_gyro_y", "body_gyro_z")
PREFIX = "UCI HAR Dataset/"
REQUIRED = {PREFIX + "README.txt", PREFIX + "activity_labels.txt"}
for split in ("train", "test"):
    REQUIRED |= {PREFIX + split + "/subject_" + split + ".txt", PREFIX + split + "/y_" + split + ".txt"}
    REQUIRED |= {PREFIX + split + "/Inertial Signals/" + c + "_" + split + ".txt" for c in CHANNELS}

def require(value, message):
    if not value:
        raise RuntimeError(message)

def identity(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular unique file: " + str(path))
    sha = hashlib.sha256()
    blob = hashlib.sha1(b"blob " + str(before.st_size).encode("ascii") + b"\0")
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(CHUNK):
            size += len(block)
            sha.update(block)
            blob.update(block)
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "file changed during identity read")
    require(size == before.st_size, "complete file")
    return {"bytes": size, "sha256": sha.hexdigest(), "git_blob": blob.hexdigest()}

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def put_json(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(path.parent)
    return identity(path)

def guard_originals():
    originals = ROOT / "curator-original"
    manifest_path = originals / "SOURCE_MANIFEST_V1.json"
    require(identity(manifest_path)["sha256"] == CURATOR_MANIFEST, "original curator manifest")
    manifest = json.loads(manifest_path.read_bytes())
    require(manifest["schema"] == "hepta.learn.har-data.source.v1", "curator schema")
    require(len(manifest["files"]) == 6, "six curator sources")
    expected = {entry["path"] for entry in manifest["files"]}
    actual = {p.name for p in (originals / "source").iterdir() if p.suffix == ".py"}
    require(actual == expected, "exact curator source inventory")
    for entry in manifest["files"]:
        name = entry["path"]
        require(Path(name).name == name, "flat source path")
        actual = identity(originals / "source" / name)
        require(actual["bytes"] == entry["bytes"] and actual["sha256"] == entry["sha256"], "curator source identity")
    freeze_path = originals / "protocol/DESIGN_FREEZE_V2.json"
    require(identity(freeze_path)["sha256"] == DESIGN_FREEZE, "original design freeze")
    freeze = json.loads(freeze_path.read_bytes())
    for entry in freeze["files"]:
        require(Path(entry["path"]).name == entry["path"], "flat design path")
        actual = identity(originals / "protocol" / entry["path"])
        require(actual["bytes"] == entry["size"] and actual["sha256"] == entry["sha256"], "design original identity")
    require(identity(ROOT / "official-metadata-v1/RESULT.json")["sha256"] == METADATA_SHA, "official page receipt")
    require(identity(ROOT / "official-metadata-v1/OFFICIAL_PAGE.html")["sha256"] == HTML_SHA, "official page original")
    metadata = json.loads((ROOT / "official-metadata-v1/RESULT.json").read_bytes())
    require(metadata["absolute_download_hrefs"] == [URL] and metadata["official_archive_requests"] == 0,
            "metadata URL binding")
    require(identity(ROOT / "head-observation-v1/HTTP_RESPONSE.json")["sha256"] == HEAD_SHA,
            "separate HEAD observation identity; not proof of prior GET headers")
    require(identity(ROOT / "download-attempt-v1/DOWNLOAD_FAILURE.json")["sha256"] == PRIOR_FAILURE_SHA,
            "original failed GET preserved")
    require(identity(Path(sys.executable).resolve())["sha256"] == PYTHON_SHA, "actual Python identity")
    require(not [key for key in os.environ if key in ("LD_PRELOAD", "LD_LIBRARY_PATH")],
            "no unreviewed loader override")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # HTTPError metadata is retained; no redirect is followed.

def outer_inventory(path):
    """Central directory only: no member open/read/decompression or row parsing."""
    with zipfile.ZipFile(path, "r") as archive:
        entries = archive.infolist()
        require(0 < len(entries) <= 256, "outer inventory count")
        names = [entry.filename for entry in entries]
        require(len(names) == len(set(names)), "duplicate outer ZIP entry")
        require(sum(entry.file_size for entry in entries) <= MAX_EXPANDED, "outer expansion bound")
        result = []
        for entry in entries:
            name = entry.filename
            parsed = PurePosixPath(name)
            require(len(name) <= 256 and "\x00" not in name and "\\" not in name
                    and not parsed.is_absolute() and ".." not in parsed.parts
                    and name.rstrip("/") == parsed.as_posix() and name.rstrip("/") not in ("", "."),
                    "canonical relative ZIP name")
            kind = stat.S_IFMT(entry.external_attr >> 16)
            require(kind in (0, stat.S_IFREG, stat.S_IFDIR), "regular ZIP entry")
            require(kind == 0 or (kind == stat.S_IFDIR) == entry.is_dir(), "ZIP type consistency")
            require(entry.flag_bits & 1 == 0, "unencrypted ZIP")
            require(entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "ZIP compression")
            require(0 <= entry.file_size <= 128 * 1024 * 1024, "member extent")
            result.append({"name": name, "bytes": entry.file_size, "compressed_bytes": entry.compress_size,
                           "crc32": entry.CRC, "directory": entry.is_dir()})
        direct = REQUIRED <= set(names)
        nested = "UCI HAR Dataset.zip" in names
        require(direct != nested, "one unambiguous predeclared container mode")
        if nested:
            inner = archive.getinfo("UCI HAR Dataset.zip")
            require(not inner.is_dir() and 0 < inner.file_size <= MAX_ARCHIVE, "bounded nested container")
        return ("direct" if direct else "nested"), result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execution-go", type=Path, required=True)
    parser.add_argument("--execution-go-sha256", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.optimize == 0, "isolated nonoptimized Python")
    require(args.execution_go.resolve() == ROOT / "ROOT_DOWNLOAD_GO_V2.json", "root GO path")
    require(identity(args.execution_go)["sha256"] == args.execution_go_sha256, "explicit GO byte identity")
    go = json.loads(args.execution_go.read_bytes())
    expected = {
        "schema": "hepta.learn.har-download.go.v2", "status": "GO",
        "official_archive_download_authorized": True, "archive_url": URL,
        "source_manifest_sha256": CURATOR_MANIFEST, "design_freeze_sha256": DESIGN_FREEZE,
        "official_metadata_sha256": METADATA_SHA, "official_page_html_sha256": HTML_SHA,
        "output": str(OUT), "max_archive_bytes": MAX_ARCHIVE, "maximum_http_archive_requests": 1,
        "automatic_retry": False, "model_calls": 0, "training_runs": 0,
        "native_calls": 0, "reader_forwards": 0,
        "outer_directory_inventory_authorized": True, "member_payload_read_authorized": False,
        "head_metadata_sha256": HEAD_SHA, "prior_get_failure_sha256": PRIOR_FAILURE_SHA,
        "missing_content_type_requires_zip_structure": True,
        "required_zip_local_header_hex": "504b0304",
    }
    for name, value in expected.items():
        require(type(go.get(name)) is type(value) and go[name] == value, "GO field " + name)
    require(identity(Path(__file__))["sha256"] == go["downloader_sha256"], "downloader source identity")
    guard_originals()
    os.umask(0o077)
    OUT.mkdir(mode=0o700, parents=False, exist_ok=False)
    sync_dir(ROOT)
    started = time.monotonic_ns()
    cpu = time.process_time_ns()
    report = {"schema": "hepta.learn.har-download.result.v2", "status": "FAIL",
              "official_archive_request_attempts": 0, "confirmed_archive_bytes": 0,
              "body_read_api_calls": 0, "received_body_bytes": 0,
              "prior_failed_get_job_id": "1a2a52fc2d3-d253-16874",
              "prior_get_failure_sha256": PRIOR_FAILURE_SHA, "head_metadata_sha256": HEAD_SHA,
              "outer_directory_inventory_reads": 0, "member_payload_reads": 0,
              "dataset_rows_interpreted": 0, "model_calls": 0, "reader_forwards": 0,
              "native_calls": 0, "training_runs": 0, "automatic_retry": False,
              "archive_source": URL, "page_source": PAGE, "design_freeze_sha256": DESIGN_FREEZE,
              "source_manifest_sha256": CURATOR_MANIFEST, "execution_go_sha256": args.execution_go_sha256}
    try:
        put_json(OUT / "BEGIN.json", {"argv": sys.argv, "go": go, "python": sys.version,
                 "python_identity": identity(Path(sys.executable).resolve()),
                 "cold_dataset_before_attempt": True,
                 "scope": "acquire one original archive and inspect directory only; not curator or learning"})
        partial = OUT / "SOURCE.zip.partial"
        with partial.open("xb") as destination:
            destination.flush()
            os.fsync(destination.fileno())
            sync_dir(OUT)
            put_json(OUT / "HTTP_ATTEMPT_BEGIN.json", {
                "ordinal": 0, "url": URL, "method": "GET", "no_redirects": True, "no_proxy": True,
                "maximum_bytes": MAX_ARCHIVE, "socket_timeout_seconds": 30, "body_wall_budget_seconds": 150})
            report["official_archive_request_attempts"] = 1
            opener = urllib.request.build_opener(NoRedirect(), urllib.request.ProxyHandler({}))
            request = urllib.request.Request(URL, headers={"Accept": "application/zip, application/octet-stream",
                "Accept-Encoding": "identity", "User-Agent": "Hepta-HAR-frozen-data-acquisition/1.0"})
            try:
                try:
                    response = opener.open(request, timeout=30)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    # Preserve every original header pair before any response admission.
                    put_json(OUT / "HTTP_RESPONSE.json", {"status": response.status, "url": response.url,
                             "reason": str(response.reason), "headers": list(response.headers.raw_items())})
                    require(response.status == 200 and response.url == URL, "exact official archive response")
                    type_headers = response.headers.get_all("Content-Type", [])
                    require(len(type_headers) <= 1, "unambiguous Content-Type")
                    media = None if not type_headers else type_headers[0].split(";", 1)[0].strip().lower()
                    require(media is None or media in
                            ("application/zip", "application/x-zip-compressed", "application/octet-stream"),
                            "archive content type")
                    report["media_admission"] = ("MISSING_REQUIRES_ZIP_STRUCTURE" if media is None
                                                 else "DECLARED_SUPPORTED_BINARY_TYPE")
                    require(response.headers.get("Content-Encoding", "identity").lower() == "identity",
                            "literal archive bytes")
                    length_header = response.headers.get("Content-Length")
                    expected_length = None
                    if length_header is not None:
                        require(length_header.isdecimal(), "numeric Content-Length")
                        expected_length = int(length_header)
                        require(0 < expected_length <= MAX_ARCHIVE, "advertised archive extent")
                    put_json(OUT / "HTTP_ADMISSION.json", {"media": media,
                             "media_admission": report["media_admission"], "content_length": expected_length,
                             "required_zip_local_header_hex": "504b0304",
                             "complete_central_directory_and_declared_container_still_required": True})
                    while True:
                        require(time.monotonic_ns() - started <= 150_000_000_000, "body deadline")
                        report["body_read_api_calls"] += 1
                        block = response.read(CHUNK)
                        report["received_body_bytes"] += len(block)
                        require(time.monotonic_ns() - started <= 150_000_000_000, "body deadline after read")
                        if not block:
                            break
                        require(report["confirmed_archive_bytes"] + len(block) <= MAX_ARCHIVE, "archive byte ceiling")
                        first_block = report["confirmed_archive_bytes"] == 0
                        destination.write(block)
                        report["confirmed_archive_bytes"] += len(block)
                        if first_block:
                            require(block[:4] == b"PK\x03\x04", "ZIP local header prefix")
                    require(0 < report["confirmed_archive_bytes"] <= MAX_ARCHIVE, "nonempty complete archive")
                    if expected_length is not None:
                        require(report["confirmed_archive_bytes"] == expected_length, "complete HTTP body length")
            finally:
                destination.flush()
                os.fsync(destination.fileno())
        identity_before_move = identity(partial)
        final = OUT / "SOURCE.zip"
        os.link(partial, final)
        partial.unlink()
        sync_dir(OUT)
        require(identity(final) == identity_before_move, "complete archive unchanged at admission")
        report["archive"] = {"path": str(final), **identity_before_move}
        # Pin original bytes before even examining the central directory.
        put_json(OUT / "ARCHIVE_IDENTITY.json", report["archive"])
        report["outer_directory_inventory_reads"] = 1
        container, listing = outer_inventory(final)
        put_json(OUT / "OUTER_DIRECTORY.json", {"container": container, "members": listing,
                 "member_payload_reads": 0, "selection_depends_on_utility": False})
        guard_originals()
        require(identity(final) == identity_before_move, "archive drift")
        report.update(status="ARCHIVE_PINNED_NO_CURATOR_NO_MODEL", container=container,
                      archive_sha_is_newly_observed_not_preknown=True,
                      next_stage_requires_independent_curator_GO=True)
        put_json(OUT / "DOWNLOAD_RESULT.json", {
            **report, "wall_ns": time.monotonic_ns() - started, "cpu_ns": time.process_time_ns() - cpu,
            "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024})
        print(json.dumps({"status": report["status"], "archive": report["archive"], "container": container,
                          "model_calls": 0, "member_payload_reads": 0}, sort_keys=True))
    except BaseException:
        report["error"] = traceback.format_exc()
        report["wall_ns"] = time.monotonic_ns() - started
        report["cpu_ns"] = time.process_time_ns() - cpu
        report["partial_bytes_at_failure"] = [
            {"path": p.name, **identity(p)} for p in OUT.iterdir()
            if p.name in ("SOURCE.zip.partial", "SOURCE.zip") and p.is_file() and p.stat().st_nlink == 1]
        put_json(OUT / "DOWNLOAD_FAILURE.json", report)
        raise

if __name__ == "__main__":
    main()
