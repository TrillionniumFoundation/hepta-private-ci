#!/usr/bin/env python3
"""Exact nullspace proposals can drift after storage quantization.

Synthetic two-weight examples only. No checkpoint, native forward or HIA
artifact edit is claimed. Arithmetic and dtype conversion use Python struct.
"""
import argparse
import json
from pathlib import Path
import struct


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def f16(x):
    return struct.unpack("<e", struct.pack("<e", x))[0]


def bf16(x):
    bits = struct.unpack("<I", struct.pack("<f", x))[0]
    rounded = (bits + 0x7FFF + ((bits >> 16) & 1)) & 0xFFFF0000
    return struct.unpack("<f", struct.pack("<I", rounded))[0]


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    records = []
    parent = [1.0, -4.0]
    for dtype, quantize, amplitude in (
        ("F32", f32, 3 * 2.0 ** -24),
        ("F16", f16, 3 * 2.0 ** -12),
        ("BF16", bf16, 3 * 2.0 ** -9),
    ):
        delta = [amplitude, -amplitude]
        candidate = [quantize(w + d) for w, d in zip(parent, delta)]
        actual_delta = [w - b for w, b in zip(candidate, parent)]
        residual = sum(actual_delta)
        assert sum(delta) == 0.0 and residual != 0.0
        before = f32(f32(parent[0]) + f32(parent[1]))
        after = f32(f32(candidate[0]) + f32(candidate[1]))
        records.append({
            "dtype": dtype,
            "parent_weight": parent,
            "background_key": [1.0, 1.0],
            "ideal_delta": delta,
            "ideal_background_delta": sum(delta),
            "candidate_weight": candidate,
            "stored_delta": actual_delta,
            "background_delta_from_stored_bytes": residual,
            "reference_f32_forward_before": before,
            "reference_f32_forward_after": after,
            "reference_f32_forward_drift": after - before,
        })
    result = {"schema": "hepta.quantized-preservation-control.v1",
              "synthetic": True, "native_runtime_executed": False,
              "actual_checkpoint_loaded": False,
              "edit_artifact_published": False,
              "cases": records}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
