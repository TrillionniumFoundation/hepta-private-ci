"""Seven new hand-derived arithmetic/parser controls. No original suite or model."""
from fractions import Fraction
import hashlib
import io
import struct
import traceback
import warnings
import zipfile
import f32_exact as f32
import npz_reader as reader


def run():
    result = {"status": "running", "groups_planned": 7, "groups_completed": 0,
              "assertions_attempted": 0, "assertions_passed": 0, "groups": [], "failure": None,
              "scope": "new tiny synthetic binary32/NPY controls, separate from actual input counts"}
    trace = {k: 0 for k in ("f32_logit_words_inspected", "paired_logit_coordinates_inspected",
        "stored_write_coordinates_inspected", "hidden_words_inspected", "npz_archives_attempted",
        "npz_archives_completed", "npy_members_attempted", "npy_members_completed", "npy_member_bytes_read")}
    result["synthetic_trace"] = trace
    def check(value, name):
        result["assertions_attempted"] += 1
        if not value:
            raise AssertionError(name)
        result["assertions_passed"] += 1
    def rejects(call, name):
        result["assertions_attempted"] += 1
        try:
            call()
        except ValueError:
            result["assertions_passed"] += 1
            return
        raise AssertionError(name)
    def raw(*words):
        return struct.pack("<"+"I"*len(words), *words)
    def fraction(value):
        return Fraction(int(value["numerator"]), int(value["denominator"]))
    def decode():
        known = [(0, 0), (0x80000000, 0), (0x3f800000, 1 << 149),
                 (0x3f000000, 1 << 148), (0xbf800000, -(1 << 149)),
                 (1, 1), (0x00800000, 1 << 23), (0x7f7fffff, ((1 << 24)-1) << 253)]
        for word, value in known:
            check(f32.units(word) == value, "hand_ieee_decode")
        check(f32.order(0) == f32.order(0x80000000), "signed_zero_equal_order")
    def nonfinite():
        for word in (0x7f800000, 0xff800000, 0x7fc00000, 0x7f800001):
            rejects(lambda word=word: f32.units(word), "nonfinite_decoder_reject")
        rejects(lambda: f32.scan(raw(0x3f800000, 0x7f800000), 0, [0], trace), "nonfinite_scan_reject")
    def margins():
        exact = f32.scan(raw(0x40000000, 0x3f800000, 0x3f800000, 0), 0, [0, 1], trace)
        check(exact["argmax"] == 0 and exact["competitor"] == 1
              and fraction(exact["margin_exact"]) == 1 and exact["margin_at_least_one"]
              and exact["compressed_margin_exactly_matches"], "full_and_compressed_boundary")
        below = f32.scan(raw(0x3fffffff, 0x3f800000, 0, 0), 0, [0, 1], trace)
        check(fraction(below["margin_exact"]) == 1-Fraction(1, 1 << 23)
              and not below["margin_at_least_one"], "margin_adjacent_below")
        tie = f32.scan(raw(0x80000000, 0, 0xbf800000), 0, [0, 1], trace)
        check(tie["argmax"] == 0 and tie["competitor"] == 1 and fraction(tie["margin_exact"]) == 0, "first_tie_signed_zero")
    def differences():
        zero = raw(0, 0, 0, 0)
        below = f32.difference(zero, raw(0x3951b717, 0, 0, 0), [0, 1, 2], trace)
        above = f32.difference(zero, raw(0x3951b718, 0, 0, 0), [0, 1, 2], trace)
        check(fraction(below["max_abs_difference_exact"]) == Fraction(13743895, 1 << 36)
              and below["max_difference_at_most_1_over_5000"], "protection_adjacent_below")
        check(fraction(above["max_abs_difference_exact"]) == Fraction(13743896, 1 << 36)
              and not above["max_difference_at_most_1_over_5000"], "protection_adjacent_above")
        signs = f32.difference(zero, raw(0x3f800000, 0xbf800000, 0, 0), [0, 1, 2], trace)
        check(fraction(signs["difference_min_exact"]) == -1 and fraction(signs["difference_max_exact"]) == 1
              and fraction(signs["parent_to_candidate_kl_upper_bound_exact"]) == Fraction(1, 2), "hand_oscillation_kl")
        signed_zero = f32.difference(zero, raw(0x80000000, 0, 0, 0), [0, 1, 2], trace)
        check(signed_zero["changed_logit_bit_patterns"] == 1 and fraction(signed_zero["max_abs_difference_exact"]) == 0
              and fraction(signed_zero["parent_to_candidate_kl_upper_bound_exact"]) == 0, "signed_zero_bit_change_not_energy")
        outside = f32.difference(zero, raw(0, 0, 0, 0x3f800000), [0, 1, 2], trace)
        check(outside["unedited_logit_bit_patterns_changed"] == 1, "outside_change_cannot_be_skipped")
        all_changed = f32.difference(zero, raw(0x3f800000, 0x40000000, 0x40400000, 0x40800000), [0, 1, 2], trace)
        check(fraction(all_changed["difference_min_exact"]) == 1
              and fraction(all_changed["difference_max_exact"]) == 4, "range_without_zero_not_assumed")
    def norm():
        value = f32.norm_squared(raw(0x3f800000, 0, 0x3f000000),
                                 raw(0x3f800001, 0x80000000, 0xbf000000), trace)
        check(fraction(value["squared_norm_exact"]) == 1+Fraction(1, 1 << 46)
              and value["coordinates"] == value["changed_bit_patterns"] == 3, "hand_norm_and_signed_zero")
    def npy_blob(payload, shape, descr="<f4", header=None):
        if header is None:
            header = repr({"descr": descr, "fortran_order": False, "shape": shape})
        text = header.encode("ascii")
        text += b" "*((16-(10+len(text)+1) % 16) % 16)+b"\n"
        return b"\x93NUMPY\x01\x00"+len(text).to_bytes(2, "little")+text+payload
    def identity(payload, shape, dtype):
        return {"shape": list(shape), "dtype": dtype, "bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest()}
    fraw = raw(0x3f800000, 0x80000000)
    fidentity = identity(fraw, (1, 2), "float32")
    def npy_checks():
        value = reader.npy(npy_blob(fraw, (1, 2)), fidentity)
        check(value.shape == (1, 2) and value.row(0).tobytes() == fraw, "npy_raw_signed_zero_preserved")
        duplicate = "{'descr':'<f4','descr':'<f4','fortran_order':False,'shape':(1,2)}"
        rejects(lambda: reader.npy(npy_blob(fraw, (1, 2), header=duplicate), fidentity), "npy_duplicate_key")
        for header in ("{'descr':'<f4','fortran_order':True,'shape':(1,2)}",
                       "{'descr':'|O','fortran_order':False,'shape':(1,2)}",
                       "{'descr':'>f4','fortran_order':False,'shape':(1,2)}"):
            rejects(lambda header=header: reader.npy(npy_blob(fraw, (1, 2), header=header), fidentity), "npy_layout_dtype_reject")
        rejects(lambda: reader.npy(npy_blob(fraw, (1, 2))[:-1], fidentity), "npy_truncated_payload")
        iraw = struct.pack("<q", 7)
        ivalue = reader.npy(npy_blob(iraw, (1,), "<i8"), identity(iraw, (1,), "int64"))
        check(ivalue.int64() == [7], "npy_int64_decode")
    def npz_checks():
        iraw = struct.pack("<q", 7)
        lraw = raw(0, 0x3f800000, 0xbf800000, 0)
        arrays = {"call_ids": (iraw, (1,), "<i8", "int64"),
                  "hidden": (fraw, (1, 2), "<f4", "float32"),
                  "logits": (lraw, (1, 4), "<f4", "float32")}
        expected = {k: identity(v[0], v[1], v[3]) for k, v in arrays.items()}
        def bundle(names):
            target = io.BytesIO()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED) as z:
                    for name in names:
                        payload, shape, descr, _ = arrays[name]
                        z.writestr(name+".npy", npy_blob(payload, shape, descr))
            return target.getvalue()
        values = reader.npz(bundle(["call_ids", "hidden", "logits"]), expected, trace)
        check(values["call_ids"].int64() == [7] and values["hidden"].row(0).tobytes() == fraw, "three_member_npz")
        rejects(lambda: reader.npz(bundle(["call_ids", "hidden", "hidden"]), expected, trace), "npz_duplicate_roster")
        rejects(lambda: reader.npz(bundle(["call_ids", "hidden"]), expected, trace), "npz_missing_roster")
    for name, action in (("finite_ieee_decode", decode), ("nonfinite_rejection", nonfinite),
                         ("full_compressed_margin_and_ties", margins), ("protection_difference_and_kl", differences),
                         ("stored_norm", norm), ("npy_parser", npy_checks), ("npz_parser", npz_checks)):
        row = {"name": name, "status": "started"}
        result["groups"].append(row)
        try:
            action()
            row["status"] = "passed"
            result["groups_completed"] += 1
        except BaseException as error:
            row["status"] = "failed"
            result["failure"] = {"group": name, "type": type(error).__name__,
                                 "message": str(error), "traceback": traceback.format_exc()}
            result["status"] = "failed"
            return result
    result["status"] = "passed"
    return result

