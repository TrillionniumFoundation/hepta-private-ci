"""New archive shell; qualified NPY decoder remains byte-for-byte unchanged."""
import io
import math
import struct
import zipfile
from audit_common import (ARCHIVE_CAP, META_CAP, PREFIX, ROWS, STAGES, LAYOUT,
                          identity, parse, pin, require, same)
from npz_reader import Npy, npz
from f32_exact import finite_vector

NPZ_CAPS = {PREFIX+s.upper()+".npz":n*201736+698
            for s,n in zip(STAGES,(32,32,12,32,12,32))}
NPZ_CAPS[PREFIX+"KL_PATCH.npz"] = 3802
META_NAMES = {"OPERATOR_EXCEPTION.private.json"}
for phase in ("fetch","science"):
    META_NAMES.update(phase+"/"+n for n in
                     ("STDOUT.private.txt","STDERR.private.txt","PROCESS_LIMITS.json","BOOTSTRAP_RESULT.json"))
META_NAMES.update(("fetch/FETCH_RESULT.json","fetch/FETCH_EVENTS.jsonl","science/OFFLINE_GUARD.json"))
META_NAMES.update(PREFIX+n for n in
    ("RETENTION_INPUTS.json","CONSTRUCTION.private.json","KL_PATCH_MANIFEST.json","LOAD_SCHEMA.private.json",
     "RESULTS.json","OUTPUT_MANIFEST.json","EXCEPTION.private.json","FORWARD_EVENTS.jsonl"))


def stored_layout(raw, archive, cap):
    """Inspect headers only. Neither extract paths nor decode NPY payloads."""
    infos = archive.infolist()
    require(1 <= len(infos) <= cap and len({i.filename for i in infos}) == len(infos), "zip_member_count_or_alias")
    require(len(raw) >= 22 and not archive.comment, "zip_comment_or_short")
    end = struct.unpack("<4s4H2IH", raw[-22:])
    require(end[0] == b"PK\x05\x06" and end[1:3] == (0,0)
            and end[3] == end[4] == len(infos) and end[7] == 0
            and end[5]+end[6] == len(raw)-22 and end[6] == archive.start_dir,
            "zip_no_prefix_trailer_split_or_zip64")
    cursor, views = 0, {}
    for entry in infos:
        name = entry.filename
        require(type(name) is str and name and name.isascii() and not name.startswith("/")
                and "\\" not in name and all(p not in ("", ".", "..") for p in name.split("/")),
                "zip_fixed_relative_name")
        require(not entry.is_dir() and entry.compress_type == zipfile.ZIP_STORED
                and entry.compress_size == entry.file_size and entry.flag_bits == 0
                and not entry.extra and not entry.comment and entry.header_offset == cursor,
                "zip_stored_regular_contiguous_contract")
        require(cursor+30 <= archive.start_dir, "zip_local_header_bound")
        h = struct.unpack_from("<4s5H3I2H", raw, cursor)
        require(h[0] == b"PK\x03\x04" and h[1] <= 20 and h[2] == 0 and h[3] == 0
                and h[6] == entry.CRC and h[7] == h[8] == entry.file_size
                and h[9] == len(name.encode("ascii")) and h[10] == 0, "zip_local_central_match")
        start = cursor+30+h[9]
        require(raw[cursor+30:start] == name.encode("ascii") and start+entry.file_size <= archive.start_dir,
                "zip_local_name_payload_bound")
        views[name] = (start,entry.file_size)
        cursor = start+entry.file_size
    require(cursor == archive.start_dir, "zip_local_end")
    return views


def read_new_archive(raw, receipt, trace):
    trace["outer_archives_attempted"] += 1
    require(len(raw) <= ARCHIVE_CAP and identity(raw) == receipt["results_archive"], "new_archive_identity")
    inventory = receipt["artifact_inventory"]
    require(type(inventory) is list and 1 <= len(inventory) <= 31, "outer_inventory_count")
    expected = {}
    for row in inventory:
        require(type(row) is dict and set(row) == {"name","observed_bytes","included","identity"}
                and row["included"] is True and type(row["observed_bytes"]) is int,
                "outer_complete_inventory_record")
        name = row["name"]
        require(type(name) is str and name not in expected and name in META_NAMES | set(NPZ_CAPS),
                "outer_inventory_name")
        expected[name] = pin(row["identity"],NPZ_CAPS.get(name,1048576))
        require(row["observed_bytes"] == expected[name]["bytes"], "outer_inventory_observed_size")
    require(set(NPZ_CAPS).issubset(expected), "all_seven_new_npz_present")
    blobs = {}
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        stored_layout(raw,archive,32)
        require(set(archive.namelist()) == set(expected) | {"ARCHIVE_CONTENTS.json"}, "outer_roster")
        for entry in archive.infolist():
            trace["outer_members_attempted"] += 1
            cap = NPZ_CAPS.get(entry.filename,65536 if entry.filename == "ARCHIVE_CONTENTS.json" else 1048576)
            require(entry.file_size <= cap, "outer_member_cap")
            data = archive.read(entry)
            trace["outer_member_bytes_read"] += len(data)
            require(len(data) == entry.file_size, "outer_member_returned_size")
            if entry.filename in expected:
                require(identity(data) == expected[entry.filename], "outer_member_identity")
            blobs[entry.filename] = data
            trace["outer_members_completed"] += 1
    total_npz = sum(len(blobs[n]) for n in NPZ_CAPS)
    total_meta = sum(len(v) for n,v in blobs.items() if n not in NPZ_CAPS)
    require(total_npz <= 30671862 and total_meta <= META_CAP, "outer_aggregate_budgets")
    contents = parse(blobs["ARCHIVE_CONTENTS.json"])
    require(contents["schema"] == "pft.kl-archive-contents.v1"
            and contents["complete_evidence_archive"] is True and contents["artifact_errors"] == []
            and same(contents["files"],inventory), "outer_embedded_inventory")
    require(receipt["complete_evidence_archive"] is True and receipt["artifact_errors"] == []
            and receipt["artifact_npz_bytes"] == total_npz
            and receipt["artifact_metadata_bytes_with_inventory"] == total_meta, "outer_budget_receipt")
    trace["outer_archives_completed"] += 1
    return blobs


def read_arrays(raw, expected, trace):
    require(type(expected) is dict and len(expected) == 3, "npz_exact_three_arrays")
    trace["npz_layout_inspections_attempted"] += 1
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        views = stored_layout(raw,archive,3)
        require(set(views) == {n+".npy" for n in expected}, "new_npz_roster")
        for key, record in expected.items():
            require(type(record) is dict and set(record) == {"shape","dtype","bytes","sha256"}, "array_record_keys")
            start,size = views[key+".npy"]
            require(record["bytes"] <= size <= record["bytes"]+128, "npy_fixed_header_cap")
            trace["npy_header_views"] += 1
            require(raw[start:start+8] == b"\x93NUMPY\x01\x00", "new_npy_v1_only")
            header = 10+int.from_bytes(raw[start+8:start+10],"little")
            require(header <= 128 and size-header == record["bytes"], "npy_header_payload_extent")
    trace["npz_layout_inspections_completed"] += 1
    return npz(raw,expected,trace)


def capsule_views(capsule, raw, trace):
    require(set(capsule["arrays"]) == {n for n,_,_ in LAYOUT}, "capsule_exact_eight_arrays")
    offset, values = 0, {}
    for name,shape,dtype in LAYOUT:
        trace["capsule_segments_attempted"] += 1
        size = math.prod(shape)*(8 if dtype == "int64" else 4)
        data = memoryview(raw)[offset:offset+size]
        trace["capsule_segment_bytes"] += len(data)
        require(same(capsule["arrays"][name],{"offset":offset,"shape":list(shape),"dtype":dtype,**identity(data)}),
                "capsule_raw_segment_identity")
        if dtype == "float32":
            finite_vector(data,trace)
        values[name] = Npy(shape,"<i8" if dtype == "int64" else "<f4",data)
        offset += size
        trace["capsule_segments_completed"] += 1
    require(offset == len(raw) == 26296 and values["row_ids"].int64() == list(ROWS), "capsule_layout_and_row_ids")
    return values
