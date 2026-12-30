"""Fixed metadata and Range admission; no network or media decoding here."""
import hashlib
import json
from pathlib import Path
import re
import stat

BASE = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust")
C = BASE / "continuation-20261229"
OUTPUT = BASE / "private-inputs/b07-testdev2017-selected-jpegs-20261229-v1"
URL = "https://data.vision.ee.ethz.ch/csergi/share/davis/DAVIS-2017-test-dev-480p.zip"
ARCHIVE_BYTES = 316305600
ETAG = '"12da70c0-54ce418d3c6e8"'
LAST_MODIFIED = "Tue, 11 Apr 2017 13:30:36 GMT"
CENTRAL_OFFSET = 316064095
CAPTURES = (
    "aerobatics", "car-race", "carousel", "cats-car", "chamaleon", "deer",
    "giant-slalom", "girl-dog", "golf", "guitar-violin", "gym", "helicopter",
    "horsejump-stick", "hoverboard", "lock", "man-bike", "monkeys-trees",
    "mtb-race", "orchid", "people-sunset", "planes-crossing", "rollercoaster",
    "salsa", "seasnake", "skate-jump", "slackline", "subway", "tandem",
    "tennis-vest", "tractor",
)
LIMITS = {
    "http_attempts": 31, "get_attempts": 30, "header_text_bytes_per_response": 16384,
    "response_body_and_header_bytes": 3 * 1024 * 1024,
    "all_response_body_and_header_bytes": 48 * 1024 * 1024,
    "jpeg_file_bytes": 512 * 1024, "compressed_member_bytes": 512 * 1024,
    "local_extra_bytes": 28, "retained_bytes": 80 * 1024 * 1024,
    "retained_files": 512, "retained_directories": 128,
    "metadata_file_bytes": 1024 * 1024, "socket_timeout_seconds": 20,
    "internal_wall_seconds": 300, "outer_process_seconds": 600,
    "address_space_bytes": 256 * 1024 * 1024, "requested_cpu_count": 1,
    "requested_host_memory_max_bytes": 256 * 1024 * 1024,
}
METADATA = (
    ("directory", "b07_testdev2017_metadata_prefetch_v1/CENTRAL_DIRECTORY_INDEX.json",
     530758, "c7a61addeabdd0d222c43d409c40692f089b6768f054d4e11a9ac070b2b60d62"),
    ("split", "b07_testdev2017_metadata_prefetch_v1/text_00.txt",
     294, "5fd283dfeb3df4cc6e1df187901939a0b7edf95ddae38dd8823dd9daeb21e1b2"),
    ("metadata_receipt", "b07_testdev2017_metadata_prefetch_v1/METADATA_RECEIPT.json",
     12065, "38067057b6a7f2af13a150b01bc31f9344dc65c8c52c243c767ee2e3fa464d2e"),
    ("readme", "b07_testdev2017_metadata_prefetch_v1/text_01.txt",
     2873, "e2ff4ffc37fe811e8007c6bdc1646fb97f104d79dcac06668adef8eaf25cfe3c"),
    ("sources", "b07_testdev2017_source_text_followup_v1/SOURCES.md",
     3332, "889de97e611e362e4d4fa677ebcf5c829cf36ef253aae4f0cd6dfdfa3fdcbec1"),
    ("attribution", "b07_testdev2017_source_text_followup_v1/SOURCE_ATTRIBUTION_SCOPE_V1.json",
     7646, "a737c9396cf637c4d5afa823b3686289a6fac2d47106aa4e1e5dbc8979ed43d5"),
    ("source_text_receipt", "b07_testdev2017_source_text_followup_v1/FOLLOWUP_RECEIPT_V1.json",
     3325, "3fd59b8bc33c3ac279163cbd4cf0352f4d9a379c3e70e9af8d376995e24e3340"),
    ("finite_index", "finite_benchmark_census_ndu_source_v1/FINITE_INDEX_V1.json",
     13638, "32ea50730ce626366431ec4e4f03ba3f121d9bf4e11d32119505cac3179894f5"),
)
CD_FIELDS = {"name", "flags", "method", "crc32", "compressed_bytes",
             "uncompressed_bytes", "local_header_offset"}

def check(condition, message):
    if not condition:
        raise ValueError(message)

def integer(value, maximum, label):
    check(type(value) is int and 0 <= value <= maximum, label)

def identity(path, limit=1024 * 1024):
    path = Path(path)
    st = path.lstat()
    check(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= limit,
          "bounded regular input: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    check((st.st_ino, st.st_size, st.st_mtime_ns) ==
          (after.st_ino, after.st_size, after.st_mtime_ns), "changed input")
    return raw, {"path": str(path), "bytes": len(raw),
                 "sha256": hashlib.sha256(raw).hexdigest()}

def verified_metadata():
    values, records = {}, []
    for key, relative, size, digest in METADATA:
        raw, record = identity(C / relative)
        check(record["bytes"] == size and record["sha256"] == digest, "metadata pin: " + key)
        values[key] = raw
        records.append(dict(record, role=key))
    check(tuple(values["split"].decode("utf-8").splitlines()) == CAPTURES, "fixed 30-capture split")
    index = json.loads(values["finite_index"])
    check([row["capture_id"] for row in index["rows"]] == list(CAPTURES), "fixed census index")
    check(all(row["weight"] == {"numerator": 1, "denominator": 30}
              and row["window_start"] == 0 for row in index["rows"]), "unchanged census weights")
    return values, records

def validate_plan(path, expected_sha, metadata):
    check(re.fullmatch("[0-9a-f]{64}", expected_sha) is not None, "plan digest syntax")
    raw, pin = identity(path)
    check(pin["sha256"] == expected_sha, "frozen Range plan")
    plan = json.loads(raw)
    check(set(plan) == {"schema", "status", "archive", "limits", "ranges", "totals"},
          "Range plan fields")
    check(plan["schema"] == "hepta.b07-testdev2017-range-plan.v1"
          and plan["status"] == "SOURCE_ONLY_METADATA_PLAN", "source plan identity")
    check(plan["archive"] == {"url": URL, "bytes": ARCHIVE_BYTES, "etag": ETAG,
          "last_modified": LAST_MODIFIED, "central_directory_offset": CENTRAL_OFFSET},
          "only the original official archive")
    check(plan["limits"] == LIMITS, "fixed first-run budget")
    members = json.loads(metadata["directory"])
    check(set(members) == {"members"} and len(members["members"]) == 2187, "directory count")
    rows = members["members"]
    for row in rows:
        check(set(row) == CD_FIELDS and type(row["name"]) is str, "directory member fields")
        for field in CD_FIELDS - {"name"}:
            integer(row[field], ARCHIVE_BYTES if field != "crc32" else (1 << 32)-1, "directory integer")
    by_name = {row["name"]: row for row in rows}
    check(len(by_name) == len(rows), "unique archive names")
    ordered = sorted(rows, key=lambda row: row["local_header_offset"])
    check(len({row["local_header_offset"] for row in rows}) == len(rows), "unique local offsets")
    check(type(plan["ranges"]) is list and len(plan["ranges"]) == 30, "thirty logical ranges")
    total_bytes = total_plain = 0
    for capture, group in zip(CAPTURES, plan["ranges"]):
        prefix = "DAVIS/JPEGImages/480p/" + capture + "/"
        expected = [by_name[prefix + ("%05d.jpg" % frame)] for frame in range(8)]
        boundary = by_name[prefix + "00008.jpg"]["local_header_offset"]
        start = expected[0]["local_header_offset"]
        inside = [row for row in ordered if start <= row["local_header_offset"] < boundary]
        check(inside == expected, "range contains exactly eight allowed JPEG local entries")
        check(set(group) == {"capture_id", "start", "end", "body_bytes", "boundary_name",
              "members", "jpeg_file_bytes"}, "capture range fields")
        check(group["capture_id"] == capture and group["start"] == start
              and group["end"] == boundary-1 and group["body_bytes"] == boundary-start
              and group["boundary_name"] == prefix+"00008.jpg", "minimal contiguous range")
        check(0 <= start < boundary <= CENTRAL_OFFSET, "range excludes central directory")
        check(len(group["members"]) == 8, "eight member descriptions")
        for frame, (row, item) in enumerate(zip(expected, group["members"])):
            next_offset = expected[frame+1]["local_header_offset"] if frame < 7 else boundary
            span = next_offset-row["local_header_offset"]
            extra = span-30-len(row["name"].encode("ascii"))-row["compressed_bytes"]
            check(item == dict(row, frame_index=frame, role="past" if frame < 4 else "future",
                  span_bytes=span, local_extra_bytes=extra), "exact member and role")
            check(row["flags"] == 0 and row["method"] == 8, "frozen deflate/no descriptor profile")
            check(0 < row["compressed_bytes"] <= LIMITS["compressed_member_bytes"]
                  and 0 < row["uncompressed_bytes"] <= LIMITS["jpeg_file_bytes"]
                  and extra == 28, "member and local-extra caps")
        plain = sum(row["uncompressed_bytes"] for row in expected)
        check(group["jpeg_file_bytes"] == plain, "capture plain byte declaration")
        check(group["body_bytes"] + LIMITS["header_text_bytes_per_response"]
              <= LIMITS["response_body_and_header_bytes"], "per-response cap")
        total_bytes += group["body_bytes"]
        total_plain += plain
    check(plan["totals"] == {"range_count": 30, "jpeg_members": 240, "past_members": 120,
          "future_members": 120, "zero_directory_members": 0, "range_body_bytes": 35219964,
          "jpeg_file_bytes": 35286492, "head_plus_get_attempts": 31}, "fixed totals")
    check(total_bytes == 35219964 and total_plain == 35286492, "metadata byte totals")
    check(total_bytes + 31 * LIMITS["header_text_bytes_per_response"]
          <= LIMITS["all_response_body_and_header_bytes"], "inclusive response upper bound")
    return plan, pin
