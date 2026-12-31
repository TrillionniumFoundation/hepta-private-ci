"""New KL audit constants and bounded metadata I/O; no scientific imports."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat

ROWS, V, D = (0, 2502, 4797), 50304, 128
STAGES = ("parent_new32", "v3_new32", "kl_teacher", "kl_protect", "kl_free", "kl_new32")
COUNTS = dict(zip(STAGES, (32, 32, 12, 32, None, 32)))
PREFIX = "science/science/"
ARCHIVE_CAP, OPERATOR_CAP, META_CAP = 32252300, 262144, 1572864
CAPSULE_PIN = {"bytes": 92818, "sha256": "6b6521724f1cad28789ba4e4a43894345287fd4e627b006f8db697b69054d923"}
BINARY_PIN = {"bytes": 26296, "sha256": "de23f8c17c26b7106183dba4110c37f463654532dacfbc55ded68e7cfb8ccdce"}
TEXT_PIN = {"bytes": 3079, "sha256": "ee27508a9bf432dfa451ad00ed9348456c8eacb59778e203fb19903ef5b37af4"}
CORE_PINS = {
    "npz_reader.py": {"bytes": 4732, "sha256": "2c19d6244ecd6d1b9970b4deb052053c4270004727cdf501724c131a96da04d2"},
    "f32_exact.py": {"bytes": 5863, "sha256": "0ddf729de6acf7ff4dad8db5c977c39a7c6ffabaa736a21cfdc1e525a9783d04"},
    "wire_process_cleanup_v2.py": {"bytes": 5292, "sha256": "68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2"}}
LAYOUT = (("row_ids", (3,), "int64"), ("target_hidden", (12,128), "float32"),
          ("protect_hidden", (32,128), "float32"), ("parent_rows", (3,128), "float32"),
          ("v3_rows", (3,128), "float32"), ("target_native_edited", (12,3), "float32"),
          ("v3_teacher_edited", (12,3), "float32"), ("protect_native_edited", (32,3), "float32"))


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def sha(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def same(a, b):
    return json.dumps(a, sort_keys=True, allow_nan=False, separators=(",", ":")) == \
           json.dumps(b, sort_keys=True, allow_nan=False, separators=(",", ":"))


def parse(raw):
    def pairs(items):
        value = {}
        for k, v in items:
            require(k not in value, "duplicate_json_key")
            value[k] = v
        return value
    def floating(text):
        value = float(text)
        require(math.isfinite(value), "nonfinite_json_float")
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_float=floating,
                      parse_constant=lambda _: require(False, "nonfinite_json_constant"))


def pin(value, cap):
    require(type(value) is dict and set(value) == {"bytes", "sha256"}
            and type(value["bytes"]) is int and 0 <= value["bytes"] <= cap
            and sha(value["sha256"]), "bounded_identity_contract")
    return value


def read_bound(path, expected, trace, cap):
    pin(expected, cap)
    p = Path(path)
    trace["file_reads_attempted"] += 1
    before = p.lstat()
    require(stat.S_ISREG(before.st_mode) and not p.is_symlink()
            and before.st_size == expected["bytes"], "input_regular_file_size")
    with p.open("rb") as stream:
        raw = stream.read(expected["bytes"]+1)
    trace["file_reads_returned"] += 1
    trace["file_bytes_returned"] += len(raw)
    require(trace["file_bytes_returned"] <= 128*1024**2, "aggregate_explicit_input_read_cap")
    after = p.lstat()
    require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns) ==
            (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns), "input_changed_during_read")
    require(identity(raw) == expected, "input_content_identity")
    trace["file_reads_validated"] += 1
    return raw


def read_spec(spec, trace, cap):
    require(type(spec) is dict and set(spec) == {"path", "identity"}
            and type(spec["path"]) is str and Path(spec["path"]).is_absolute(), "file_spec")
    return read_bound(spec["path"], spec["identity"], trace, cap)


def artifact_pin(value, name):
    require(type(value) is dict and value.get("path") == name, "artifact_fixed_path")
    return pin({k:value[k] for k in ("bytes","sha256")}, ARCHIVE_CAP)


def new_trace():
    keys = ("file_reads_attempted", "file_reads_returned", "file_reads_validated", "file_bytes_returned",
            "outer_archives_attempted", "outer_archives_completed", "outer_members_attempted",
            "outer_members_completed", "outer_member_bytes_read", "npz_archives_attempted",
            "npz_archives_completed", "npy_members_attempted", "npy_members_completed", "npy_member_bytes_read",
            "npz_layout_inspections_attempted", "npz_layout_inspections_completed", "npy_header_views",
            "capsule_segments_attempted", "capsule_segments_completed", "capsule_segment_bytes",
            "f32_logit_words_inspected", "paired_logit_coordinates_inspected", "stored_write_coordinates_inspected",
            "hidden_words_inspected", "native_records_inspected", "cached_outside_sha_checks",
            "new_outside_byte_comparisons", "exact_three_row_bound_calls", "new_greedy_sequences")
    return {k:0 for k in keys}


def outside(raw):
    require(len(raw) == 4*V, "outside_raw_width")
    pieces, start = [], 0
    for row in ROWS:
        pieces.append(raw[4*start:4*row])
        start = row+1
    pieces.append(raw[4*start:])
    return b"".join(pieces)


def prefix_ids(value):
    require(type(value) is list and 1 <= len(value) <= 64
            and all(type(i) is int and 0 < i < V for i in value), "finite_prefix_ids")
    return value


def write_json(path, value, cap=2*1024**2):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()
    require(len(raw) <= cap, "audit_output_cap")
    with Path(path).open("xb") as stream:
        require(stream.write(raw) == len(raw), "audit_output_short_write")
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)
