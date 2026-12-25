"""Strict fixed 14-member snapshot NPZ -> raw C-order payloads; no NumPy/model import."""
import ast
import io
import math
import struct
import zipfile
from saved_internal_law import need, NODE_SHAPES, LEAF_NAMES, COSTS

N = 1078
SHAPES = dict(p0=(N, 10), pt=(N, 10, 10), pit=(N, 10, 10), a0=(N, 10, 3),
              at=(N, 10, 10, 3), ai=(N, 10, 3), leaf_cost=(320,), id=(N,), label=(N,))
SHAPES.update({name: (N, 320) for name in LEAF_NAMES})
DTYPES = {name: ("<i8" if name in ("id", "label") else "<f8") for name in SHAPES}
FILE_CAP, MEMBER_CAP, TOTAL_CAP = 24 << 20, 3 << 20, 60 << 20


def new_decode_work():
    return dict(archives=[], member_reserved=0, member_returned=0, member_count=0,
                row_copy_reserved=0, row_copy_returned=0, first_error=None)


def decode_snapshot(raw, expected_ids, expected_labels, work):
    need(type(raw) is bytes and len(raw) <= FILE_CAP and len(work["archives"]) < 3
         and work["first_error"] is None, "fixed_snapshot_archive_admission")
    need(type(expected_ids) is bytes and type(expected_labels) is bytes
         and len(expected_ids) == len(expected_labels) == 8 * N, "authenticated_expected_ID_payloads")
    record = dict(members=[], complete=False, error=None)
    work["archives"].append(record)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            need(len(members) == 14 and {v.filename for v in members} == {n + ".npy" for n in SHAPES}
                 and len({v.filename for v in members}) == 14, "exact_snapshot_member_names")
            result = {}
            for info in members:
                name = info.filename[:-4]
                need(not info.flag_bits & 1 and info.compress_type in (0, 8)
                     and 10 <= info.file_size <= MEMBER_CAP and 0 <= info.compress_size <= len(raw),
                     "plain_bounded_snapshot_member")
                need(work["member_count"] < 42 and work["member_reserved"] + info.file_size <= TOTAL_CAP,
                     "whole_snapshot_decompression_cap")
                work["member_count"] += 1; work["member_reserved"] += info.file_size
                row = dict(name=name, reserved=info.file_size, returned=0, checked=False)
                record["members"].append(row)
                data = archive.read(info)
                work["member_returned"] += len(data); row["returned"] = len(data)
                need(len(data) == info.file_size and data[:6] == b"\x93NUMPY"
                     and tuple(data[6:8]) in ((1, 0), (2, 0)), "complete_snapshot_NPY")
                start = 10 if data[6] == 1 else 12
                length = int.from_bytes(data[8:start], "little")
                need(0 < length <= 1000 and start + length <= len(data), "bounded_snapshot_header")
                header = ast.literal_eval(data[start:start + length].decode("latin1").strip())
                need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}
                     and header["descr"] == DTYPES[name] and header["fortran_order"] is False
                     and type(header["shape"]) is tuple and header["shape"] == SHAPES[name]
                     and all(type(d) is int for d in header["shape"]), "exact_C_snapshot_layout")
                payload = data[start + length:]
                need(len(payload) == 8 * math.prod(SHAPES[name]), "exact_snapshot_payload_length")
                result[name] = payload
                row["checked"] = True
        need(result["id"] == expected_ids and result["label"] == expected_labels,
             "snapshot_real_ID_and_label_order")
        ids = struct.unpack("<1078q", result["id"])
        labels = struct.unpack("<1078q", result["label"])
        need(len(set(ids)) == N and all(0 <= v < 1797 for v in ids)
             and all(0 <= v < 10 for v in labels), "snapshot_domain")
        need(result["leaf_cost"] == struct.pack("<320d", *map(float, COSTS)),
             "original_leaf_cost_words")
        record["complete"] = True
        return result
    except BaseException as error:
        record["error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        work["first_error"] = record["error"]
        raise


def row_payload(snapshot, index, metrics, raw_mac, work):
    need(type(index) is int and 0 <= index < N and set(snapshot) == set(SHAPES)
         and type(metrics) is bytes and type(raw_mac) is bytes
         and len(metrics) == 32 * N and len(raw_mac) == 8 * N, "same_capture_table_payloads")
    size = 2175 * 8
    need(work["row_copy_reserved"] + size <= 3 * N * size, "finite_row_slice_copy")
    work["row_copy_reserved"] += size
    result = {}
    for name in (*NODE_SHAPES, *LEAF_NAMES):
        stride = 8 * math.prod(SHAPES[name][1:])
        result[name] = snapshot[name][index * stride:(index + 1) * stride]
    result["table_metrics"] = metrics[index * 32:(index + 1) * 32]
    result["table_raw_MAC"] = raw_mac[index * 8:(index + 1) * 8]
    need(sum(map(len, result.values())) == size, "complete_snapshot_row_copy")
    work["row_copy_returned"] += size
    return result
