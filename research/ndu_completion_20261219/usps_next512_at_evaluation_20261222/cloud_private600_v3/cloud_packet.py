"""Lossless fixed private-input envelopes. No provider call, model or filesystem write."""
import hashlib
import io
import json
from pathlib import Path
import re
import stat
import struct
import time
import zipfile
import zlib
from cloud_bytes import need, pin, canonical, unique, PART_BYTES, ARTIFACTS

PREFIX_MAGIC = b"USPSPFX1"
PREFIX_CAP = 64 << 20
PRIVATE_CAP = 8 << 20
FILE_CAP = 4 << 20
PREFIX_NAMES = ("PREFIX_00.zlib", "PREFIX_01.zlib")
INPUT_NAMES = ("SCIENCE_SOURCES.json", "DATA_INPUTS.zip",
               "CLOUD_AUTH.json", "NUMERIC_QUALIFICATION.json", *PREFIX_NAMES)
COHORT = dict(bytes=795526, sha256="926a700383e676fe0f00cc9d0d34758de531a33a2c173d85723db813353db939")
PREP_RECEIPT = dict(bytes=1075, sha256="d067a2ad1eaca1f63dc9c66d41101b2e2f86b764bc58870ca8e4c625172ac567")
PREP_RESULT = dict(bytes=412903, sha256="1bb7e7837934319725fc8073acc065d9d6673abb388d2308952e340c07a90da1")
PREP_MANIFEST = dict(bytes=451, sha256="38de7077e4fa2cb47090eeef0474965672a38506894ae58e9e0f474060e34016")
ORIGINAL_PLAN = dict(bytes=41390, sha256="3146c313943dfc775374695a1c74560b6716a196a4b96d489f52ba300d2f6f7f")


def prefix_names(group, fold):
    need(type(group) is int and type(fold) is bool and
         ((0 <= group < 64 and not fold) or (group == 64 and fold)), "fixed_prefix_group")
    if group == 0:
        return ()
    return ("FACTOR.json",) + tuple("COMMIT_%04d.json" % i for i in range(8*group)) + (
        tuple("SCORE_%04d.json" % i for i in range(512)) if fold else ())


def prefix_limit(name):
    return 32768 if name.startswith("SCORE_") else 65536


def pack_prefix(records, group, fold=False):
    """Pure packaging of original bytes; never replaces COMMIT validation."""
    names = prefix_names(group, fold)
    need(type(records) is dict and set(records) == set(names), "whole_original_prefix_set")
    raw = bytearray(PREFIX_MAGIC + struct.pack(">HBH", group, int(fold), len(names)))
    for name in names:
        value = records[name]
        need(type(value) is bytes and 0 < len(value) <= prefix_limit(name), "prefix_record_byte_cap")
        raw.extend(struct.pack(">I", len(value)))
        raw.extend(value)
        need(len(raw) <= PREFIX_CAP, "prefix_plain_cap")
    compressed = zlib.compress(bytes(raw), 6)
    need(0 < len(compressed) < 2*PART_BYTES, "actual_prefix_private_capacity")
    chunks = {PREFIX_NAMES[0]: compressed[:PART_BYTES]}
    if len(compressed) > PART_BYTES:
        chunks[PREFIX_NAMES[1]] = compressed[PART_BYTES:]
    return chunks, dict(group=group, fold=fold, compressed=pin(compressed),
        plain=pin(raw), records={name: pin(records[name]) for name in names},
        pieces={name: pin(value) for name, value in chunks.items()})


def unpack_prefix(chunks, expected, group, fold, deadline, work):
    need(type(work) is dict and not work, "fresh_prefix_decode_work")
    work.update(compressed_bytes=0, decompressed_bytes=0, pieces=0, records=0, complete=False)
    names = prefix_names(group, fold)
    need(type(chunks) is dict and tuple(chunks) in ((PREFIX_NAMES[0],), PREFIX_NAMES)
         and set(expected) == {"group", "fold", "compressed", "plain", "records", "pieces"}
         and expected["group"] == group and expected["fold"] is fold
         and set(expected["records"]) == set(names), "exact_prefix_declaration")
    need({k: pin(v) for k, v in chunks.items()} == expected["pieces"]
         and all(type(v) is bytes and 0 < len(v) < FILE_CAP for v in chunks.values()),
         "prefix_physical_input_pins")
    compressed = b"".join(chunks.values())
    work["compressed_bytes"] = len(compressed)
    need(len(compressed) <= PRIVATE_CAP and pin(compressed) == expected["compressed"]
         and 13 <= expected["plain"]["bytes"] <= PREFIX_CAP, "compressed_prefix_pin")
    decoder, plain = zlib.decompressobj(), bytearray()
    for at in range(0, len(compressed), 65536):
        need(time.monotonic() < deadline, "prefix_decode_deadline")
        part = decoder.decompress(compressed[at:at+65536], PREFIX_CAP+1-len(plain))
        plain.extend(part)
        work["pieces"] += 1
        work["decompressed_bytes"] += len(part)
        need(len(plain) <= PREFIX_CAP and not decoder.unconsumed_tail, "prefix_expansion_cap")
    tail = decoder.flush(PREFIX_CAP+1-len(plain))
    plain.extend(tail)
    work["decompressed_bytes"] += len(tail)
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
         and len(plain) <= PREFIX_CAP and pin(plain) == expected["plain"], "whole_prefix_decode")
    need(plain[:8] == PREFIX_MAGIC and struct.unpack(">HBH", plain[8:13]) ==
         (group, int(fold), len(names)), "prefix_fixed_header")
    position, records = 13, {}
    for name in names:
        need(position + 4 <= len(plain), "prefix_record_header")
        n = struct.unpack(">I", plain[position:position+4])[0]
        position += 4
        need(0 < n <= prefix_limit(name) and position+n <= len(plain), "prefix_record_range")
        body = bytes(plain[position:position+n])
        position += n
        need(pin(body) == expected["records"][name], "original_prefix_record_pin")
        records[name] = body
        work["records"] += 1
    need(position == len(plain), "no_prefix_trailing_data")
    work["complete"] = True
    return records


def data_members(raw, expected, deadline):
    """A single stored ZIP, exact 13-member inventory before any model import."""
    need(type(raw) is bytes and len(raw) < FILE_CAP and type(expected) is dict
         and len(expected) == 13, "fixed_data_packet_bounds")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        items = archive.infolist()
        need(len(items) == 13 and not archive.comment
             and len({i.filename for i in items}) == 13
             and {i.filename for i in items} == set(expected), "exact_data_member_set")
        total, result = 0, {}
        for item in items:
            need(time.monotonic() < deadline and Path(item.filename).name == item.filename
                 and not item.is_dir() and item.compress_type == zipfile.ZIP_STORED
                 and not item.flag_bits & 1 and stat.S_ISREG(item.external_attr >> 16)
                 and not item.extra and 0 < item.file_size < FILE_CAP,
                 "ordinary_stored_data_member")
            need(item.file_size == expected[item.filename]["bytes"], "data_member_size")
            total += item.file_size
            need(total < FILE_CAP, "data_total_plain_cap")
            body = archive.read(item)
            need(pin(body) == expected[item.filename], "whole_data_member_pin")
            result[item.filename] = body
    need(pin(result["COHORT.npz"]) == COHORT
         and pin(result["COHORT_RECEIPT.json"]) == PREP_RECEIPT
         and pin(result["PREP_RESULT.json"]) == PREP_RESULT
         and pin(result["PREP_MANIFEST.json"]) == PREP_MANIFEST
         and pin(result["INPUT_PLAN.json"]) == ORIGINAL_PLAN, "actual_preparation_and_original_plan")
    old = unique(result["PREP_RESULT.json"])
    need(old["schema"] == "hepta.usps-next512.prepare-owner-result.v1"
         and old["passed"] is True and old["first_error"] is None and not old["final_errors"]
         and old["checks"]["passed"] is True and old["checks"]["completed"] is True
         and len(old["checks"]["cases"]) == 8 and all(x["verified"] is True for x in old["checks"]["cases"])
         and old["source_before"] == old["source_after"] and old["input_before"] == old["input_after"]
         and old["model_calls"] == old["training_updates"] == old["reverse_calls"] == 0,
         "accepted_actual_preparation_fields")
    manifest = unique(result["PREP_MANIFEST.json"])
    need(manifest["COHORT.npz"] == COHORT and manifest["COHORT_RECEIPT.json"] == PREP_RECEIPT
         and manifest["RESULT.json"] == PREP_RESULT, "preparation_output_manifest_join")
    plan = unique(result["INPUT_PLAN.json"])
    for role, item in plan["weight_inputs"].items():
        name = role + ".npz"
        need(name in result and pin(result[name]) ==
             {"bytes": item["bytes"], "sha256": item["sha256"]}, "original_weight_input:" + role)
    return result, plan


def private_manifest(files, paths, owning_task, license_name):
    """Return a declaration only; the original router supplies the private context."""
    need(type(files) is dict and 1 <= len(files) <= 16 and set(files) == set(paths)
         and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", owning_task)
         and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", license_name), "fixed_private_manifest_arguments")
    rows = []
    for name, raw in sorted(files.items()):
        need(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,119}", name)
             and type(raw) is bytes and 0 < len(raw) < FILE_CAP
             and Path(paths[name]).is_absolute(), "private_manifest_member")
