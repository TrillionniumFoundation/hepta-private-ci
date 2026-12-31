"""Bound-array adapter; actual use also requires a frozen file/profile loader."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import storage_gap

CORE_SHA256 = "a48eb074824f36d172168d4c68495e4301fff809410f3c4560650e8f40cd0f5b"
SCHEMA = "hepta.storage-gap.bound-arrays.v1"
FIELDS = ("base_w1", "base_b1", "a1", "b1", "base_w3", "base_b3",
          "a3", "b3", "base_ln_weight", "base_ln_bias")
ROSTERS = {"coefficients": {"a0", "a1", "v", "w"}, "analytic": {"C", "D"},
           "original_fields": set(FIELDS), "final_fields": set(FIELDS),
           "candidate_aux": {"u", "selected_rows"}}
MAX_ARRAY_ELEMENTS = 768 * 768
MAX_ARRAY_BYTES_TOTAL = 128 * 1024 * 1024


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _digest(value):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("complete lowercase SHA256 required")


def _record_valid(record):
    if type(record) is not dict or set(record) != {"shape", "dtype", "sha256"}:
        raise ValueError("exact shape/dtype/SHA record required")
    if (type(record["shape"]) is not list or len(record["shape"]) not in (1, 2)
            or any(type(x) is not int or x < 0 for x in record["shape"])
            or record["dtype"] not in ("float32", "float64", "int64")):
        raise ValueError("invalid array identity metadata")
    _digest(record["sha256"])


def _records(groups, work):
    out, total = {}, 0
    if type(groups) is not dict or set(groups) != set(ROSTERS):
        raise ValueError("exact five-group roster required")
    for group in sorted(ROSTERS):
        arrays = groups[group]
        if type(arrays) is not dict or set(arrays) != ROSTERS[group]:
            raise ValueError("array group roster mismatch")
        out[group] = {}
        for name, a in sorted(arrays.items()):
            work["array_identity_attempts"] += 1
            if (not isinstance(a, np.ndarray) or a.ndim not in (1, 2)
                    or a.size > MAX_ARRAY_ELEMENTS or a.dtype not in
                    (np.dtype("<f4"), np.dtype("<f8"), np.dtype("<i8"))):
                raise ValueError("array shape/dtype/count outside bound")
            total += a.nbytes
            if total > MAX_ARRAY_BYTES_TOTAL:
                raise ValueError("total supplied array bytes exceed fixed cap")
            if not np.isfinite(a).all():
                raise ValueError("nonfinite bound input array")
            raw = a.tobytes(order="C")
            work["array_bytes_hashed"] += len(raw)
            out[group][name] = {"shape": list(a.shape), "dtype": str(a.dtype), "sha256": _sha(raw)}
            work["array_identity_completions"] += 1
    return out


def _physical_shapes(fields):
    w = fields["base_w1"]
    if w.ndim != 2 or w.shape[0] != w.shape[1] or not 5 <= w.shape[0] <= 768:
        raise ValueError("ten-field physical feature dimension must be 5..768")
    d = w.shape[0]
    shapes = {"base_w1": (d, d), "base_b1": (d,), "base_w3": (d,),
              "base_b3": (1,), "base_ln_weight": (d,), "base_ln_bias": (d,)}
    for a, b, outputs in (("a1", "b1", 4), ("a3", "b3", 1)):
        x = fields[a]
        if x.ndim != 2 or x.shape[1] != d or not 1 <= x.shape[0] <= d:
            raise ValueError("invalid original/final LoRA dimensions")
        shapes[a], shapes[b] = x.shape, (outputs, x.shape[0])
    for name in FIELDS:
        if fields[name].dtype != np.dtype("<f4") or fields[name].shape != shapes[name]:
            raise ValueError("ten-field physical layout mismatch")
    return d


def _fraction_record(record):
    from fractions import Fraction
    required = {"numerator_hex", "denominator_hex"}
    optional = {"decimal_lower", "decimal_upper"}
    if type(record) is not dict or not required <= set(record) <= required | optional:
        raise ValueError("exact proxy Fraction record required")
    numbers = []
    for name in ("numerator_hex", "denominator_hex"):
        text = record[name]
        if type(text) is not str or len(text) > 4100:
            raise ValueError("hex Fraction text exceeds fixed cap")
        value = int(text, 16)
        if hex(value) != text or abs(value).bit_length() > storage_gap.MAX_BITS:
            raise ValueError("noncanonical or over-cap Fraction integer")
        numbers.append(value)
    if numbers[0] < 0 or numbers[1] <= 0:
        raise ValueError("proxy squared energy must be nonnegative")
    value = Fraction(*numbers)
    if (value.numerator, value.denominator) != tuple(numbers):
        raise ValueError("proxy Fraction must already be reduced")
    return value


def _core_identity(work):
    work["core_source_checks_attempted"] += 1
    if _sha(Path(storage_gap.__file__).read_bytes()) != CORE_SHA256:
        raise ValueError("qualified storage-gap core identity changed")
    work["core_source_checks_completed"] += 1


def bind_and_audit(groups, binding, *, trace=None):
    """No NPZ/model load, constructor, decoder, optimizer, or model forward."""
    if trace is not None and (type(trace) is not dict or trace):
        raise ValueError("trace must be None or an empty ordinary dict")
    target = {} if trace is None else trace
    work = dict.fromkeys(("array_identity_attempts", "array_identity_completions",
                          "array_bytes_hashed", "core_source_checks_attempted",
                          "core_source_checks_completed", "other_fields_compared",
                          "audit_calls_attempted", "audit_calls_completed"), 0)
    target.update(api="bind_and_audit", status="running", completed=False,
                  error_type=None, error=None, work=work, core_trace={})
    try:
        if (sys.byteorder != "little" or sys.float_info.radix != 2
                or sys.float_info.mant_dig != 53 or sys.float_info.max_exp != 1024):
            raise ValueError("little-endian native uint and IEEE binary64 host required")
        _core_identity(work)
        required = {"schema", "parent_id", "groups", "u_binary64_bits_hex", "proxy_energy"}
        if type(binding) is not dict or set(binding) != required or binding["schema"] != SCHEMA:
            raise ValueError("exact bound-array schema required")
        _digest(binding["parent_id"])
        if type(binding["groups"]) is not dict or set(binding["groups"]) != set(ROSTERS):
            raise ValueError("binding group roster mismatch")
        for group, names in ROSTERS.items():
            records = binding["groups"][group]
            if type(records) is not dict or set(records) != names:
                raise ValueError("binding member roster mismatch")
            for record in records.values():
                _record_valid(record)
        before = _records(groups, work)
        if before != binding["groups"]:
            raise ValueError("supplied array identity differs from frozen binding")
        if _sha(_canonical(before["original_fields"])) != binding["parent_id"]:
            raise ValueError("complete original parent identity mismatch")
        original, final = groups["original_fields"], groups["final_fields"]
        if _physical_shapes(original) != _physical_shapes(final):
            raise ValueError("original/final physical dimensions differ")
        for name in FIELDS:
            if name not in ("base_w1", "base_w3"):
                work["other_fields_compared"] += 1
                if (original[name].dtype != final[name].dtype
                        or original[name].shape != final[name].shape
                        or original[name].tobytes(order="C") != final[name].tobytes(order="C")):
                    raise ValueError("one of the other eight parameter fields changed")
        aux = groups["candidate_aux"]
        if aux["u"].dtype != np.dtype("<f8") or aux["u"].shape != (1,):
            raise ValueError("stored candidate u must be exactly one binary64")
        u_bits = format(int(aux["u"].view(np.uint64)[0]), "016x")
        if binding["u_binary64_bits_hex"] != u_bits:
            raise ValueError("candidate u differs from the frozen public-result point")
        proxy = _fraction_record(binding["proxy_energy"])
        coefficients, analytic = groups["coefficients"], groups["analytic"]
        work["audit_calls_attempted"] += 1
        audit = storage_gap.audit_storage_gap(
            coefficients["a0"], coefficients["a1"], coefficients["v"], coefficients["w"],
            analytic["C"], analytic["D"], aux["u"][0],
            original["base_w1"], final["base_w1"], original["base_w3"], final["base_w3"],
            aux["selected_rows"], expected_proxy_sq=proxy, trace=target["core_trace"])
        work["audit_calls_completed"] += 1
        after = _records(groups, work)
        _core_identity(work)
        if after != before:
            raise ValueError("bound arrays changed during the read-only audit")
        result = {"status": "bound_ten_field_storage_gap", "audit": audit,
                  "parent_id": binding["parent_id"], "binding_sha256": _sha(_canonical(binding)),
                  "core_sha256": CORE_SHA256, "arrays_unchanged": True,
                  "other_eight_fields_bitwise_unchanged": True,
                  "ten_field_update_sq": audit["total"]["stored_update_sq"],
                  "file_provenance_verified_here": False,
                  "npz_loads_here": 0, "candidate_constructions_here": 0,
                  "decoder_runs_here": 0, "model_forwards_here": 0,
                  "work": dict(work)}
        target["completed"] = True
        return result
    except BaseException as exc:
        target["error_type"], target["error"] = type(exc).__name__, str(exc)
        raise
    finally:
        target["status"] = "completed" if target["completed"] else "failed"
