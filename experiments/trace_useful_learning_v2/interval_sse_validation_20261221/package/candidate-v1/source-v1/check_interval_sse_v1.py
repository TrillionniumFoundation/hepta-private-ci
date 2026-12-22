#!/usr/bin/env python3
"""Check fresh interval endpoints against frozen exact SSE records, without a solve.

This is a qualification of a cheaper SSE enclosure path on the original four
Cells.  It does not repeat the prior moment arithmetic, select a new mask,
construct targets, evaluate a model, or grant permission to use a model.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import stat
import struct
import sys
import time
import traceback
from fractions import Fraction

if not __debug__:
    raise RuntimeError("optimized Python is outside this frozen checker profile")

CELLS = (4, 5, 6, 7)
MASKS = (0, 1, 2, 3)
SELECTED = {4: 3, 5: 3, 6: 2, 7: 3}
N = 2560
P = 23
FLOOR = 1.0e-8
FLOOR_BITS = struct.unpack("<Q", struct.pack("<d", FLOOR))[0]
MAX_FILE = 4 * 1024 * 1024
MAX_INTEGER_DIGITS = 12000
MAX_FRACTION_BITS = 32768
MAX_INPUT_FILES = 46
MAX_OUTPUT_FILES = 34
INTEGER = re.compile(r"-?(0|[1-9][0-9]*)\Z")
HEX256 = re.compile(r"[0-9a-f]{64}\Z")
EXPECTED_COUNTS = {
    "input_row_values": 245760,
    "input_coefficients": 368,
    "cells_started": 4,
    "cells_completed": 4,
    "faces_started": 16,
    "faces_completed": 16,
    "residual_rows_completed": 40960,
    "point_products": 942080,
    "square_products": 81920,
    "endpoint_adds": 1966080,
    "endpoint_subtracts": 81920,
    "next_down_calls": 2007040,
    "next_up_calls": 2007040,
    "fp_environment_reads": 10,
    "fp_probe_operations": 4,
    "output_bound_values": 32,
}


def reject_constant(text):
    raise ValueError("nonfinite JSON constant: " + text)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, parse_constant=reject_constant, object_pairs_hook=unique_object)


def relative(text):
    if not isinstance(text, str):
        raise ValueError("relative path must be a string")
    p = Path(text)
    if p.is_absolute() or not p.parts or any(v in (".", "..", "") for v in p.parts):
        raise ValueError("invalid relative input path")
    if str(p) != text:
        raise ValueError("noncanonical relative input path")
    return p


def exact_record(q):
    return {"numerator": str(q.numerator), "denominator": str(q.denominator)}


def finite_float_from_bits(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9a-f]{16}", text):
        raise ValueError("canonical binary64 hex word")
    value = struct.unpack("<d", int(text, 16).to_bytes(8, "little"))[0]
    if not math.isfinite(value):
        raise ValueError("nonfinite endpoint")
    return value


class Book:
    def __init__(self, output):
        self.output = output
        self.started_wall = time.monotonic()
        self.started_cpu = time.process_time()
        self.checks = []
        self.loaded = {}
        self.counts = {}
        self.stages = []
        self.faces = []
        self.cells = []

    def count(self, name, amount=1):
        self.counts[name] = self.counts.get(name, 0) + amount

    def check(self, name, ok, detail=None):
        if type(ok) is not bool:
            raise TypeError("check predicate must be a bool")
        item = {"name": name, "ok": ok}
        if detail is not None:
            item["detail"] = detail
        self.checks.append(item)
        return ok

    def require(self, name, ok, detail=None):
        if not self.check(name, ok, detail):
            raise ValueError(name)

    def read(self, path, post=False):
        path = Path(path)
        # Parents are part of the private frozen input/run directory contract.
        # Reject symlinks in the full existing path rather than following them.
        for parent in (path, *path.parents):
            if parent.is_symlink():
                raise ValueError("symlink in input path: " + str(parent))
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            first = os.fstat(fd)
            if not stat.S_ISREG(first.st_mode) or first.st_nlink != 1 or first.st_size > MAX_FILE:
                raise ValueError("bounded single-link regular file: " + str(path))
            with os.fdopen(fd, "rb", closefd=False) as f:
                raw = f.read(MAX_FILE + 1)
            last = os.fstat(fd)
        finally:
            os.close(fd)
        if len(raw) != first.st_size or (first.st_dev, first.st_ino, first.st_mtime_ns, first.st_size) != (
                last.st_dev, last.st_ino, last.st_mtime_ns, last.st_size):
            raise ValueError("input changed during read: " + str(path))
        digest = hashlib.sha256(raw).hexdigest()
        identity = {"path": str(path), "bytes": len(raw), "sha256": digest,
                    "mode": oct(stat.S_IMODE(first.st_mode))}
        if post:
            self.count("post_file_reads")
            self.count("post_bytes_read", len(raw))
            if self.loaded[str(path)] != identity:
                raise ValueError("post identity changed: " + str(path))
        else:
            self.count("file_reads")
            self.count("bytes_read", len(raw))
            old = self.loaded.setdefault(str(path), identity)
            if old != identity:
                raise ValueError("identity changed between reads: " + str(path))
        return raw

    def rational(self, record):
        if not isinstance(record, dict) or set(record) != {"numerator", "denominator"}:
            raise ValueError("exact rational record shape")
        values = []
        for key in ("numerator", "denominator"):
            text = record[key]
            if not isinstance(text, str) or len(text) > MAX_INTEGER_DIGITS or INTEGER.fullmatch(text) is None:
                raise ValueError("bounded canonical rational integer")
            value = int(text)
            if abs(value).bit_length() > MAX_FRACTION_BITS:
                raise ValueError("rational integer bit bound")
            values.append(value)
        if values[1] <= 0:
            raise ValueError("positive rational denominator")
        self.count("saved_rational_records_decoded")
        q = Fraction(*values)
        if q.numerator != values[0] or q.denominator != values[1]:
            raise ValueError("normalized saved rational record")
        return q

    def endpoint(self, value):
        if not math.isfinite(value):
            raise ValueError("finite endpoint before exact conversion")
        self.count("binary64_endpoints_converted")
        return Fraction.from_float(value)

    def write(self, relative_path, obj):
        raw = (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
        if len(raw) > MAX_FILE:
            raise ValueError("bounded checker output")
        path = self.output / relative(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        self.count("files_written")
        self.count("bytes_written", len(raw))

    def recheck(self):
        for name in tuple(self.loaded):
            self.read(Path(name), post=True)


def expected_input_paths():
    paths = {
        "reference/ORIGINAL_INPUT_CLOSURE.json", "reference/ORIGINAL_QR_SOURCE_FREEZE.json",
        "reference/ORIGINAL_QR_QUALIFICATION.json", "reference/ORIGINAL_EXACT_RESULT.json",
        "reference/ORIGINAL_NATIVE_CE_COMPARISON.json", "reference/ORIGINAL_NATIVE_CE_SUMMARY.json",
    }
    for cell in CELLS:
        paths.add(f"rows/cell_{cell}.f64le")
        paths.add(f"reference/exact/cell_{cell}/SELECTION.json")
        for mask in MASKS:
            paths.add(f"coefficients/cell_{cell}/mask_{mask}.f64le")
            paths.add(f"reference/exact/cell_{cell}/mask_{mask}.json")
    return paths


def read_bundle(root, expected_digest, b):
    b.require("manifest digest syntax", isinstance(expected_digest, str) and HEX256.fullmatch(expected_digest) is not None)
    raw = b.read(root / "INPUT_MANIFEST.json")
    b.require("frozen interval input manifest identity", hashlib.sha256(raw).hexdigest() == expected_digest)
    value = parse(raw)
    b.require("fixed input manifest schema", value.get("schema") == "p15-interval-input-closure-v1")
    b.require("fixed complete cell and face dimensions", value.get("cells") == list(CELLS)
              and value.get("masks") == list(MASKS) and value.get("rows_per_cell") == N
              and value.get("columns") == P and value.get("selected_masks") == [3, 3, 2, 3])
    members = value.get("files")
    b.require("bounded complete manifest member count", isinstance(members, list) and len(members) == MAX_INPUT_FILES)
    names = [str(relative(v["path"])) for v in members]
    b.require("exact required input member set", len(set(names)) == len(names) and set(names) == expected_input_paths())
    saved = {}
    for item in members:
        name = str(relative(item["path"]))
        raw = b.read(root / name)
        b.require("input pin " + name, len(raw) == item["bytes"]
                  and hashlib.sha256(raw).hexdigest() == item["sha256"]
                  and b.loaded[str(root / name)]["mode"] == item["mode"])
        saved[name] = raw
    prior = parse(saved["reference/ORIGINAL_EXACT_RESULT.json"])
    b.require("retained exact qualification really complete", prior.get("status") == "QUALIFIED_SAVED_MOMENT_SSE"
              and prior.get("coverage_gate_reached") is True and prior.get("post_identity_rechecks_completed") is True
              and isinstance(prior.get("checks"), list) and len(prior["checks"]) == 1082
              and all(c.get("ok") is True for c in prior["checks"]))
    b.require("prior exact sixteen-face coverage", prior["actual_counts_before_control_output"].get("face_qualifications_completed") == 16)
    b.require("prior exact four-cell coverage", prior["actual_counts_before_control_output"].get("cell_qualifications_completed") == 4)
    return saved


def read_native(root, b):
    expected = {"RESULT.json", "STAGES.json"}
    for cell in CELLS:
        for mask in MASKS:
            expected.add(f"cell_{cell}/mask_{mask}.json")
            expected.add(f"cell_{cell}/mask_{mask}.bounds.f64le")
    b.require("complete native output member count", len(expected) == MAX_OUTPUT_FILES)
    actual = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("symlink in native output")
        if path.is_file():
            actual.add(str(path.relative_to(root)))
        elif not path.is_dir():
            raise ValueError("special native output")
    b.require("complete exact native file roster", actual == expected)
    native = {name: b.read(root / name) for name in sorted(expected)}
    report = parse(native["RESULT.json"])
    b.require("complete native interval result", report.get("schema") == "p15-interval-sse-native-v1"
              and report.get("status") == "COMPLETE_INTERVAL_BOUNDS" and report.get("error") is None)
    for key, value in EXPECTED_COUNTS.items():
        b.require("native actual coverage " + key, type(report["counts"].get(key)) is int and report["counts"][key] == value)
    b.require("native zero crossing count bounded", type(report["counts"].get("zero_crossing_rows")) is int
              and 0 <= report["counts"]["zero_crossing_rows"] <= 40960)
    for name in ("model_calls", "solver_calls", "target_calls", "exact_oracle_calls"):
        b.require("native no " + name, report.get(name) == 0)
    observations = report["fp_observations"]
    expected_phases = ["start"] + [f"cell{c}.{phase}" for c in CELLS for phase in ("before", "after")] + ["end"]
    b.require("ten actual floating environment observations", isinstance(observations, list)
              and len(observations) == 10 and [v.get("phase") for v in observations] == expected_phases)
    envs = [v["environment"] for v in observations]
    b.require("floating endpoint observations agree", envs[0] == report["initial_fp_environment"]
              and envs[-1] == report["final_fp_environment"])
    controls = []
    for index, value in enumerate(envs):
        mx = int(value["mxcsr_hex"], 16)
        cw = int(value["x87_control_hex"], 16)
        b.require(f"native floating control profile {index}", mx & 0xffc0 == 0x1f80 and cw & 0x0c3f == 0x003f)
        controls.append((mx & 0xffc0, cw))
    b.require("native floating controls unchanged", all(v == controls[0] for v in controls))
    stages = parse(native["STAGES.json"])
    b.require("complete sixteen native stage identities", isinstance(stages, list) and len(stages) == 16
              and [(v.get("cell"), v.get("mask")) for v in stages] == [(c, m) for c in CELLS for m in MASKS])
    return native, report


def check_face(cell, mask, saved, native, b):
    start_wall = time.monotonic()
    start_cpu = time.process_time()
    prefix = f"cell_{cell}/mask_{mask}"
    theta_raw = saved[f"coefficients/{prefix}.f64le"]
    b.require("23 actual coefficients " + prefix, len(theta_raw) == P * 8)
    theta = struct.unpack("<" + "d" * P, theta_raw)
    bits = struct.unpack("<" + "Q" * P, theta_raw)
    b.count("saved_coefficients_decoded", len(theta))
    b.require("finite actual coefficients " + prefix, all(math.isfinite(x) for x in theta))
    prior = parse(saved[f"reference/exact/{prefix}.json"])
    meta = parse(native[prefix + ".json"])
    b.require("prior exact face identity " + prefix, prior["cell"] == cell and prior["mask"] == mask)
    b.require("actual coefficient pin agrees with exact record " + prefix,
              prior["actual_coefficient_sha256"] == hashlib.sha256(theta_raw).hexdigest())
    words = [f"{x:016x}" for x in bits]
    b.require("native read exactly frozen coefficient bits " + prefix, meta.get("coefficient_bits") == words)
    b.require("prior exact coefficient bits unchanged " + prefix, prior["actual_coefficient_bits"] == words)
    b.require("native face full input dimensions " + prefix, meta.get("schema") == "p15-interval-sse-face-v1"
              and meta.get("cell") == cell and meta.get("mask") == mask
              and meta.get("row_count") == N and meta.get("column_count") == P)
    b.require("actual active gain equality " + prefix,
              all(bits[j] == FLOOR_BITS for k, j in enumerate((6, 7)) if mask & (1 << k)))
    legal = all(theta[j] >= FLOOR for j in (6, 7))
    b.require("actual feasibility class unchanged " + prefix, type(prior["gain_feasible_exact"]) is bool
              and legal == prior["gain_feasible_exact"])
    raw = native[prefix + ".bounds.f64le"]
    b.require("two actual bound endpoints " + prefix, len(raw) == 16)
    values = struct.unpack("<dd", raw)
    bound_bits = struct.unpack("<QQ", raw)
    b.require("finite ordered nonnegative endpoints " + prefix,
              all(math.isfinite(x) for x in values) and 0 <= values[0] <= values[1])
    b.require("bound metadata equals saved bytes " + prefix,
              meta.get("sse_lower_bits") == f"{bound_bits[0]:016x}" and meta.get("sse_upper_bits") == f"{bound_bits[1]:016x}")
    lo = b.endpoint(values[0])
    hi = b.endpoint(values[1])
    sse = b.rational(prior["SSE_actual_exact"])
    enclosed = lo <= sse <= hi
    b.check("interval contains prior exact actual-theta SSE " + prefix, enclosed)
    b.count("endpoint_enclosures_checked")
    b.count("small_rational_subtracts", 3)
    detail = {
        "cell": cell, "mask": mask, "actual_coefficient_sha256": hashlib.sha256(theta_raw).hexdigest(),
        "gain_feasible": legal, "lower_bits": f"{bound_bits[0]:016x}", "upper_bits": f"{bound_bits[1]:016x}",
        "lower_exact": exact_record(lo), "upper_exact": exact_record(hi), "prior_SSE_exact": exact_record(sse),
        "encloses_prior_exact_SSE": enclosed, "interval_width_exact": exact_record(hi - lo),
        "lower_slack_exact": exact_record(sse - lo), "upper_slack_exact": exact_record(hi - sse),
        "same_theta_bytes_as_prior_QR_and_native_CE_input": True,
        "scope": "same fixed saved rows and coefficients; no optimization or CE call",
    }
    b.write(prefix + ".json", detail)
    b.faces.append({"cell": cell, "mask": mask, "enclosed": enclosed, "gain_feasible": legal})
    b.count("face_comparisons_completed")
    b.stages.append({"stage": prefix, "cpu_seconds": time.process_time() - start_cpu,
                     "wall_seconds": time.monotonic() - start_wall})
    return {"mask": mask, "lo": lo, "hi": hi, "sse": sse, "legal": legal,
            "sha256": hashlib.sha256(theta_raw).hexdigest()}


def execute(input_root, native_root, expected_digest, b):
    saved = read_bundle(input_root, expected_digest, b)
    native, report = read_native(native_root, b)
    for cell in CELLS:
        results = {mask: check_face(cell, mask, saved, native, b) for mask in MASKS}
        old = parse(saved[f"reference/exact/cell_{cell}/SELECTION.json"])
        selected = results[SELECTED[cell]]
        b.require(f"fixed previously selected mask cell {cell}", old["cell"] == cell and old["selected_mask"] == SELECTED[cell])
        b.require(f"fixed selected coefficient identity cell {cell}", old["selected_coefficient_sha256"] == selected["sha256"])
        b.require(f"fixed selected actual gains feasible cell {cell}", selected["legal"])
        old_lower = b.rational(old["old_unconstrained_lower"])
        strict = selected["hi"] < old_lower
        b.check(f"selected interval upper strictly below old exact lower cell {cell}", strict)
        b.count("selected_strict_bounds_checked")
        b.count("small_rational_subtracts")
        detail = {"cell": cell, "selected_mask": SELECTED[cell], "actual_coefficient_sha256": selected["sha256"],
                  "selected_interval_upper_exact": exact_record(selected["hi"]),
                  "old_unconstrained_lower_exact": exact_record(old_lower),
                  "strict_interval_margin_exact": exact_record(old_lower - selected["hi"]),
                  "strict_interval_bound": strict, "selection_repeated": False,
                  "CE_scope": "the already executed 96-forward qualification stays a separate unchanged-byte result"}
        b.write(f"cell_{cell}/SELECTED_BOUND.json", detail)
        b.cells.append({"cell": cell, "selected_mask": SELECTED[cell], "strict_interval_bound": strict})
        b.count("cell_comparisons_completed")
    b.require("all actual sixteen comparisons completed", b.counts.get("face_comparisons_completed") == 16
              and b.counts.get("endpoint_enclosures_checked") == 16)
    b.require("all actual four selected strict checks completed", b.counts.get("cell_comparisons_completed") == 4
              and b.counts.get("selected_strict_bounds_checked") == 4)
    b.require("all actual endpoint and theta coverage", b.counts.get("binary64_endpoints_converted") == 32
              and b.counts.get("saved_coefficients_decoded") == 368)
    return report


def main():
    if len(sys.argv) != 5:
        print("usage: check_interval_sse_v1.py INPUT_BUNDLE NATIVE_OUTPUT NEW_CHECKER_OUTPUT INPUT_MANIFEST_SHA256", file=sys.stderr)
        return 2
    input_root, native_root, output = map(Path, sys.argv[1:4])
    try:
        output.mkdir()
    except BaseException as exc:
        # No error report is written into a directory this invocation did not create.
        print("create-only refused; existing output unchanged: " + str(exc), file=sys.stderr)
        return 2
    b = Book(output)
    error = None
    native = None
    coverage = False
    post = False
    try:
        native = execute(input_root, native_root, sys.argv[4], b)
        coverage = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    try:
        b.recheck()
        post = True
    except BaseException as exc:
        if error is None:
            error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        b.check("post identity check completed", False)
    ok = coverage and post and error is None and all(v["ok"] for v in b.checks)
    result = {
        "schema": "p15-interval-sse-independent-check-v1",
        "status": "QUALIFIED_FIXED_SSE_INTERVALS" if ok else "FAILED_NOT_QUALIFIED",
        "structural_error": error, "coverage_gate_reached": coverage, "post_identity_rechecks_completed": post,
        "actual_counts_before_result": b.counts.copy(), "checks": b.checks, "faces": b.faces, "cells": b.cells,
        "stages": b.stages, "read_identities": b.loaded,
        "cpu_seconds_before_result": time.process_time() - b.started_cpu,
        "wall_seconds_before_result": time.monotonic() - b.started_wall,
        "ru_maxrss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "native_saved_counts": None if native is None else native["counts"],
        "new_solver_calls": 0, "new_model_calls": 0, "new_targets": 0,
        "new_exact_moment_evaluations": 0, "new_mask_selections": 0,
        "scope": "conservative SSE enclosure qualification only; prior exact QR/rank/residual proof and CE retained",
        "cost_scope": "includes input hashes, endpoint rational comparisons, and rereads; outer process cost also includes final serialization/sync",
    }
    try:
        b.write("RESULT.json", result)
    except BaseException as exc:
        print("cannot save checker result: " + str(exc), file=sys.stderr)
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
