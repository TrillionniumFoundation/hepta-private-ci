"""Byte transport only. Not a guard, oracle, provenance issuer or dispatcher."""
import struct

ROW_MAGIC = 0x31475250
BUDGET_MAGIC = 0x31474250
OUTPUT_MAGIC = 0x31524750

def _bytes(value, length, name):
    if type(value) is not bytes or len(value) != length:
        raise ValueError(name + ": exact original bytes required")
    return value

def row_packet(field_f32le, features_f64le, required_f64le, sign):
    """Copy original words; never round/normalize/recompute a coefficient."""
    if type(sign) is not int or sign not in (-1, 1):
        raise ValueError("Original sign must be -1 or +1, not bool")
    return (struct.pack("<4Q", ROW_MAGIC, 1, 48, 0)
            + _bytes(field_f32le, 384, "field")
            + _bytes(features_f64le, 384, "features")
            + _bytes(required_f64le, 8, "required")
            + struct.pack("<Q", 0 if sign == 1 else 1))

def budget_packet(field_f32le, parent_f32le, rms_f64le):
    return (struct.pack("<4Q", BUDGET_MAGIC, 1, 48, 0)
            + _bytes(field_f32le, 384, "field")
            + _bytes(parent_f32le, 384, "original parent")
            + _bytes(rms_f64le, 384, "original RMS"))

def output_header(output_bytes, actual_return_code, expected_mode):
    """Decode a saved native report only; this does not authenticate its origin."""
    _bytes(output_bytes, 1024, "output")
    if type(actual_return_code) is not int or actual_return_code != 0:
        raise ValueError("Entire output must be discarded on nonzero target return")
    if type(expected_mode) is not int or expected_mode not in (0, 1):
        raise ValueError("Exact entry mode required")
    magic, version, mode, complete, passed, max_grid, grid, reserved = struct.unpack_from("<8Q", output_bytes)
    if (magic != OUTPUT_MAGIC or version != 1 or mode != expected_mode or
            complete != 1 or passed not in (0, 1) or max_grid > 432 or
            grid != 432 or reserved != 0):
        raise ValueError("Invalid completed report header")
    return {"entry_mode": mode, "mathematical_pass_reported": bool(passed),
            "max_term_grid_exponent": max_grid, "fixed_scale_exponent": grid,
            "provenance_authenticated": False, "consumer_observed_F64_checked": False,
            "production_adoption_admitted": False}
