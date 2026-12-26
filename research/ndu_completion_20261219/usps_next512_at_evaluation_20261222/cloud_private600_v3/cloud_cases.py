"""Eight new outer-byte controls. No real model, exponent, logarithm or network."""
import copy
import time
from pathlib import Path
from cloud_bytes import need, pin, unique, SegmentedOutput, PART_BYTES
from cloud_packet import pack_prefix, unpack_prefix

NAMES = ("B01_empty_prefix_roundtrip", "B02_duplicate_JSON_key",
         "B03_changed_compressed_piece", "B04_trailing_zlib_stream_byte",
         "B05_wrong_group_declaration", "B06_actual_cross_file_write",
         "B07_duplicate_logical_name", "B08_complete_file_hash_mismatch")


def run_cases(io, root, deadline, record):
    need(type(record) is dict and not record, "fresh_outer_byte_case_record")
    record.update(schema="hepta.usps-cloud.byte-controls.v1", cases=[], complete=False,
                  first_error=None, model_calls=0, exp_calls=0, log_calls=0,
                  fixture=None, IO_before=dict(io.work), IO_after=None)
    fixture, chunks, declaration = None, None, None
    def case(name, fn, rejected=None):
        need(time.monotonic() < deadline, "outer_byte_case_deadline")
        row = dict(name=name, expected_rejection=rejected, actual_error=None, passed=False)
        record["cases"].append(row)
        try:
            fn()
            need(rejected is None, "missing_byte_case_rejection")
        except ValueError as error:
            row["actual_error"] = str(error)
            if rejected != str(error):
                raise
        row["passed"] = True
    try:
        chunks, declaration = pack_prefix({}, 0)
        def empty():
            work = {}
            need(unpack_prefix(chunks, declaration, 0, False, deadline, work) == {}
                 and work["complete"], "empty_complete_prefix")
        case(NAMES[0], empty)
        case(NAMES[1], lambda: unique(b'{"x":1,"x":1}'), "duplicate_JSON_key")
        changed = dict(chunks)
        raw = changed["PREFIX_00.zlib"]
        changed["PREFIX_00.zlib"] = bytes([raw[0] ^ 1]) + raw[1:]
        case(NAMES[2], lambda: unpack_prefix(changed, declaration, 0, False, deadline, {}),
             "prefix_physical_input_pins")
        extra = dict(chunks)
        extra["PREFIX_00.zlib"] += b"x"
        altered = copy.deepcopy(declaration)
        altered["pieces"] = {n:pin(b) for n,b in extra.items()}
        altered["compressed"] = pin(b"".join(extra.values()))
        case(NAMES[3], lambda: unpack_prefix(extra, altered, 0, False, deadline, {}),
             "whole_prefix_decode")
        case(NAMES[4], lambda: unpack_prefix(chunks, declaration, 1, False, deadline, {}),
             "exact_prefix_declaration")
        root = Path(root)
        io.mkdir(root)
        body = (bytes(range(251)) * ((PART_BYTES+17+250)//251))[:PART_BYTES+17]
        fixture = SegmentedOutput(io, root, {"BOUNDARY.bin": len(body)}, stage="byte_fixture", group=None)
        def crossing():
            observed = fixture("BOUNDARY.bin", body)
            need(observed == pin(body) and fixture.documents[0]["ranges"] ==
                 [dict(part=0,offset=0,bytes=PART_BYTES),dict(part=1,offset=0,bytes=17)],
                 "actual_two_physical_ranges")
            first, _ = io.read(root/"STREAM_00.bin", PART_BYTES, private=True)
            second, _ = io.read(root/"STREAM_01.bin", PART_BYTES, private=True)
            need(first+second == body, "actual_all_bytes_reassembled")
        case(NAMES[5], crossing)
        before = dict(io.work)
        case(NAMES[6], lambda: fixture("BOUNDARY.bin", body), "one_logical_create_only_write")
        need(io.work == before, "duplicate_rejected_before_physical_IO")
        manifest, manifest_pin = fixture.finish(True, None)
        record["fixture"] = dict(manifest=manifest, manifest_pin=manifest_pin,
                                logical=pin(body), retained_in_owned_work=True)
        wanted = dict(bytes=PART_BYTES, sha256="0"*64)
        case(NAMES[7], lambda: io.read(root/"STREAM_00.bin", PART_BYTES, wanted, private=True),
             "whole_input_pin")
        need(tuple(r["name"] for r in record["cases"]) == NAMES and
             all(r["passed"] for r in record["cases"]), "eight_new_outer_byte_controls")
        record["complete"] = True
    except BaseException as error:
        record["first_error"] = dict(type=type(error).__name__, message=str(error)[:1200])
        raise
    finally:
        record["IO_after"] = dict(io.work)
    return record
