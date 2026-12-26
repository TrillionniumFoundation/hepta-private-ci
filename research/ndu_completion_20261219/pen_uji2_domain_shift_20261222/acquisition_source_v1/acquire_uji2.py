"""One official UCI-177 metadata lookup and one ZIP identity observation; no conversion/model."""
import hashlib
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import time
import urllib.parse
import urllib.request
import zipfile

ROOT = Path("/home/qian-qi/.cache/ndu-pen-uji2-domain-282018167c22-v1")
SOURCE = ROOT / "acquisition_source_v1/acquire_uji2.py"
INPUT = ROOT / "acquired_v1"
OUTPUT = ROOT / "acquisition_run_v1"
PAGE = "https://archive.ics.uci.edu/dataset/177/uji%2Bpen%2Bcharacters%2Bversion%2B2"
PAGE_CAP = 1024**2
ZIP_CAP = 8 * 1024**2
MEMBERS = {"uji2.names": 65536, "ujipenchars2.txt": 16 * 1024**2}
START = time.monotonic()
DEADLINE, FINAL = START + 100, START + 115
WORK = dict(network_attempts=0, page_reads=0, zip_reads=0,
    network_requested_bytes=0, network_returned_bytes=0,
    local_read_attempts=0, local_reserved_bytes=0, local_read_calls=0,
    local_requested_bytes=0, local_returned_bytes=0,
    write_attempts=0, write_reserved_bytes=0, write_returned_bytes=0,
    fsync_calls=0, member_read_reservations=0, member_reserved_bytes=0,
    member_read_calls=0, member_requested_bytes=0,
    expanded_bytes=0, page_anchors=0, mkdir_calls=0)

def need(ok, name):
    if not ok:
        raise ValueError(name)

def checkpoint(final=False):
    need(time.monotonic() < (FINAL if final else DEADLINE), "absolute_acquisition_deadline")

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def read(path, cap):
    checkpoint(True)
    s = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(s.st_mode)
         and s.st_nlink == 1 and 0 <= s.st_size <= cap, "bounded_single_link_local_file")
    amount = s.st_size + 1
    need(WORK["local_read_attempts"] < 8 and
         WORK["local_reserved_bytes"] + amount <= 32 * 1024**2, "local_read_cap")
    WORK["local_read_attempts"] += 1
    WORK["local_reserved_bytes"] += amount
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        need(stamp(os.fstat(f.fileno())) == stamp(s), "local_open_identity")
        WORK["local_read_calls"] += 1
        WORK["local_requested_bytes"] += amount
        raw = f.read(amount)
        WORK["local_returned_bytes"] += len(raw)
        need(stamp(os.fstat(f.fileno())) == stamp(s) == stamp(path.lstat())
             and len(raw) == s.st_size, "local_whole_identity")
    return raw, stamp(s)

def fsync(fd):
    need(WORK["fsync_calls"] < 10, "fixed_fsync_count")
    WORK["fsync_calls"] += 1
    os.fsync(fd)

def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fsync(fd)
    finally:
        os.close(fd)

def write(path, raw):
    checkpoint(True)
    caps = {INPUT / "uji2.zip": ZIP_CAP, OUTPUT / "OFFICIAL_PAGE.html": PAGE_CAP,
        OUTPUT / "PAGE_PARTIAL.html": PAGE_CAP + 1,
        OUTPUT / "ZIP_PARTIAL.bin": ZIP_CAP + 1, OUTPUT / "RESULT.json": 131072}
    need(path in caps and len(raw) <= caps[path] and
         path.parent.resolve(strict=True) == path.parent and
         WORK["write_attempts"] < 4 and
         WORK["write_reserved_bytes"] + len(raw) <= 20 * 1024**2, "fixed_write_cap")
    WORK["write_attempts"] += 1
    WORK["write_reserved_bytes"] += len(raw)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb") as f:
        n = f.write(raw)
        WORK["write_returned_bytes"] += n
        need(n == len(raw), "whole_create_only_write")
        f.flush()
        fsync(f.fileno())
    sync(path.parent)
    returned, meta = read(path, len(raw))
    need(returned == raw and stat.S_IMODE(meta[2]) == 0o600, "whole_created_file_readback")
    return dict(path=str(path), pin=pin(raw), metadata=meta, full_readback=True)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("no_redirect_no_second_request")

def receive(opener, kind, url, cap, raw, record):
    need(kind in ("page", "zip") and not raw, "one_empty_fixed_response")
    response = None
    original_error = None
    try:
        checkpoint()
        need(WORK["network_attempts"] == (0 if kind == "page" else 1), "fixed_request_order")
        WORK["network_attempts"] += 1
        response = opener.open(urllib.request.Request(url,
            headers={"Accept-Encoding": "identity"}), timeout=10)
        need(response.status == 200 and response.geturl() == url, "one_exact_HTTPS_response")
        lengths = response.headers.get_all("Content-Length", [])
        encodings = response.headers.get_all("Content-Encoding", [])
        need(len(lengths) <= 1 and len(encodings) <= 1 and
             (not encodings or encodings[0] == "identity"), "unambiguous_identity_transport")
        declared = lengths[0] if lengths else None
        need(declared is None or (re.fullmatch(r"[0-9]{1,20}", declared) and
             0 < int(declared) <= cap), "bounded_declared_length_if_present")
        ctype = response.headers.get("Content-Type")
        need(ctype is None or len(ctype) <= 256, "bounded_response_type_record")
        record["responses"][kind] = dict(url=url, status=response.status,
            declared_length=declared, content_type=ctype)
        while True:
            checkpoint()
            field = kind + "_reads"
            need(WORK[field] < (64 if kind == "page" else 256), "network_read_calls")
            amount = min(65536, cap + 1 - len(raw))
            need(amount > 0 and WORK["network_requested_bytes"] + amount <= 20 * 1024**2,
                 "network_before_read_budget")
            WORK[field] += 1
            WORK["network_requested_bytes"] += amount
            block = response.read(amount)
            WORK["network_returned_bytes"] += len(block)
            raw.extend(block)
            need(len(raw) <= cap, "bounded_response_before_parse")
            if not block:
                break
        need(len(raw) > 0 and (declared is None or len(raw) == int(declared)), "whole_response_length")
        record["responses"][kind]["observed"] = pin(raw)
    except BaseException as exc:
        original_error = exc
        raise
    finally:
        if response is not None:
            try:
                response.close()
            except BaseException as exc:
                if original_error is None:
                    raise
                record["cleanup_errors"].append(dict(stage=kind + "_close",
                    type=type(exc).__name__, message=str(exc)[:2000]))

class DownloadLink(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.current = None
        self.matches = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            WORK["page_anchors"] += 1
            need(WORK["page_anchors"] <= 4096 and self.current is None, "bounded_non_nested_anchors")
            self.current = ([v for k, v in attrs if k == "href"], [])

    def handle_data(self, text):
        if self.current is not None:
            self.current[1].append(text)
            need(sum(map(len, self.current[1])) <= 1024, "bounded_anchor_label")

    def handle_endtag(self, tag):
        if tag != "a" or self.current is None:
            return
        hrefs, texts = self.current
        self.current = None
        label = " ".join("".join(texts).split())
        if not re.fullmatch(r"Download(?:\s*\([^)]{1,80}\))?", label):
            return
        need(len(hrefs) == 1 and isinstance(hrefs[0], str) and len(hrefs[0]) <= 512,
             "one_official_download_href")
        url = urllib.parse.urljoin(PAGE, hrefs[0])
        parsed = urllib.parse.urlsplit(url)
        path = urllib.parse.unquote(parsed.path, errors="strict")
        need(parsed.scheme == "https" and parsed.netloc == "archive.ics.uci.edu"
             and not parsed.query and not parsed.fragment and
             re.fullmatch(r"/static/public/177/[A-Za-z0-9][A-Za-z0-9+_.-]{0,180}\.zip", path),
             "only_same_official_dataset_177_archive")
        self.matches.append(dict(label=label, href=hrefs[0], resolved_url=url))
        need(len(self.matches) <= 1, "unique_official_download_anchor")

def inspect_zip(raw, record):
    checkpoint()
    pos = raw.rfind(b"PK\x05\x06", max(0, len(raw) - 65557))
    need(pos >= 0 and pos + 22 <= len(raw), "bounded_zip_EOCD")
    _, disk, cd_disk, on_disk, total, cd_bytes, cd_start, comment = struct.unpack_from("<4s4H2LH", raw, pos)
    need(disk == cd_disk == 0 and on_disk == total == 2 and comment <= 1024
         and pos + 22 + comment == len(raw) and 0 < cd_bytes <= 8192
         and 0 < cd_start and cd_start + cd_bytes == pos, "exact_two_member_non_ZIP64_archive")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        need(len(members) == 2 and {m.filename for m in members} == set(MEMBERS),
             "exact_official_member_names")
        record["members"] = []
        ranges = []
        for m in members:
            mode = m.external_attr >> 16
            need(not m.is_dir() and not m.flag_bits & ((1 << 0) | (1 << 6) | (1 << 13))
                 and stat.S_IFMT(mode) in (0, stat.S_IFREG) and
                 m.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                 and 0 < m.file_size <= MEMBERS[m.filename] and
                 0 <= m.compress_size <= ZIP_CAP and 0 <= m.header_offset < cd_start,
                 "two_bounded_regular_unencrypted_members")
            off = m.header_offset
            need(off + 30 <= cd_start and raw[off:off + 4] == b"PK\x03\x04", "local_header_bound")
            fields = struct.unpack_from("<4s5H3L2H", raw, off)
            name_len, extra_len = fields[-2:]
            end = off + 30 + name_len + extra_len + m.compress_size
            need(0 < name_len <= 128 and extra_len <= 2048 and end <= cd_start,
                 "bounded_local_name_extra_payload")
            ranges.append((off, end))
            record["members"].append(dict(name=m.filename, bytes=m.file_size,
                compressed_bytes=m.compress_size, crc32=m.CRC, method=m.compress_type,
                flags=m.flag_bits, local_header_offset=off))
        ordered = sorted(ranges)
        need(ordered[0][1] <= ordered[1][0], "nonoverlapping_member_payloads")
        for name in sorted(MEMBERS):
            checkpoint()
            m = archive.getinfo(name)
            amount = m.file_size + 1
            need(WORK["member_read_reservations"] + 2 <= 4 and
                 WORK["member_reserved_bytes"] + amount + 1 <= sum(MEMBERS.values()) + 4,
                 "bounded_two_member_expansion")
            WORK["member_read_reservations"] += 2
            WORK["member_reserved_bytes"] += amount + 1
            with archive.open(m) as stream:
                WORK["member_read_calls"] += 1
                WORK["member_requested_bytes"] += amount
                payload = stream.read(amount)
                WORK["expanded_bytes"] += len(payload)
                need(len(payload) == m.file_size, "whole_member_CRC_size")
                WORK["member_read_calls"] += 1
                WORK["member_requested_bytes"] += 1
                need(stream.read(1) == b"", "whole_member_EOF")
            record["opened_members"][name] = pin(payload)

def main():
    record = dict(schema="hepta.pen.uji2.fixed-acquisition.v1", passed=False,
        stage="identity_observation_only", page_url=PAGE, resolved_archive_url=None,
        dataset_id=177, doi="10.24432/C5FG8S",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        expected_archive_pin=None, observed_archive_pin=None, responses={}, members=[],
        opened_members={}, outputs={}, first_error=None, cleanup_errors=[],
        payloads_extracted_to_files=0, samples_selected=0, model_calls=0, fits=0,
        converter_called=False, evaluation_authorized=False, automatic_retry=False)
    page_raw, raw = bytearray(), bytearray()
    made = False
    source_before = None
    try:
        need(len(sys.argv) == 3 and sys.argv[1] == "--source-sha256" and
             re.fullmatch(r"[0-9a-f]{64}", sys.argv[2]), "Root_source_digest_argument")
        need(sys.executable == "/usr/bin/python3.14" and
             sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and __debug__, "fixed_stdlib_startup")
        need(Path(__file__).resolve() == SOURCE and ROOT.resolve(strict=True) == ROOT
             and not os.path.lexists(INPUT) and not os.path.lexists(OUTPUT),
             "create_only_fixed_acquisition_roots")
        original, source_before = read(SOURCE, 65536)
        need(pin(original)["sha256"] == sys.argv[2], "whole_acquisition_source")
        record["source_before"] = dict(pin=pin(original), metadata=source_before)
        OUTPUT.mkdir(mode=0o700)
        WORK["mkdir_calls"] += 1
        made = True
        sync(ROOT)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        receive(opener, "page", PAGE, PAGE_CAP, page_raw, record)
        record["outputs"]["OFFICIAL_PAGE.html"] = write(OUTPUT / "OFFICIAL_PAGE.html", bytes(page_raw))
        parser = DownloadLink()
        parser.feed(page_raw.decode("utf-8", "strict"))
        parser.close()
        need(parser.current is None and len(parser.matches) == 1, "one_complete_official_download_anchor")
        record["download_anchor"] = parser.matches[0]
        record["resolved_archive_url"] = parser.matches[0]["resolved_url"]
        receive(opener, "zip", record["resolved_archive_url"], ZIP_CAP, raw, record)
        record["observed_archive_pin"] = pin(raw)
        inspect_zip(raw, record)
        INPUT.mkdir(mode=0o700)
        WORK["mkdir_calls"] += 1
        sync(ROOT)
        record["outputs"]["uji2.zip"] = write(INPUT / "uji2.zip", bytes(raw))
        record["archive_and_two_members_complete"] = True
        record["passed"] = True
    except BaseException as exc:
        record["first_error"] = dict(type=type(exc).__name__, message=str(exc)[:2000])
    finally:
        if source_before is not None:
            try:
                again, meta = read(SOURCE, 65536)
                need(meta == source_before and pin(again)["sha256"] == sys.argv[2], "source_full_after")
                record["source_after"] = dict(pin=pin(again), metadata=meta)
            except BaseException as exc:
                record["cleanup_errors"].append(dict(stage="source_after",
                    type=type(exc).__name__, message=str(exc)[:2000]))
        record["passed"] = record["passed"] and not record["cleanup_errors"]
    result = None
    if made:
        if not record["passed"]:
            try:
                if raw:
                    record["outputs"]["ZIP_PARTIAL.bin"] = write(OUTPUT / "ZIP_PARTIAL.bin", bytes(raw))
                elif page_raw and "OFFICIAL_PAGE.html" not in record["outputs"]:
                    record["outputs"]["PAGE_PARTIAL.html"] = write(OUTPUT / "PAGE_PARTIAL.html", bytes(page_raw))
            except BaseException as exc:
                record["cleanup_errors"].append(dict(stage="failure_prefix",
                    type=type(exc).__name__, message=str(exc)[:2000]))
        record["wall_ns_before_RESULT"] = int((time.monotonic() - START) * 1e9)
        record["work_before_RESULT"] = dict(WORK)
        snapshot = (json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        result = write(OUTPUT / "RESULT.json", snapshot)
    print(json.dumps(dict(passed=record["passed"], RESULT=result, first_error=record["first_error"],
        cleanup_errors=record["cleanup_errors"], work_after_RESULT=dict(WORK),
        stage="identity_observation_only", evaluation_authorized=False), sort_keys=True), flush=True)
    return 0 if record["passed"] else 1

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False, late_error=dict(type=type(exc).__name__, message=str(exc)[:2000]),
            work=dict(WORK), automatic_retry=False), sort_keys=True), flush=True)
        raise SystemExit(1)
