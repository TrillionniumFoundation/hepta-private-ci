"""Eight fixed synthetic byte tests; no real NPZ, model, AD, or filesystem input."""
import io
import json
import struct
import time
import zipfile
from visibility_feature import FeatureWork, _archive, _features, _npy

NAMES = (
    "F01_C_words_and_projection", "F02_F_layout_and_negative_zero",
    "F03_wrong_dtype_rejected", "F04_nonbool_order_rejected",
    "F05_nonbinary_mask_rejected", "F06_nonfinite_input_rejected",
    "F07_duplicate_ID_rejected", "F08_only_x_and_id_payloads_decoded",
)

def npy_bytes(payload, shape, descr, order=False):
    header = repr({"descr": descr, "fortran_order": order, "shape": shape}).encode("ascii")
    header += b" " * ((-10 - len(header) - 1) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + payload

def words():
    values = [0] * 256
    values[0], values[128], values[192] = 0x3e800000, 0x3f000000, 0x3f800000
    return values

def image(values=None, order=False, descr="<f4"):
    values = words() if values is None else values
    sequence = [values[r*128+c] for c in range(128) for r in range(2)] if order is True else values
    return npy_bytes(b"".join(struct.pack("<I", v) for v in sequence), (2, 128), descr, order)

def run_feature_qualification():
    started = time.monotonic()
    rows = []
    def require(ok, name):
        if not ok:
            raise AssertionError(name)
    def one(index, expected, action):
        w = FeatureWork()
        w.started = started
        row = {"name": NAMES[index], "expected": expected, "status": "incomplete"}
        try:
            w.checkpoint()
            detail = action(w)
            w.checkpoint()
            require(expected is None, "expected_rejection_not_seen")
            row.update(status="passed", outcome="returned", detail=detail)
        except Exception as error:
            row["error"] = {"type": type(error).__name__, "message": str(error)}
            if expected is not None and type(error) is ValueError and str(error) == "VISIBILITY_FEATURE:" + expected:
                row.update(status="passed", outcome="designated_rejection")
            else:
                row["status"] = "failed"
        row["work"] = w.state
        rows.append(row)
        return row["status"] == "passed"
    def C(w):
        canonical, ids, report = _npy(image(), "x", 2, w)
        result = _features(canonical, 2, w)
        require(ids is None and result["bits"] == [0, 1] and result["words_u32_hex"] == ["00000000", "3f800000"], "C_projection")
        require(report["fortran_order"] is False and w.state["counts"]["x_words"] == 256
                and w.state["counts"]["visibility_words"] == 128, "C_work")
        return {"projection": result, "input": report}
    def F(w):
        v = words(); v[64] = 0x80000000
        canonical, _, report = _npy(image(v, True), "x", 2, w)
        expected = b"".join(struct.pack("<I", x) for x in v)
        result = _features(canonical, 2, w)
        require(canonical == expected and report["fortran_order"] is True
                and result["words_u32_hex"] == ["80000000", "3f800000"]
                and result["bits"] == [0, 1], "F_exact_bytes")
        return {"projection": result, "input": report}
    def bad_mask(w):
        v = words(); v[64] = 0x3f000000
        return _npy(image(v), "x", 2, w)
    def bad_finite(w):
        v = words(); v[3] = 0x7fc00001
        return _npy(image(v), "x", 2, w)
    def duplicate(w):
        raw = npy_bytes(struct.pack("<qq", 1059, 1059), (2,), "<i8")
        return _npy(raw, "id", 2, w)
    def archive(w):
        sink = io.BytesIO()
        with zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("x.npy", image())
            z.writestr("id.npy", npy_bytes(struct.pack("<qq", 1059, 205), (2,), "<i8"))
            z.writestr("target.npy", b"not_a_valid_npy!" + b"x" * (640 - 16))
            z.writestr("label.npy", b"invalid_header!" + b"y" * (144 - 15))
        result = _archive(sink.getvalue(), 2, w)
        require(set(result) == {"x", "id"} and result["id"][1] == [1059, 205], "only_selected_payloads")
        require(w.state["counts"]["selected_members"] == 2 and w.state["counts"]["central_members"] == 4
                and w.state["counts"]["member_calls"] == 4, "archive_work")
        return {"ids": result["id"][1], "projection": _features(result["x"][0], 2, w),
                "target_label_payloads_are_invalid_NPY_but_not_decoded": True}
    tasks = (
        (None, C), (None, F),
        ("fixed_npy_dtype_shape", lambda w: _npy(image(descr="<f8"), "x", 2, w)),
        ("npy_fortran_bool", lambda w: _npy(image(order=1), "x", 2, w)),
        ("binary_visibility_word", bad_mask), ("finite_x_in_unit_interval", bad_finite),
        ("unique_original_ids", duplicate), (None, archive),
    )
    for i, (expected, action) in enumerate(tasks):
        if not one(i, expected, action):
            break
    for i in range(len(rows), len(NAMES)):
        rows.append({"name": NAMES[i], "status": "not_run"})
    passed = sum(row["status"] == "passed" for row in rows)
    return {"schema": "hepta.visibility-bit.byte-qualification.v1", "passed": passed == 8,
            "passed_cases": passed, "cases": rows, "actual_input_extraction": False,
            "scope": "synthetic selected-member byte/layout/domain paths only; fixed real input pins not exercised"}

if __name__ == "__main__":
    result = run_feature_qualification()
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))
    raise SystemExit(0 if result["passed"] else 1)
