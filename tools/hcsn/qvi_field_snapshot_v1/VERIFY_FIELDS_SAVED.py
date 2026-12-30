#!/usr/bin/env python3
"""Saved-only native field bit/header checks. Never evaluate exp or a model."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import pathlib
import struct
import sys

BEFORE_SHA = "dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28"
AFTER_SHA = "cd487fb910f2009c1354a077506d4f61406049715e2ac7e74da4cfed6fd68286"
PHYSICAL = ["mu", "sigma", "rate", "q", "reset", "tau", "low", "high", "relax", "length", "spacing"]
SCALARS = ["span_f64_hex", "dt_f64_hex", "k_f64_hex", "call_scale_f64_hex", "delta_f64_hex", "missing_f64_hex"]
MODEL_SHAS = {
    "5b796d072b9b80a4e317132f229344f880b45e9982a4f96290caa2df3f2098de",
    "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299",
    "0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26",
}
EXPECTED_CALLS = {"fresh_fields_constructor": 1, "from_model": 0, "model_instances": 0,
                  "model_forward": 0, "derivatives": 0, "training": 0, "sampling": 0, "provider": 0}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bits(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def small_read(path, cap):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular non-symlink saved file")
    with path.open("rb") as stream:
        raw = stream.read(cap + 1)
    if len(raw) > cap:
        raise ValueError("saved file exceeds fixed byte cap")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=pathlib.Path)
    parser.add_argument("--snapshot-bytes", required=True, type=int)
    parser.add_argument("--snapshot-sha256", required=True)
    parser.add_argument("--model-fixture", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    args = parser.parse_args()
    rows, failure = [], None

    def check(name, passed, receipt_only=False):
        rows.append({"name": name, "pass": bool(passed), "receipt_only": receipt_only})

    def require(name, passed, receipt_only=False):
        check(name, passed, receipt_only)
        if not passed:
            raise ValueError("gate failed: " + name)

    try:
        raw = small_read(args.snapshot, 16384)
        require("external_collection_pin", len(raw) == args.snapshot_bytes <= 16384
                and len(raw) > 0 and sha(raw) == args.snapshot_sha256)
        data = json.loads(raw)
        require("schema", data["schema"] == "hepta.qvi.native-frozen-fields.v1")
        require("declared_source_identity", data["native_forward_sha256"] == BEFORE_SHA
                and data["staged_native_sha256"] == AFTER_SHA, True)
        require("fresh_capture_origin", data["capture_status"] == "NEW_NATIVE_CONSTRUCTOR_INSTANCE_CAPTURED"
                and data["capture_origin"] == "fresh call of the pinned native PhaseFields::new; no previous run field recovery", True)
        require("ordered_layout", data["ordered_layout"] == {
            "physical": 11, "scalars": 6, "call": 40, "psi": 40, "waiting": 8})
        require("physical_keys", set(data["physical_f64_hex"]) == set(PHYSICAL))
        require("array_shapes", len(data["call_f64_hex"]) == 40
                and len(data["psi_f64_hex"]) == 40 and len(data["waiting_f64_hex"]) == 8)
        encoded = [data["physical_f64_hex"][name] for name in PHYSICAL]
        encoded += [data[name] for name in SCALARS]
        encoded += data["call_f64_hex"] + data["psi_f64_hex"] + data["waiting_f64_hex"]
        require("complete_105_bits", len(encoded) == 105 and len(data["ordered_f64_bits"]) == 105)
        values = [float.fromhex(text) for text in encoded]
        require("all_105_finite", all(math.isfinite(value) for value in values))
        for index, (value, text) in enumerate(zip(values, data["ordered_f64_bits"])):
            check("saved_bit_roundtrip/%03d" % index,
                  isinstance(text, str) and text == format(bits(value), "016x"))
        fixture = small_read(args.model_fixture, 1526)
        require("frozen_fixture_pin", sha(fixture) in MODEL_SHAS)
        require("frozen_fixture_shape", len(fixture) == 1526 and fixture[:8] == b"HCSNQ001")
        require("native_physical_header_bits", b"".join(struct.pack("<d", x) for x in values[:11]) == fixture[40:128])
        p = dict(zip(PHYSICAL, values[:11]))
        check("span_direct_native_subtraction", bits(values[11]) == bits(p["high"] - p["low"]))
        check("dt_direct_native_division", bits(values[12]) == bits(p["tau"] / 8.0))
        check("coefficient_signs", values[13] > 0 and values[14] > 0
              and 0 <= values[15] < 1 and values[16] > 0)
        check("observed_field_ranges", all(0 <= x <= 1 for x in values[17:]))
        check("no_prior_run_identity_claim", data["prior_native_run_field_identity_claimed"] is False)
        check("no_float_error_claim", data["floating_or_libm_error_certificate"] is None
              and data["external_source_build_and_collection_identity_required"] is True)
        check("source_level_call_receipt", data["source_level_call_receipt"] == EXPECTED_CALLS, True)
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)}
        check("stopped_with_failed_or_incomplete_evidence", False)
    failed = [row["name"] for row in rows if not row["pass"]]
    result = {
        "schema": "hepta.qvi.field-snapshot.saved-bits-audit.v1",
        "status": "SAVED_BITS_AND_HEADER_CONSISTENT_EXTERNAL_BUILD_JOIN_REQUIRED"
                  if not failed else "SAVED_FIELDS_FAILED_OR_INCOMPLETE",
        "checks": len(rows), "failed": len(failed), "failed_names": failed, "rows": rows,
        "receipt_only_checks": sum(row["receipt_only"] for row in rows),
        "failure": failure, "snapshot_bytes": args.snapshot_bytes,
        "snapshot_sha256": args.snapshot_sha256,
        "candidate_imports": 0, "native_constructor_or_forward_calls": 0,
        "exp_or_log_or_sqrt_calls": 0, "derivative_or_training_calls": 0,
        "source_build_runtime_provenance": "Root external source/build/normal collection join required",
        "prior_native_run_fields_proved_equal": False,
        "floating_or_libm_error_certificate": None,
        "whole_curve_bound_evaluated": False,
    }
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 65536:
        raise ValueError("saved field audit exceeds fixed 64 KiB cap")
    with args.output.open("xb") as stream:
        stream.write(raw)
    if args.output.read_bytes() != raw:
        raise OSError("saved audit output readback mismatch")
    print(json.dumps({"status": result["status"], "checks": len(rows), "failed": len(failed),
                      "report_bytes": len(raw), "report_sha256": sha(raw)}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
