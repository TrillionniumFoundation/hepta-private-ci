"""Capture actual nominal returns without importing any mathematical reader."""
from fractions import Fraction
from .q_contract import KINDS, MATHEMATICAL_WIRE_LIMIT, WIRE_LIMIT
from .q_io import pin_bytes, require


def work_snapshot(work, api):
    require(type(work) is api.WorkReceipt, "WORK_RECEIPT_NOMINAL_TYPE")
    names = ("attempts", "completed", "operation_limit", "deadline_ns", "elapsed_ns")
    result = {}
    for name in names:
        value = getattr(work, name)
        require(type(value) is int and 0 <= value < 1 << 63, "WORK_INTEGER_FIELD")
        result[name] = value
    require(type(work.expired) is bool and type(work.by_kind) is tuple
            and len(work.by_kind) <= len(KINDS), "WORK_STRUCTURAL_FIELDS")
    result["expired"] = work.expired
    result["by_kind"] = []
    for row in work.by_kind:
        require(type(row) is tuple and len(row) == 2 and row[0] in KINDS
                and type(row[1]) is int and 0 <= row[1] <= 4097, "WORK_KIND_ROW")
        result["by_kind"].append(list(row))
    return result


def coordinates(result, api):
    values = [result.mean, result.variance]
    for item, optional in ((result.sqrt_interval, True), (result.risk_interval, False),
                           (result.log_cosh_interval, True), (result.h_point_interval, False),
                           (result.rhs_interval, False), (result.residual_interval, False),
                           (result.root_interval, False), (result.absolute_error_interval, False)):
        if optional and item is None:
            values.extend((None, None))
        else:
            require(type(item) is api.Interval, "NOMINAL_INTERVAL")
            values.extend((item.lower, item.upper))
    values.extend((result.derivative_lower, result.derivative_upper))
    require(len(values) == 20, "ACTUAL_COORDINATE_COUNT")
    return tuple(values)


def object_encoding(result, api):
    out = bytearray(b"MNE1")
    out += len(result.source_words).to_bytes(2, "big") + result.source_words + bytes((20,))
    for value in coordinates(result, api):
        if value is None:
            out += b"\x00"
            continue
        require(type(value) is Fraction and value.denominator > 0
                and max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 524288,
                "ACTUAL_FRACTION_TYPE_BITS")
        n, d = value.numerator, value.denominator
        nb, db = (abs(n).bit_length() + 7) // 8, (d.bit_length() + 7) // 8
        out += bytes((1, int(n < 0))) + nb.to_bytes(4, "big") + abs(n).to_bytes(nb, "big")
        out += db.to_bytes(4, "big") + d.to_bytes(db, "big")
        require(len(out) + 8 <= MATHEMATICAL_WIRE_LIMIT, "OBJECT_FIELDS_CAP")
    require(type(result.error_upper_f64_word) is int
            and 0 <= result.error_upper_f64_word < 1 << 64, "ACTUAL_UPPER_WORD")
    out += result.error_upper_f64_word.to_bytes(8, "big")
    return bytes(out)


def retain_return(result, api, writer, cid):
    require(type(result) is api.ResidualEnclosure, "RESULT_NOMINAL_TYPE")
    require(type(result.wire) is bytes and len(result.wire) <= WIRE_LIMIT, "RETURN_WIRE_CAP")
    wire_pin = writer.raw("cases/" + cid + "/RESULT.mne", result.wire, emergency=True)
    require(type(result.source_words) is bytes and len(result.source_words) <= 118,
            "RETURN_SOURCE_WORDS_CAP")
    source_pin = writer.raw("cases/" + cid + "/SOURCE.mni", result.source_words, emergency=True)
    fields = object_encoding(result, api)
    if fields != result.wire:
        writer.raw("cases/" + cid + "/OBJECT_FIELDS.mne", fields, emergency=True)
        raise ValueError("ACTUAL_OBJECT_WIRE_MISMATCH")
    require(len(result.wire) <= MATHEMATICAL_WIRE_LIMIT, "MATHEMATICAL_WIRE_CAP")
    require(result.scope == "EXACT_REAL_PROBLEM_OF_SUPPLIED_F64_WORDS"
            and result.execution_authority == "DENY_ALL", "RETURN_SCOPE")
    unknown = {name: getattr(result, name) for name in
               ("native_origin", "physical_cost", "model_error", "probability_projection_error")}
    require(all(value is None for value in unknown.values()), "UNKNOWN_FIELDS_CHANGED")
    return {"result": wire_pin, "source_words": source_pin,
            "object_fields_equal_original_wire": True, "object_fields_sha256": pin_bytes(fields)["sha256"],
            "work": work_snapshot(result.work, api), "scope": result.scope,
            "execution_authority": result.execution_authority, "unknown": unknown}
