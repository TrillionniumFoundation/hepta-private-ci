"""Run the admitted native counterexample derived in STABILITY.md."""

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parent.parent
ADAPTER = REPOSITORY / "qualification/cell-hia-state-integration/hia_state.py"
sys.path.insert(0, str(ADAPTER.parent))
from hia_state import E, MAGIC, NativeKernel, Q


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(old, drive, activation, decay, result=None):
    header = (111, 222) if result is None else (result["raw_l1_norm"], int(result["projected"]))
    body = [0x1234567890ABCDEF] * len(old) if result is None else result["eligibility"]
    return struct.pack("<8Q", MAGIC, 1, len(old), decay, 0, 0, *header) + b"".join(
        struct.pack("<4q", e, d, a, value)
        for e, d, a, value in zip(old, drive, activation, body))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Evidence output already exists")
    adapter_digest = sha(ADAPTER.read_bytes())
    width, decay = 5, 3 * Q // 4
    old_a, old_b = [2 * Q, 0, 0, 0, 0], [2 * Q, Q // 64, 0, 0, 0]
    drive, activation = [5 * Q // 2, 0, 0, 0, 0], [Q, 0, 0, 0, 0]
    records = []
    with tempfile.TemporaryDirectory(prefix="hepta-cell-sensitivity-") as cache:
        kernel = NativeKernel(REPOSITORY, cache)
        for label, old in (("A", old_a), ("B", old_b)):
            result = kernel.transition(old, drive, activation, decay)
            before, after = frame(old, drive, activation, decay), frame(old, drive, activation, decay, result)
            assert sha(before) == result["input_frame_digest"]
            assert sha(after) == result["output_frame_digest"]
            assert sum(abs(value) for value in result["eligibility"]) <= E
            records.append({"label": label, "old": old, "drive": drive,
                            "activation": activation, "decay": decay, "result": result,
                            "input_frame_hex": before.hex(), "output_frame_hex": after.hex()})
        native_calls, kernel_identity = kernel.native_calls, kernel.identity
    before_distance = sum(abs(a-b) for a, b in zip(old_a, old_b))
    after_distance = sum(abs(a-b) for a, b in zip(
        records[0]["result"]["eligibility"], records[1]["result"]["eligibility"]))
    assert after_distance > before_distance
    ideal_gain, native_gain = Fraction(1536, 1027), Fraction(after_distance, before_distance)
    ideal_b = [Fraction(4096, 1027), Fraction(12, 1027), Fraction(0), Fraction(0), Fraction(0)]
    actual_b = [Fraction(value, Q) for value in records[1]["result"]["eligibility"]]
    error = sum(abs(a-b) for a, b in zip(actual_b, ideal_b))
    assert error <= Fraction(3 * width, Q)
    assert adapter_digest == sha(ADAPTER.read_bytes()), "Adapter changed during diagnostic"
    result = {"schema": "hepta.cell.radial-state-sensitivity.v1",
              "status": "PASS_NATIVE_NONCONTRACTION_COUNTEREXAMPLE",
              "observed_at_utc": datetime.now(timezone.utc).isoformat(),
              "driver_sha256": sha(Path(__file__).read_bytes()), "adapter_sha256": adapter_digest,
              "kernel_identity": kernel_identity, "native_calls": native_calls, "width": width,
              "input_l1_distance_integer": before_distance, "output_l1_distance_integer": after_distance,
              "native_distance_gain": float(native_gain),
              "native_gain_fraction": [native_gain.numerator, native_gain.denominator],
              "ideal_gain_fraction": [ideal_gain.numerator, ideal_gain.denominator],
              "quantization_l1_error_fraction": [error.numerator, error.denominator],
              "one_step_error_bound_fraction": [3 * width, Q], "records": records,
              "claims": {"bounded_native_state": True, "noncontraction_counterexample": True,
                         "unbounded_divergence": False, "policy_improvement": False,
                         "general_credit_validity": False, "RSI": False}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in (
        "status", "native_calls", "native_distance_gain", "input_l1_distance_integer",
        "output_l1_distance_integer")}))


if __name__ == "__main__":
    main()
