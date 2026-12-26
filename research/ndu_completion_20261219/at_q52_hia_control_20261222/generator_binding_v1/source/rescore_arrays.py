"""Bounded NPZ decoding and complete saved-field comparisons; no model calls."""
import ast
import hashlib
import io
import struct
import zipfile
import numpy as np

DTYPES = {np.dtype("<f4"), np.dtype("<f8"), np.dtype("<i8")}
FIELDS = ("id", "metrics", "root_moment_eta5", "quality", "pixel", "macs", "utility", "route_mass")
OLD_FIELDS = ("id", "root_moment_eta5", "quality", "macs", "utility", "route_mass")

def need(ok, why):
    if not ok: raise ValueError(why)

def pin(value):
    raw = value.tobytes(order="C")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def decode(raw, name, ledger):
    row = dict(name=name, members=[], complete=False, error=None)
    ledger["archives"].append(row)
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            items = archive.infolist()
            need(0 < len(items) <= 32 and len({x.filename for x in items}) == len(items),
                 "bounded_unique_NPZ_members")
            result = {}
            for info in items:
                need(info.filename.endswith(".npy") and "/" not in info.filename
                     and "\\" not in info.filename and not info.flag_bits & 1
                     and info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                     and 10 <= info.file_size <= 2 << 20, "ordinary_bounded_NPY_member")
                need(ledger["members"] < 256
                     and ledger["reserved_bytes"] + info.file_size <= 16 << 20, "whole_NPZ_decode_cap")
                ledger["members"] += 1; ledger["reserved_bytes"] += info.file_size
                member = dict(name=info.filename, reserved=info.file_size, returned=0, parsed=False)
                row["members"].append(member)
                data = archive.read(info)
                member["returned"] = len(data); ledger["returned_bytes"] += len(data)
                need(len(data) == info.file_size and data[:6] == b"\x93NUMPY", "complete_NPY_bytes")
                version = tuple(data[6:8])
                need(version in ((1, 0), (2, 0)), "NPY_version")
                start = 10 if version == (1, 0) else 12
                length = struct.unpack("<H" if start == 10 else "<I", data[8:start])[0]
                need(0 < length <= 10000 and start + length <= len(data), "bounded_NPY_header")
                header = ast.literal_eval(data[start:start+length].decode("latin1").strip())
                need(type(header) is dict and set(header) == {"descr", "fortran_order", "shape"}
                     and type(header["fortran_order"]) is bool and type(header["descr"]) is str
                     and type(header["shape"]) is tuple and len(header["shape"]) <= 3,
                     "plain_numeric_NPY_header")
                need(header["descr"] in ("<f4", "<f8", "<i8"), "explicit_little_endian_dtype")
                dtype = np.dtype(header["descr"])
                need(dtype in DTYPES and not dtype.hasobject and dtype.fields is None, "plain_numeric_dtype")
                count = 1
                for dim in header["shape"]:
                    need(type(dim) is int and 0 <= dim <= 262144, "bounded_dimension")
                    count *= dim
                    need(count <= 262144, "bounded_array_elements")
                payload = data[start+length:]
                need(len(payload) == count * dtype.itemsize, "exact_NPY_shape_payload")
                value = np.frombuffer(payload, dtype=dtype).reshape(header["shape"], order="F" if header["fortran_order"] else "C").copy(order="C")
                need(np.isfinite(value).all(), "finite_saved_array")
                result[info.filename[:-4]] = value
                member.update(parsed=True, shape=list(value.shape), dtype=value.dtype.str, pin=pin(value))
            row["complete"] = True
            return result
    except BaseException as error:
        row["error"] = dict(type=type(error).__name__, message=str(error)[:1000]); raise

def data_gate(data, cohort, plan):
    need(set(data) == set(cohort) == {"x", "target", "label", "id"}, "original_data_members")
    for table, n in ((data, 1078), (cohort, 512)):
        for name, width in (("x", 128), ("target", 64)):
            value = table[name]
            need(value.dtype == np.dtype("<f4") and value.shape == (n, width)
                 and ((value >= 0) & (value <= 1)).all(), "original_F32_data")
        need(np.isin(table["x"][:, 64:], [0, 1]).all(), "original_visibility_bits")
        for name in ("label", "id"):
            need(table[name].dtype == np.dtype("<i8") and table[name].shape == (n,), "integer_data_ids")
        need(np.isin(table["label"], np.arange(10)).all() and len(set(table["id"].tolist())) == n
             and ((table["id"] >= 0) & (table["id"] < 1797)).all(), "original_ID_domain")
    need(data["id"][:2].tolist() == [1059, 205]
         and pin(data["id"]) == plan["common"]["P"]["ids"]
         and pin(cohort["id"]) == plan["common"]["C"]["ids"], "frozen_real_P_and_C_order")
    lookup = {int(value): index for index, value in enumerate(data["id"])}
    need(all(int(value) in lookup for value in cohort["id"]), "C_subset_P_by_ID")
    indices = np.array([lookup[int(value)] for value in cohort["id"]], dtype="<i8")
    need(all(data[n][indices].tobytes() == cohort[n].tobytes() for n in data),
         "same_actual_contexts_not_ID_labels_only")
    need(all(cohort[n].tobytes() == data[n][:512].tobytes() for n in data), "original_saved_training_prefix")
    return indices

def table_gate(table, ids, full):
    expected = FIELDS if full else OLD_FIELDS
    need(set(table) == set(expected) and table["id"].dtype == np.dtype("<i8")
         and table["id"].tobytes() == ids.tobytes(), "old_table_and_real_ID_order")
    for name in expected:
        if name == "id": continue
        width = (4,) if name == "metrics" else (5,) if name == "route_mass" else ()
        need(table[name].dtype == np.dtype("<f8") and table[name].shape == (1078, *width), "saved_field_layout")
    need((table["root_moment_eta5"] > 0).all(), "positive_saved_moment")
    if full:
        for col, name, sign in ((0, "root_moment_eta5", 1), (1, "quality", -1), (2, "pixel", 1)):
            need(table["metrics"][:, col].copy().tobytes() == (sign * table[name]).tobytes(),
                 "saved_four_column_join")
        need(((table["metrics"][:, 3] >= 0) & (table["metrics"][:, 3] <= 1)).all()
             and ((table["macs"] >= 0) & (table["macs"] <= 18000)).all(),
             "stored_normalized_and_raw_MAC_domains")
        # Keep the producer's F64 normalized column. Do not replace its division
        # with NumPy division, or claim equality to the exact rational raw MAC / 18000.

def compare(old, new, name, ledger):
    arrays, report = {"id": new["id"].copy()}, {}
    for field in old:
        if field == "id": continue
        a, b = old[field], new[field]
        need(ledger["compared_elements"] + a.size <= 150000, "saved_field_comparison_cap")
        ledger["compared_elements"] += a.size
        aw, bw = a.view("<u8"), b.view("<u8")
        changed = aw != bw
        delta = b - a
        arrays[field + "__old_words"] = aw.copy()
        arrays[field + "__new_words"] = bw.copy()
        arrays[field + "__delta_f64"] = delta
        report[field] = dict(old=pin(a), new=pin(b), all_words_equal=not bool(changed.any()),
            changed_elements=int(changed.sum()), changed_rows=int(changed.reshape(1078, -1).any(axis=1).sum()),
            min_delta_f64=float(delta.min()), max_delta_f64=float(delta.max()),
            delta_scope="ordinary F64 subtraction; complete old/new words include signed zero")
    ledger["comparisons"][name] = report
    return arrays, report
