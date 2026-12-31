"""Reproduce adjacent binary64 fixed points with actual HIA native exports.

An existing verified build is accepted by --build-directory. Supplying
--compiler-root also compiles into a fresh build directory. Only one frozen
first-layer channel is evaluated; this is not whole-model native execution.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from .hia_kernel import NativeAffineStep, compile_kernel, scalar_bits
from .model import Stem, affine_coefficients

ROOT = Path(__file__).resolve().parent
FROZEN = ("model.py", "owner.py", "task.py", "hia_kernel.py", "affine_step.hepta",
          "network_stability_check.py", "NETWORK_STABILITY_CHECK.json")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def describe(value):
    value = float(value)
    return dict(decimal=value, hex=value.hex(), uint64=str(scalar_bits(value)))


def run(build_directory, output, compiler_root=None):
    started = time.perf_counter()
    frozen_before = {name: digest(ROOT/name) for name in FROZEN}
    if compiler_root is not None:
        compile_kernel(compiler_root, build_directory)
    native = NativeAffineStep(build_directory)
    if native.receipt["source_sha256"] != frozen_before["affine_step.hepta"]:
        raise ValueError("native source differs from the frozen repository source")
    model = Stem.direct("smoke", backend="numpy")
    c, inputs = model.config, np.zeros(32)
    hidden = model.core["input_projection.weight"] @ inputs + model.core["input_projection.bias"]
    normalized = hidden/np.sqrt(np.mean(hidden*hidden)+c.rms_eps)
    drive = model.core["blocks.0.drive.weight"] @ normalized + model.core["blocks.0.drive.bias"]
    time_drive = model.core["blocks.0.time.weight"] @ normalized + model.core["blocks.0.time.bias"]
    full = affine_coefficients(drive, time_drive, c.dt_min, c.dt_max)
    coefficients = {name: np.asarray([full[name][0]], dtype=np.float64)
                    for name in ("db", "g", "rb", "da", "ra")}
    low, high, ready = .27755944233037777, .2775594423303778, .7112441666525984
    states = [(np.array([b]), np.array([ready])) for b in (low, high)]
    expected = [(scalar_bits(b), scalar_bits(ready)) for b in (low, high)]
    if np.nextafter(low, np.inf) != high:
        raise AssertionError("declared boundary values are not adjacent binary64 numbers")
    before, adapter_calls, trajectory = native.calls, 0, []
    for index in range(100):
        bits = []
        for branch in range(2):
            states[branch] = native.step(*states[branch], coefficients)
            adapter_calls += 1
            b, a = states[branch]
            bits.append((scalar_bits(b[0]), scalar_bits(a[0])))
        trajectory.append(dict(step=index+1,
            low_boundary=describe(states[0][0][0]), high_boundary=describe(states[1][0][0]),
            low_ready=describe(states[0][1][0]), high_ready=describe(states[1][1][0]),
            boundary_difference=describe(states[1][0][0]-states[0][0][0]), both_fixed=bits == expected))
    native_calls = native.calls-before
    if native_calls != 400 or native_calls != 2*adapter_calls:
        raise AssertionError("measured export count differs from executed scalar adapter calls")
    if frozen_before != {name: digest(ROOT/name) for name in FROZEN}:
        raise RuntimeError("frozen inputs changed during execution")
    library = Path(build_directory).resolve()/"affine_step.so"
    if digest(library) != native.receipt["build"]["artifact_sha256"]:
        raise RuntimeError("native binary changed during execution")
    fixed = all(row["both_fixed"] for row in trajectory)
    result = dict(schema="hepta.hcsn.native-f64-adjacent-fixed-points-replay.v1",
        construction="Stem.direct(smoke,numpy); zero-input first-layer channel-zero coefficients; actual HIA affine exports",
        scope="One frozen renewal channel; adjacent F64 states exclude strict implementation contraction, not the ideal-real theorem.",
        model_identity=model.identity, core_id=model.core_id, runtime_id=model.runtime,
        input=dict(numeric32=inputs.tolist(), elapsed=1.,
                   note="This channel uses input-conditioned dt; elapsed affects theta, which is not evaluated here."),
        coefficients={name: describe(value[0]) for name, value in coefficients.items()},
        boundary_low=describe(low), boundary_high=describe(high), ready=describe(ready),
        boundary_uint64_difference=scalar_bits(high)-scalar_bits(low), difference=describe(high-low),
        steps=100, trajectories=2, scalar_adapter_calls=adapter_calls,
        measured_native_export_calls=native_calls, both_trajectories_fixed_bitwise=fixed,
        source_sha256=dict(frozen_before, native_f64_witness_py=digest(__file__)),
        frozen_files_unchanged=True, native_build_directory=str(Path(build_directory).resolve()),
        native_binary_sha256=digest(library), native_build_receipt=native.receipt,
        python=platform.python_version(), numpy=np.__version__, machine=platform.machine(),
        trajectory=trajectory, elapsed_seconds=time.perf_counter()-started,
        claims=dict(actual_native_arithmetic=True, full_model_native=False, gpu_used=False,
                    training_performed=False, global_stability_proved=False))
    Path(output).write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps(dict(output=str(output), measured_native_export_calls=native_calls,
                          both_trajectories_fixed_bitwise=fixed, frozen_files_unchanged=True,
                          native_binary_sha256=result["native_binary_sha256"],
                          elapsed_seconds=result["elapsed_seconds"]), indent=2))
    if not fixed:
        raise SystemExit("Fixed-point witness did not reproduce; inspect saved trajectory.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-directory", type=Path, required=True)
    parser.add_argument("--compiler-root", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT/"NATIVE_F64_WITNESS.json")
    args = parser.parse_args()
    run(args.build_directory, args.output, args.compiler_root)
