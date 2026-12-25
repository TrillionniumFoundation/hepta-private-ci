"""Fixed x[64] projection. No model, target decode, ID-based gate, or RNG."""
import ast
import binascii
import hashlib
import io
import json
import stat
import struct
import time
import zipfile

PINS = {
    "P": (211074, "912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5"),
    "C": (101091, "1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47"),
    "expected": (23781, "1aa39e6a671f8de5c4b243038d2e1cb0a759459ddbc0909dab31c16425f8eb1c"),
}
ID_SHA = {
    "P": "97a526e6d5ce46623589d3f6011e56f9ff39f3678794a16b25d27768baf6b864",
    "C": "7cad6a27ab0585a3270778f1074010cbe20817e7e434bbfac1aa36580fd38c83",
}
ORIGINAL_P_X_ARRAY_SHA = "befdfab7b21f5eca13543150e94af644bdd30d3a23bd2b18f30d5308ca85bf0b"
LIMITS = dict(archives=2, central_members=8, selected_members=4, member_calls=32,
              member_reserved_bytes=1048576, selected_bytes=831000,
              header_bytes=4096, header_ast_nodes=512, x_words=203520,
              visibility_words=101760, id_words=1590, feature_words=1590,
              prefix_bytes=262144, canonical_bytes=826800, hash_bytes=8388608)

class FeatureWork:
    def __init__(self):
        self.started = time.monotonic()
        self.state = {"counts": dict.fromkeys(LIMITS, 0), "first_error": None,
                      "completed": False, "limits": dict(LIMITS), "work_seconds": 20}
    def need(self, condition, name):
        if not condition:
            if self.state["first_error"] is None:
                self.state["first_error"] = name
            error = ValueError("VISIBILITY_FEATURE:" + name)
            error.feature_work = self.state
            raise error
    def tick(self, name, amount=1):
        self.need(type(amount) is int and amount >= 0, "nonnegative_charge")
        self.state["counts"][name] += amount
        self.need(self.state["counts"][name] <= LIMITS[name], name + "_cap")
    def checkpoint(self):
        self.need(time.monotonic() - self.started <= 20, "work_deadline")
    def pin(self, raw):
        self.need(type(raw) is bytes, "immutable_bytes")
        self.tick("hash_bytes", len(raw))
        return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    def fixed(self, name, raw):
        pin = self.pin(raw)
        self.need((pin["bytes"], pin["sha256"]) == PINS[name], name + "_whole_pin")
        return pin

def _header(raw, w):
    w.need(type(raw) is bytes and len(raw) >= 10 and raw[:6] == b"\x93NUMPY", "npy_magic")
    version = raw[6:8]
    w.need(version in (b"\x01\x00", b"\x02\x00"), "npy_version")
    offset = 10 if version == b"\x01\x00" else 12
    w.need(len(raw) >= offset, "npy_length_field")
    n = int.from_bytes(raw[8:offset], "little")
    w.need(0 < n <= 1024 and offset + n <= len(raw), "npy_header_size")
    w.tick("header_bytes", n)
    header = raw[offset:offset+n]
    w.need(header.endswith(b"\n"), "npy_header_newline")
    node = ast.parse(header.decode("latin1").strip(), mode="eval")
    nodes = list(ast.walk(node)); w.tick("header_ast_nodes", len(nodes))
    w.need(len(nodes) <= 128 and isinstance(node.body, ast.Dict), "npy_literal_dict")
    keys = [ast.literal_eval(k) for k in node.body.keys]
    w.need(len(keys) == 3 and all(type(k) is str for k in keys)
           and set(keys) == {"descr", "fortran_order", "shape"}, "npy_keys")
    meta = ast.literal_eval(node.body)
    w.need(type(meta["fortran_order"]) is bool, "npy_fortran_bool")
    w.need(type(meta["shape"]) is tuple and all(type(n) is int for n in meta["shape"]), "npy_shape_tuple")
    return meta, raw[offset+n:], offset+n, list(version)

def _npy(raw, field, rows, w):
    w.need(field in ("x", "id") and type(rows) is int and 1 <= rows <= 1078, "fixed_npy_request")
    meta, payload, header_size, version = _header(raw, w)
    shape, dtype, width = ((rows, 128), "<f4", 4) if field == "x" else ((rows,), "<i8", 8)
    w.need(meta["descr"] == dtype and meta["shape"] == shape, "fixed_npy_dtype_shape")
    expected = rows * (128 if field == "x" else 1) * width
    w.need(len(payload) == expected, "exact_npy_payload")
    w.tick("canonical_bytes", expected)
    if field == "x" and meta["fortran_order"]:
        canonical = bytearray(expected)
        for r in range(rows):
            for c in range(128):
                source, target = 4 * (r + c * rows), 4 * (r * 128 + c)
                canonical[target:target+4] = payload[source:source+4]
            if r % 32 == 0:
                w.checkpoint()
        canonical = bytes(canonical)
    else:
        canonical = bytes(payload)
    ids = None
    if field == "x":
        for i in range(rows * 128):
            word = struct.unpack_from("<I", canonical, 4 * i)[0]
            w.tick("x_words")
            w.need(word == 0x80000000 or 0 <= word <= 0x3f800000, "finite_x_in_unit_interval")
            if i % 128 >= 64:
                w.tick("visibility_words")
                w.need(word in (0, 0x80000000, 0x3f800000), "binary_visibility_word")
            if i % 1024 == 0:
                w.checkpoint()
    else:
        ids = []
        for i in range(rows):
            w.tick("id_words")
            value = struct.unpack_from("<q", canonical, 8 * i)[0]
            w.need(0 <= value < 1797, "original_id_domain")
            ids.append(value)
        w.need(len(set(ids)) == rows, "unique_original_ids")
    legacy_header = json.dumps({"shape": list(shape), "dtype": dtype}, sort_keys=True).encode()
    report = {"npy": w.pin(raw), "payload": w.pin(payload), "canonical_C": w.pin(canonical),
              "legacy_array_identity": w.pin(legacy_header + b"\0" + canonical)["sha256"],
              "shape": list(shape), "dtype": dtype, "fortran_order": meta["fortran_order"],
              "header_bytes": header_size, "version": version}
    return canonical, ids, report

def _archive(raw, rows, w):
    w.tick("archives"); w.checkpoint()
    w.need(type(raw) is bytes and len(raw) <= 262144, "bounded_archive")
    with zipfile.ZipFile(io.BytesIO(raw), "r") as archive:
        members = archive.infolist()
        w.tick("central_members", len(members))
        w.need(len(members) == 4 and {x.filename for x in members} ==
               {"x.npy", "target.npy", "label.npy", "id.npy"}, "exact_archive_members")
        for info in members:
            mode = (info.external_attr >> 16) & 0xffff
            w.need(not info.is_dir() and not stat.S_ISLNK(mode) and not (info.flag_bits & 1), "regular_unencrypted_member")
            w.need(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "member_compression")
            w.need(0 <= info.header_offset < len(raw) and 0 <= info.compress_size <= len(raw), "member_location")
            width = 128 * 4 if info.filename == "x.npy" else 64 * 4 if info.filename == "target.npy" else 8
            w.need(rows * width + 10 <= info.file_size <= rows * width + 1036, "bounded_member_size")
        result = {}
        for field in ("x", "id"):
            info = archive.getinfo(field + ".npy"); w.tick("selected_members")
            parts, remaining = [], info.file_size
            with archive.open(info, "r") as handle:
                while remaining:
                    w.checkpoint(); size = min(65536, remaining)
                    w.tick("member_calls"); w.tick("member_reserved_bytes", size)
                    part = handle.read(size); w.tick("selected_bytes", len(part))
                    w.need(0 < len(part) <= size, "member_progress")
                    parts.append(part); remaining -= len(part)
                w.tick("member_calls"); w.tick("member_reserved_bytes")
                tail = handle.read(1); w.tick("selected_bytes", len(tail))
                w.need(tail == b"", "member_eof")
            data = b"".join(parts)
            w.need((binascii.crc32(data) & 0xffffffff) == info.CRC, "member_crc")
            result[field] = _npy(data, field, rows, w)
    return result

def _features(canonical_x, rows, w):
    bits, words = [], []
    for r in range(rows):
        w.tick("feature_words")
        word = struct.unpack_from("<I", canonical_x, 4 * (128 * r + 64))[0]
        w.need(word in (0, 0x80000000, 0x3f800000), "selected_binary_visibility")
        words.append(format(word, "08x"))
        bits.append(1 if word == 0x3f800000 else 0)
    return {"bits": bits, "words_u32_hex": words, "counts": [bits.count(0), bits.count(1)]}

def extract_visibility(train_raw, cohort_raw, expected_raw, work=None):
    """Inputs are owned immutable bytes already read under the outer file contract."""
    w = FeatureWork() if work is None else work
    try:
        pins = {"P": w.fixed("P", train_raw), "C": w.fixed("C", cohort_raw),
                "expected": w.fixed("expected", expected_raw)}
        expected = json.loads(expected_raw)
        w.need(type(expected) is dict and set(expected) ==
               {"P_ids", "C_ids", "columns", "mode", "payload_sha256", "source"}, "fixed_expected_keys")
        w.need(len(expected["P_ids"]) == 1078 and len(expected["C_ids"]) == 512
               and expected["C_ids"] == expected["P_ids"][:512], "expected_full_ID_order")
        P, C = _archive(train_raw, 1078, w), _archive(cohort_raw, 512, w)
        for name, data in (("P", P), ("C", C)):
            w.need(data["id"][1] == expected[name + "_ids"], name + "_exact_ID_order")
            w.need(data["id"][2]["canonical_C"]["sha256"] == ID_SHA[name], name + "_ID_payload_pin")
        w.need(P["x"][2]["legacy_array_identity"] == ORIGINAL_P_X_ARRAY_SHA, "original_preparation_x_identity")
        w.tick("prefix_bytes", 512 * 128 * 4)
        w.need(C["x"][0] == P["x"][0][:512 * 128 * 4], "whole_C_x_equals_P_prefix")
        projected = {"P": _features(P["x"][0], 1078, w), "C": _features(C["x"][0], 512, w)}
        w.need(projected["C"]["bits"] == projected["P"]["bits"][:512]
               and projected["C"]["words_u32_hex"] == projected["P"]["words_u32_hex"][:512], "feature_prefix")
        result = {
            "schema": "hepta.visibility-bit.partition.v1", "status": "complete",
            "feature": {"source": "original request x", "column_zero_based": 64,
                        "selection_time": "before complete policy", "states": [0, 1],
                        "target_label_decoded": False, "ID_used_as_feature": False},
            "inputs": pins, "P_ids": P["id"][1], "C_ids": C["id"][1], "partitions": projected,
            "arrays": {name: {field: data[field][2] for field in ("x", "id")}
                       for name, data in (("P", P), ("C", C))},
            "packet_sha256": expected["payload_sha256"], "catalog_source": expected["source"],
            "observability_scope": "fixed corrupted-digits prototype with an explicitly supplied visibility mask",
            "original_constructor_blob": "3f24fda8fe94498545667a80a836f216fb7eee70",
            "runtime_claim": "byte extraction only; outer reader/source/runtime and terminal receipt are separate",
            "new_model": 0, "new_AD": 0, "new_RNG": 0, "target_label_payload_decodes": 0,
            "whole_archive_contains_target_label_bytes": True,
        }
        w.checkpoint()
        encoded = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        w.need(len(encoded) <= 65536, "feature_json_cap")
        w.state["output_pin"] = w.pin(encoded)
        w.state["completed"] = True
        return result, encoded, w.state
    except Exception as error:
        if w.state["first_error"] is None:
            w.state["first_error"] = type(error).__name__ + ":" + str(error)
        error.feature_work = w.state
        raise
