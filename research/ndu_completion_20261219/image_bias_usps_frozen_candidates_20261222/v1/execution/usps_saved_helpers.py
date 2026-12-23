"""Stdlib saved-record helpers: bounded traces, exact numbers and saved NPZ byte identities."""
import ast
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import json
import math
import struct
import zipfile

MACS = {"encoder.0": 4096, "encoder.2": 512, "text_head": 160, "image_head": 1024,
        "text_refiner.0": 2880, "text_refiner.2": 320, "image_refiner.0": 2880, "image_refiner.2": 2048}


def read_json(boot, path):
    boot.need(path.stat().st_size <= 1 << 24, "bounded_saved_json")
    return json.loads(path.read_bytes())


def records(boot, path, count):
    seen, size = 0, 0
    with gzip.open(path, "rb") as stream:
        while True:
            line = stream.readline((1 << 24) + 1)
            if not line:
                break
            size += len(line)
            boot.need(line.endswith(b"\n") and len(line) <= 1 << 24 and size <= 1 << 27
                      and seen < count, "bounded_complete_trace")
            yield seen, json.loads(line)
            seen += 1
    boot.need(seen == count, "exact_trace_record_count")
    return size


def fraction(boot, record):
    boot.need(set(record) == {"numerator_hex", "denominator_hex"}
              and all(isinstance(v, str) and len(v) <= 8192 for v in record.values()), "fraction_record")
    n, d = int(record["numerator_hex"], 16), int(record["denominator_hex"], 16)
    boot.need(d > 0 and hex(n) == record["numerator_hex"] and hex(d) == record["denominator_hex"], "fraction_encoding")
    return Fraction(n, d)


def interval(boot, record):
    boot.need(set(record) == {"lo", "hi", "denominator_power"} and record["denominator_power"] == 160
              and all(isinstance(record[k], str) and len(record[k]) <= 4096 for k in ("lo", "hi")),
              "dyadic_interval_record")
    lo, hi = int(record["lo"]), int(record["hi"])
    boot.need(lo <= hi and str(lo) == record["lo"] and str(hi) == record["hi"], "dyadic_interval_order")
    return lo, hi


def interval_record(lo, hi):
    return dict(lo=str(lo), hi=str(hi), denominator_power=160)


def fold(boot, row):
    boot.need(row["complete"] is True and row["baseline_restored"] is True
              and row["dense"]["binding_restore_observed"] is True, "endpoint_restored")
    calls, nodes = row["dense"]["calls"], row["nodes"]
    boot.need(len(calls) == 384 and len(nodes) == 141
              and all(n["returned"] is True and "compiled" in n for n in nodes), "complete_endpoint_work")
    local = Counter(attempts=1, completed_attempts=1, dense_attempted=len(calls),
        dense_operation_returned=len(calls), dense_validated=len(calls),
        qplus_node_attempts=len(nodes), qplus_nodes_completed=len(nodes))
    cost = 0
    for i, call in enumerate(calls):
        kind, name = call["kind"], call["name"]
        boot.need(kind in ("actor", "generator") and call["index"] == i
                  and call["operation_returned"] is True and call["returned"] is True
                  and call["macs"] == (288 if kind == "actor" else MACS[name])
                  and call["cumulative_before"] == cost, "saved_operation_and_fee")
        cost += call["macs"]
        boot.need(call["cumulative_after"] == cost, "saved_cumulative_cost")
        local[kind + "_returns"] += 1
        local[kind + "_macs"] += call["macs"]
        for layer, key in (("encoder.0", "encoder0_returns"), ("image_refiner.2", "image_refiner2_returns"),
                           ("text_refiner.2", "text_refiner2_returns")):
            local[key] += int(kind == "generator" and name == layer)
    local.update(attempted_macs=cost, returned_macs=cost)
    boot.need(cost == 646432 and row["dense"]["attempted_macs"] == row["dense"]["returned_macs"] == cost
              and row["dense"]["generator_macs"] == local["generator_macs"] == 611872
              and row["dense"]["actor_macs"] == local["actor_macs"] == 34560, "single_actual_endpoint_cost")
    return local


def npz(boot, path, expected):
    total = 0
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        boot.need(len(infos) == len(expected) <= 128
                  and {i.filename for i in infos} == {k + ".npy" for k in expected}, "complete_npz_inventory")
        for info in infos:
            boot.need(info.compress_type == zipfile.ZIP_DEFLATED and 0 < info.file_size <= (1 << 26) + 4096,
                      "bounded_saved_npy")
            value = archive.read(info)
            boot.need(len(value) == info.file_size and value[:6] == b"\x93NUMPY"
                      and value[6:8] in (b"\x01\x00", b"\x02\x00"), "complete_npy_read_and_crc")
            width = 2 if value[6] == 1 else 4
            size = int.from_bytes(value[8:8 + width], "little")
            end = 8 + width + size
            boot.need(size <= 4096 and end <= len(value), "bounded_npy_header")
            header = ast.literal_eval(value[8 + width:end].decode("latin1"))
            spec = expected[info.filename[:-4]]
            boot.need(header == dict(descr=spec["dtype"], fortran_order=False, shape=tuple(spec["shape"]))
                      and spec["dtype"] in ("<f8", "<i8", "<u8")
                      and all(type(v) is int and v >= 0 for v in spec["shape"]), "saved_npy_layout")
            payload = memoryview(value)[end:]
            boot.need(len(payload) == math.prod(spec["shape"]) * 8, "complete_npy_extent")
            total += len(payload)
            if "rows" in spec:
                rows = spec["rows"]
                boot.need(spec["shape"][0] == len(rows) > 0, "saved_row_extent")
                row_bytes = len(payload) // len(rows)
                for i, row in enumerate(rows):
                    boot.need(row["shape"] == spec["shape"][1:] and row["dtype"] == spec["dtype"]
                              and hashlib.sha256(payload[i * row_bytes:(i + 1) * row_bytes]).hexdigest() == row["sha256"],
                              "saved_array_row_identity")
            else:
                boot.need(hashlib.sha256(payload).hexdigest() == spec["sha256"], "saved_array_identity")
    boot.need(total <= 1 << 26, "saved_array_payload_quota")
    return dict(members=len(expected), payload_bytes=total)


def volume_specs(boot, rows, indices, ids):
    result = {}
    for name, values in (("input_index", indices), ("ids", ids)):
        result[name] = dict(shape=[len(values)], dtype="<i8",
                            sha256=hashlib.sha256(struct.pack("<" + str(len(values)) + "q", *values)).hexdigest())
    for role in ("baseline", "candidate"):
        keys = set(rows[0][role])
        boot.need(all(set(r[role]) == keys for r in rows), "same_full_array_families")
        for key in keys:
            first = rows[0][role][key]
            result[role + "_" + key] = dict(shape=[len(rows), *first["shape"]], dtype=first["dtype"],
                                            rows=[r[role][key] for r in rows])
    return result
