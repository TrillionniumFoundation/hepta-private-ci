"""Independent hardware/Fraction and renewal-flow checks for the HIA kernel."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import resource
import struct
import subprocess
import sys
import time

import numpy as np
from scipy.linalg import expm

from hia_kernel import NativeAffineStep, compile_kernel, scalar_bits


def qualify(compiler_root, output_directory):
    output = Path(output_directory).resolve()
    started = time.monotonic()
    build = compile_kernel(compiler_root, output)
    native = NativeAffineStep(output)
    rng = np.random.default_rng(20261230)
    checks = []

    # The independent oracle uses host IEEE-754 arithmetic, not the HIA source.
    operands = rng.uniform(-8, 8, size=(7, 4096))
    special = np.array([0., -0., np.nextafter(0., 1.), -np.nextafter(0., 1.),
                        np.finfo(float).tiny, -np.finfo(float).tiny,
                        np.nextafter(1., 0.), np.nextafter(1., 2.), 1., -1., 8., -8.])
    extra = np.empty((7, len(special) ** 2))
    for index, (left, right) in enumerate((x, y) for x in special for y in special):
        extra[:, index] = (left, left, right, -right, left, right, -left)
    operands = np.concatenate((operands, extra), axis=1)
    b, a, db, g, rb, da, ra = operands
    actual_b, actual_a = native.step(b, a, dict(db=db, g=g, rb=rb, da=da, ra=ra))
    reference_b = np.array([(float(d) * float(x) + float(f) * float(y)) + float(c)
                            for x, y, d, f, c in zip(b, a, db, g, rb)])
    reference_a = np.array([float(d) * float(x) + float(c) for x, d, c in zip(a, da, ra)])
    np.testing.assert_array_equal(actual_b.view(np.uint64), reference_b.view(np.uint64))
    np.testing.assert_array_equal(actual_a.view(np.uint64), reference_a.view(np.uint64))
    checks.append(dict(name="independent_hardware_bit_parity", cases=len(b), outputs=2*len(b), passed=True))

    # Exact rational products/sums are rounded independently after every stage.
    for index in range(512):
        f = lambda value: Fraction.from_float(float(value))
        first = float(f(db[index]) * f(b[index]))
        second = float(f(g[index]) * f(a[index]))
        summed = float(f(first) + f(second))
        expected_b = float(f(summed) + f(rb[index]))
        expected_a = float(f(float(f(da[index]) * f(a[index]))) + f(ra[index]))
        if scalar_bits(expected_b) != scalar_bits(actual_b[index]) or scalar_bits(expected_a) != scalar_bits(actual_a[index]):
            raise AssertionError("rational rounding oracle disagrees")
    checks.append(dict(name="independent_fraction_rounding", cases=512, outputs=1024, passed=True))

    # Independent augmented matrix exponentials produce actual renewal maps.
    # These maps are reused at changing durations; every output is compared.
    rows = []
    for _ in range(64):
        call, put, hazard = rng.uniform(0, 1, size=3)
        duration = float(np.exp(rng.uniform(np.log(1e-5), np.log(20))))
        generator = np.array([[-.75, .75*.25*hazard, .75*(3*call+9*put)/16],
                              [0., -(.5+hazard), .5], [0., 0., 0.]])
        matrix = expm(duration * generator)
        rows.append(dict(db=matrix[0, 0], g=matrix[0, 1], rb=matrix[0, 2],
                         da=matrix[1, 1], ra=matrix[1, 2]))
    b = rng.uniform(0, 1, size=32)
    a = rng.uniform(0, 1, size=32)
    b_ref, a_ref = b.copy(), a.copy()
    maximum_error = 0.
    for step in range(512):
        row = rows[step % len(rows)]
        q = {key: np.full(32, value) for key, value in row.items()}
        b, a = native.step(b, a, q)
        b_ref = (q["db"]*b_ref + q["g"]*a_ref) + q["rb"]
        a_ref = q["da"]*a_ref + q["ra"]
        np.testing.assert_array_equal(b.view(np.uint64), b_ref.view(np.uint64))
        np.testing.assert_array_equal(a.view(np.uint64), a_ref.view(np.uint64))
        if np.any((b < 0) | (b > 1)) or np.any((a < 0) | (a > 1)):
            raise AssertionError("renewal state range violated")
        maximum_error = max(maximum_error, float(abs(b-b_ref).max()), float(abs(a-a_ref).max()))
    checks.append(dict(name="matrix_exponential_renewal_trajectories", channels=32,
                       steps=512, native_outputs=32768, maximum_absolute_error=maximum_error, passed=True))

    # Validate all input arrays before any native call, so partial state is absent.
    good = dict(db=np.array([.8]), g=np.array([.1]), rb=np.array([.05]), da=np.array([.9]), ra=np.array([.05]))
    before = native.calls
    refused = 0
    for bad in ([np.nan], [np.inf], [9.], [1j], [], [0., 1.]):
        try:
            native.step(bad, [.5], good)
        except ValueError:
            refused += 1
        else:
            raise AssertionError("invalid host operand accepted")
    if native.calls != before:
        raise AssertionError("invalid inputs caused native execution")
    checks.append(dict(name="preexecution_host_input_rejections", cases=refused, passed=True))

    # Native entrypoints themselves abort on nonfinite operands; no Python gate.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    child = """import ctypes,resource,sys
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
library=ctypes.CDLL(sys.argv[1]); function=getattr(library,sys.argv[2])
values=[int(x) for x in sys.argv[3:]]
function.argtypes=[ctypes.c_uint64]*len(values); function.restype=ctypes.c_uint64
function(*values)
"""
    negative = []
    for name, count in (("renewal_boundary64", 5), ("renewal_ready64", 3)):
        for index in range(count):
            for value in (float("nan"), float("inf")):
                values = [scalar_bits(.5)] * count
                values[index] = scalar_bits(value)
                run = subprocess.run([sys.executable, "-c", child, str(output/"affine_step.so"), name,
                                      *map(str, values)], capture_output=True)
                if run.returncode != -6:
                    raise AssertionError((name, index, run.returncode))
                negative.append(dict(export=name, index=index, bits=str(values[index]), returncode=run.returncode))
    checks.append(dict(name="native_nonfinite_abort", cases=len(negative), passed=True))

    receipt = dict(schema="hepta.hcsn.triangular-affine-qualification.v1", checks=checks,
                   native_calls=native.calls, native_abort_controls=negative,
                   build=build, compiler_root=str(Path(compiler_root).resolve()),
                   platform=platform.platform(), python=sys.version,
                   numpy=np.__version__, test_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   elapsed_seconds=time.monotonic()-started,
                   all_checks_passed=all(row["passed"] for row in checks),
                   scope="software binary64 state arithmetic; host arrays and coefficients; no full-model or throughput claim")
    (output/"qualification.json").write_text(json.dumps(receipt, indent=2)+"\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--compiler-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = qualify(args.compiler_root, args.output)
    print(json.dumps({key:value for key,value in result.items() if key not in ("build","native_abort_controls")},indent=2))
