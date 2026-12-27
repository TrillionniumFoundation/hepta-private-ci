#!/usr/bin/env python3
"""Run the exact retained HIA shared library; there is no numerical fallback."""

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import random
import sys

if __package__:
    from .renewal_reference import (
        SCALE, build_documents, quantize_coefficients, renewal_coefficients, step_q30,
    )
else:
    from renewal_reference import (
        SCALE, build_documents, quantize_coefficients, renewal_coefficients, step_q30,
    )


EXPECTED_NATIVE_SHA256 = "0b56a2672b3a5a919820c863baeb8d9193416ab4a68b9951c127c56740ce1999"


class NativeRenewalQ30:
    """A two-state cell adapter; the coefficient calculation remains host FP64."""

    def __init__(self, library_path):
        self.library_path = Path(library_path).resolve(strict=True)
        self.sha256 = hashlib.sha256(self.library_path.read_bytes()).hexdigest()
        if self.sha256 != EXPECTED_NATIVE_SHA256:
            raise ValueError("shared library does not match the retained build receipt")
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise RuntimeError("this retained artifact requires Linux x86-64")
        self.library = ctypes.CDLL(str(self.library_path))
        self.library.boundary_step_q30.argtypes = [ctypes.c_uint64] * 5
        self.library.boundary_step_q30.restype = ctypes.c_uint64
        self.library.ready_step_q30.argtypes = [ctypes.c_uint64] * 3
        self.library.ready_step_q30.restype = ctypes.c_uint64

    def step_coefficients(self, b, a, coefficients):
        """Compute BOTH new states from the old states, in the native library."""
        db, g, rb, da, ra = coefficients
        if not all(type(x) is int and 0 <= x <= SCALE for x in (b, a, db, g, rb, da, ra)):
            raise ValueError("Q30 input outside the declared unit interval")
        if db + g + rb > SCALE or da + ra > SCALE:
            raise ValueError("affine coefficients exceed the substochastic row bounds")
        b_next = self.library.boundary_step_q30(b, a, db, g, rb)
        a_next = self.library.ready_step_q30(a, da, ra)
        return b_next, a_next

    def step(self, b, a, c, p, f, dt):
        coefficients = quantize_coefficients(renewal_coefficients(c, p, f, dt))
        return self.step_coefficients(b, a, coefficients)


def validate(library_path):
    native = NativeRenewalQ30(library_path)
    documents = build_documents(Path(__file__).with_name("renewal_q30.hiaasm"))
    returned_count = 0
    for case in documents["workload.json"]["cases"]:
        if case["expected"]["status"] == "trapped":
            continue  # HIA's isolated child evaluator observes the actual aborts.
        answer = getattr(native.library, case["function"])(*case["arguments"])
        if [answer] != case["expected"]["values"]:
            raise AssertionError("native scalar result differs from the integer oracle")
        returned_count += 1

    rng = random.Random(27122026)
    b, a = SCALE // 3, 2 * SCALE // 3
    br, ar = b / SCALE, a / SCALE
    worst_error = 0.0
    error_bound = 0.0
    observations = []
    for index in range(256):
        physical = tuple(rng.random() for _ in range(3)) + (0.05 + 0.95 * rng.random(),)
        coefficients = renewal_coefficients(*physical)
        q = quantize_coefficients(coefficients)
        expected = step_q30(b, a, q)
        b, a = native.step_coefficients(b, a, q)
        if (b, a) != expected:
            raise AssertionError("native feedback differs from exact integer arithmetic")
        db, g, rb, da, ra = coefficients
        old_br, old_ar = br, ar
        br, ar = db * old_br + g * old_ar + rb, da * old_ar + ra
        contraction = max(db + g, da)
        error_bound = contraction * error_bound + 3.5 / SCALE
        error = max(abs(b / SCALE - br), abs(a / SCALE - ar))
        if error > error_bound + 1e-14:
            raise AssertionError("native feedback exceeds the conservative FP64 error bound")
        worst_error = max(worst_error, error)
        observations.append({"step": index + 1, "physical_c_p_f_dt": physical,
                             "next_native_q30": [b, a], "next_reference_fp64": [br, ar],
                             "max_abs_error": error, "error_bound": error_bound})
    return {"schema": "hcsn.direct-programmed.hia-native-feedback.v1",
            "native_sha256": native.sha256, "library_bytes": native.library_path.stat().st_size,
            "host": {"system": platform.system(), "machine": platform.machine(),
                     "python": sys.version.split()[0]}, "scalar_return_cases": returned_count,
            "native_feedback_steps": len(observations), "integer_oracle_exact": True,
            "max_abs_error_vs_host_fp64": worst_error, "error_bound_final": error_bound,
            "coefficient_compute": "host FP64 math.exp/math.expm1; floor to Q30",
            "state_compute": "actual HIA-produced shared ELF via SysV AMD64 ctypes",
            "native_fp64_claim": False, "whole_foundation_model_claim": False,
            "trap_cases": "not run in this Python process; see isolated hia_evaluate receipt",
            "observations": observations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = validate(args.library)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "observations"}, indent=2))


if __name__ == "__main__":
    main()
