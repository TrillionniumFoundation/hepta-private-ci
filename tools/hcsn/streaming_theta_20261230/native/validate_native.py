"""Compile explicit HIA source and compare actual native calls with exact integers.

The compiler checkout is an explicit argument. This experiment neither installs
an HIA worker nor changes any earlier workload or required verification claim.
"""

import argparse
import ctypes
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import random
import subprocess
import sys

from build_source import MAX_STATE, SCALE, source

COMPILER_COMMIT = "62649f3b05e84ef1309837de52958ca6df8fb923"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compiler_identity(compiler):
    head = subprocess.check_output(
        ["git", "-C", str(compiler), "rev-parse", "HEAD"], text=True).strip()
    status = subprocess.check_output(
        ["git", "-C", str(compiler), "status", "--porcelain"], text=True)
    if head != COMPILER_COMMIT or status:
        raise ValueError("the pinned clean compiler checkout is required")
    return {"commit": head, "clean": True}


def run(compiler, output):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("this native experiment requires Linux x86-64")
    compiler = compiler.resolve()
    output.mkdir(parents=True, exist_ok=False)
    compiler_before = compiler_identity(compiler)
    sys.path.insert(0, str(compiler))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_core_api import build_profiles
    from hepta.hia_program_native import build_program_machine

    compiler_modules = {}
    for name in ("hepta", "hepta.hia_agent_assembly", "hepta.hia_core_api", "hepta.hia_program_native"):
        imported = Path(sys.modules[name].__file__).resolve()
        if not imported.is_relative_to(compiler):
            raise ValueError("imported compiler module is outside the pinned checkout")
        compiler_modules[name] = {"path": str(imported.relative_to(compiler)), "sha256": digest(imported)}

    path = Path(__file__).with_name("theta_mode_q48.hepta")
    root = Path(__file__).resolve().parents[4]
    reference_path = root / "tools/hcsn/theta_memory_20261229/memory.py"
    source_paths = [Path(__file__), path.with_name("build_source.py"), path, reference_path]
    source_hashes = {str(p.relative_to(root)): digest(p) for p in source_paths}
    if path.read_text() != source():
        raise ValueError("HIA source differs from its reviewed generator")
    profile = build_profiles()["native"]
    (output / "backend.json").write_text(json.dumps(profile, indent=2) + "\n")
    program = assemble_program(path.read_bytes())
    image = output / "theta_mode.so"
    receipt = build_program_machine(program.as_dict(), image, kind="shared", linker="cc")
    (output / "build.json").write_text(json.dumps(receipt, indent=2) + "\n")
    library = ctypes.CDLL(str(image.resolve()))
    native = library.theta_mode
    native.argtypes = [ctypes.c_uint64] * 4
    native.restype = ctypes.c_uint64
    calls = 0

    def checked(q, decay, drive, gain):
        nonlocal calls
        expected = (q * decay + drive * gain) // SCALE
        if expected > MAX_STATE:
            raise ValueError("reference result outside the declared state domain")
        actual = int(native(q, decay, drive, gain))
        calls += 1
        if actual != expected:
            raise AssertionError((q, decay, drive, gain, expected, actual))
        return actual

    rng = random.Random(20261230)
    boundaries = (0, 1, (1 << 24) - 1, 1 << 24, SCALE - 1, SCALE)
    boundary_count = 0
    for q in (*boundaries, MAX_STATE - SCALE, MAX_STATE - 1, MAX_STATE):
        for decay in boundaries:
            for drive in boundaries:
                for gain in boundaries:
                    if (q * decay + drive * gain) // SCALE <= MAX_STATE:
                        checked(q, decay, drive, gain)
                        boundary_count += 1
    for _ in range(20000):
        q, decay = rng.randrange(MAX_STATE - SCALE + 1), rng.randrange(SCALE + 1)
        drive, gain = rng.randrange(SCALE + 1), rng.randrange(SCALE + 1)
        checked(q, decay, drive, gain)

    # A direct process probe verifies traps without exposing the parent to abort.
    invalid = ((MAX_STATE + 1, 0, 0, 0), (0, SCALE + 1, 0, 0),
               (0, 0, SCALE + 1, 0), (0, 0, 0, SCALE + 1),
               (MAX_STATE, SCALE, SCALE, SCALE))
    trap_results = []
    for row in invalid:
        probe = subprocess.run([sys.executable, "-c",
            "import ctypes,resource,sys; resource.setrlimit(resource.RLIMIT_CORE,(0,0)); "
            "f=ctypes.CDLL(sys.argv[1]).theta_mode; f.argtypes=[ctypes.c_uint64]*4; "
            "f.restype=ctypes.c_uint64; f(*map(int,sys.argv[2:]))",
            str(image.resolve()), *map(str, row)], capture_output=True, timeout=10)
        if probe.returncode != -6:
            raise AssertionError(("expected SIGABRT", row, probe.returncode))
        trap_results.append({"inputs": list(row), "returncode": probe.returncode})

    # Compare the actual theta bank, with rates spanning many orders of magnitude.
    spec = importlib.util.spec_from_file_location("native_theta_bank", reference_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    bank = module.from_tolerance(1e-5)
    sequence_rows = []
    for duration in (.0001, .125, 1.0):
        q_float = bank.initial(.375)
        q_word = [round(float(q) * SCALE) for q in q_float]
        mode_bound = [0.5 / SCALE] * bank.size
        max_error = 0.0
        max_bound = 0.0
        max_slack = 0.0
        for index in range(512):
            drive = rng.random()
            drive_word = round(drive * SCALE)
            before = q_float.copy()
            q_float = bank.step(q_float, duration, drive=drive)
            for j, rate in enumerate(bank.rates):
                a = math.exp(-float(rate) * duration)
                g = -math.expm1(-float(rate) * duration) / float(rate)
                aq, gq = round(a * SCALE), round(g * SCALE)
                q_word[j] = checked(q_word[j], aq, drive_word, gq)
                # Conditional real-arithmetic error propagated with actual
                # coefficient/input quantization; IEEE comparison gets slack.
                mode_bound[j] = (aq / SCALE * mode_bound[j]
                    + abs(aq / SCALE - a) * abs(float(before[j]))
                    + gq / SCALE * abs(drive_word / SCALE - drive)
                    + abs(gq / SCALE - g) * abs(drive) + 1 / SCALE)
            actual_output = sum(float(w) * q / SCALE for w, q in zip(bank.weights, q_word))
            expected_output = float(bank.output(q_float))
            error = abs(actual_output - expected_output)
            bound = sum(float(w) * b for w, b in zip(bank.weights, mode_bound))
            slack = 128 * sys.float_info.epsilon * (index + 1) * max(1, abs(expected_output))
            if error > bound + slack:
                raise AssertionError(("floating comparison outside diagnostic envelope", error, bound, slack))
            max_error, max_bound = max(max_error, error), max(max_bound, bound)
            max_slack = max(max_slack, slack)
        sequence_rows.append({"dt": duration, "steps": 512,
            "max_output_absolute_error_vs_f64": max_error,
            "max_quantization_envelope_diagnostic": max_bound,
            "max_empirical_f64_comparison_slack": max_slack,
            "final_state_max": max(q_word) / SCALE})
    compiler_after = compiler_identity(compiler)
    if source_hashes != {str(p.relative_to(root)): digest(p) for p in source_paths}:
        raise ValueError("experiment sources changed during execution")
    result = {"schema": "hepta.theta-mode-q48.native-experiment.v1",
        "compiler_commit": compiler_after["commit"],
        "compiler_before": compiler_before, "compiler_after": compiler_after,
        "compiler_modules": compiler_modules, "sources_sha256": source_hashes,
        "source_bytes_unchanged": True,
        "source_sha256": digest(path), "image_sha256": digest(image),
        "python": platform.python_version(), "platform": platform.platform(),
        "image_bytes": image.stat().st_size,
        "static_operations": len(program.as_dict()["functions"][0]["blocks"][0]["ops"]),
        "boundary_cases": boundary_count, "random_integer_cases": 20000,
        "valid_native_calls": calls, "native_guard_processes": trap_results,
        "theta_bank_modes": bank.size, "sequences": sequence_rows,
        "scope": "positive raw-memory scalar Q48 step; host coefficients, loops and readout",
        "accepted_domain": "q <= 2^60; decay,drive,gain <= 2^48; floor((q*decay+drive*gain)/2^48) <= 2^60; all inputs u64",
        "floating_comparison": "F64 diagnostics, not a proved IEEE or ideal-ODE error bound",
        "compiler_hosted_python": True, "direct_machine_code": True,
        "whole_bank_native": False, "native_refinement_proved": False,
        "runtime_installed": False, "rsi_efficacy_tested": False}
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.compiler, args.output), indent=2))
