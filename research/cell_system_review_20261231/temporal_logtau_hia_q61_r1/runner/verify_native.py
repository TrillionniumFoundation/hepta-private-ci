"""Finite native and exact-shadow qualification for the version-4 Q61 pair."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import platform
import random
import struct
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_kernel import F, H, LIMIT, MAX_TAU, U64, NativeKernel, packet, require, truncate

M = LIMIT


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def closed_shadow(drives, intervals, tau):
    """Independent full-product response; not the online response recurrence."""
    factors = [Fraction(tau, tau + dt) for dt in intervals]
    value = Fraction(0)
    response = Fraction(0)
    for index, drive in enumerate(drives):
        later = factors if index == 0 else factors[index:]
        weight = Fraction(1) if index == 0 else 1 - factors[index - 1]
        for factor in later:
            weight *= factor
        log_derivative = sum((1 - factor for factor in later), Fraction(0))
        if index:
            log_derivative -= factors[index - 1]
        value += drive * weight
        response += drive * weight * log_derivative
    return value, response


def read_pair(reply):
    return (int.from_bytes(reply[80:96], "little", signed=True),
            int.from_bytes(reply[96:112], "little", signed=True))


def numerical_panel(kernel, checks):
    rows = []
    states = [-M, -M + 1, -1, 0, 1, M - 1, M]
    taus = [1, 2, 4294967297, MAX_TAU]
    intervals = [1, 2, 4294967297, U64 - MAX_TAU, U64]
    for drive, prediction, tau in itertools.product([-H, -1, 0, 1, H], [-H, 0, H], [1, MAX_TAU]):
        reply = kernel.call(packet(0, 0, drive, prediction, tau, 0, False))
        require(read_pair(reply) == (drive * F, 0), "Fresh pair did not seed exactly")
        checks["seed"] += 1
    for old, old_h, drive, tau, dt in itertools.product(states, states, [-H, 0, H], taus, intervals):
        reply = kernel.call(packet(old, old_h - old, drive, 0, tau, dt, True))
        state, response = read_pair(reply)
        require(abs(state) <= M and abs(response) <= 2 * M and abs(state + response) <= M,
                "Joint interval was not preserved")
        checks["boundary_joint_closure"] += 1
    rng = random.Random(0xD05370101)
    for _ in range(1024):
        old, old_h = rng.randint(-M, M), rng.randint(-M, M)
        drive, prediction = rng.randint(-H, H), rng.randint(-H, H)
        tau, dt = rng.randint(1, MAX_TAU), rng.randint(1, U64)
        reply = kernel.call(packet(old, old_h - old, drive, prediction, tau, dt, True))
        state, response = read_pair(reply)
        require(abs(state) <= M and abs(response) <= 2 * M and abs(state + response) <= M,
                "Random joint interval was not preserved")
        checks["fixed_seed_abi_comparison"] += 1
    cases = {
        "zero": [0] * 24,
        "constant_positive": [H] * 24,
        "alternating": [H if i % 2 == 0 else -H for i in range(24)],
        "impulse": [H if i == 4 else 0 for i in range(24)],
        "staircase": [-H + (2 * H * i) // 23 for i in range(24)],
        "sub_q24": [0, 1, 0, -1] * 6,
        "irregular": [((i * 104729 + 13) ** 3 % (2 * H + 1)) - H for i in range(24)],
    }
    steps = [1, 2, 7, 65537, 4294967313]
    for name, drives in cases.items():
        for tau in [1, 7, 65537, MAX_TAU]:
            old = response = 0
            bound = credit_bound = Fraction(0)
            intervals_used = []
            largest_state_error = largest_response_error = Fraction(0)
            final = None
            for index, drive in enumerate(drives):
                dt = 0 if index == 0 else steps[(index - 1) % len(steps)]
                reply = kernel.call(packet(old, response, drive, 0, tau, dt, index > 0))
                state, response = read_pair(reply)
                if index:
                    intervals_used.append(dt)
                    factor = Fraction(tau, tau + dt)
                    credit_bound = factor * credit_bound + factor * (1 - factor) * bound + (factor + 1) / F
                    bound = factor * bound + Fraction(1, F)
                value, exact_response = closed_shadow(drives[:index + 1], intervals_used, tau)
                state_error = abs(Fraction(state, F) - value)
                response_error = abs(Fraction(response, F) - exact_response)
                require(state_error <= bound, "Trace exceeded its exact outward bound")
                require(response_error <= credit_bound, "Response exceeded its exact outward bound")
                require(bound <= Fraction(tau + 1, F), "Trace uniform bound failed")
                require(credit_bound <= Fraction(3 * tau + 1, F), "Response uniform bound failed")
                require(abs(state + response) <= M and abs(response) <= 2 * M, "Reachable joint bound failed")
                require(abs(exact_response) <= 2 * H, "Shadow response invariant failed")
                checks["closed_product_and_outward_bound_prefix"] += 1
                largest_state_error = max(largest_state_error, state_error)
                largest_response_error = max(largest_response_error, response_error)
                old = state
                final = {"state_q61": str(state), "response_q61": str(response),
                         "shadow_response_q24_words": rational(exact_response),
                         "response_bound_q24_words": rational(credit_bound)}
            rows.append({"history": name, "tau_micros": tau, "events": len(drives),
                         "max_trace_error_q24_words": rational(largest_state_error),
                         "max_response_error_q24_words": rational(largest_response_error), "final": final})
    plateau = []
    for tau in [1, 2]:
        state, response = read_pair(kernel.call(packet(0, 0, 0, 0, tau, 0, False)))
        reply = kernel.call(packet(state, response, 1, 0, tau, 1, True))
        state, response = read_pair(reply)
        value, shadow_response = closed_shadow([0, 1], [1], tau)
        plateau.append({"tau": tau, "projection_q24": truncate(state, F),
                        "response_q61": str(response), "shadow_logtau_response": rational(shadow_response)})
    require(plateau[0]["projection_q24"] == plateau[1]["projection_q24"] == 0,
            "The frozen quantization plateau changed")
    require(plateau[0]["shadow_logtau_response"]["numerator"] != "0", "Plateau example is trivial")
    checks["quantized_plateau_does_not_inherit_shadow_derivative"] += 1
    semantic_reply = kernel.call(packet(0, 0, 1, 0, MAX_TAU, 1, True))
    state, response = read_pair(semantic_reply)
    draft_direct_response = truncate(MAX_TAU * (0 - state), MAX_TAU + 1)
    require((state, response, draft_direct_response) == (1, -1, 0),
            "Version-3 and version-4 rounding distinction disappeared")
    checks["version_4_cascade_differs_from_uncompiled_v3_draft"] += 1
    return rows, plateau


def refusal_panel(kernel, checks):
    valid = packet(0, 0, 0, 0, 1, 1, True)
    mutations = [("empty", b""), ("short", valid[:-1]), ("long", valid + bytes(1))]
    for name, index, value in [
        ("old_wire_v2", 0, 2), ("uncompiled_wire_v3", 0, 3), ("previous_two", 1, 2),
        ("zero_tau", 2, 0), ("tau_above_max", 2, MAX_TAU + 1), ("zero_step", 3, 0),
        ("drive_high", 6, H + 1), ("drive_low", 6, (-H - 1) & U64),
        ("prediction_high", 7, H + 1), ("prediction_low", 7, (-H - 1) & U64),
    ]:
        words = list(struct.unpack("<10Q", valid)); words[index] = value
        mutations.append((name, struct.pack("<10Q", *words)))
    for name, old, response, dt, previous in [
        ("state_above", M + 1, 0, 1, True), ("state_below", -M - 1, 0, 1, True),
        ("response_above", 0, 2 * M + 1, 1, True), ("response_below", 0, -2 * M - 1, 1, True),
        ("joint_above", M, 1, 1, True), ("joint_below", -M, -1, 1, True),
        ("signed_min_response", 0, -(1 << 127), 1, True),
        ("first_nonzero_state", 1, 0, 0, False), ("first_nonzero_response", 0, 1, 0, False),
        ("first_nonzero_step", 0, 0, 1, False),
    ]:
        mutations.append((name, packet(old, response, 0, 0, 1, dt, previous)))
    for name, raw in mutations:
        kernel.call(raw, wanted=0xFFFFFFFF)
        checks["malformed_transactional_refusal"] += 1
    for capacity in [0, 151]:
        kernel.call(valid, capacity=capacity, wanted=0xFFFFFFFE)
        checks["short_output_transactional_refusal"] += 1
    # Validation has priority over output capacity, preserving the existing ABI rule.
    kernel.call(mutations[0][1], capacity=0, wanted=0xFFFFFFFF)
    checks["invalid_before_capacity"] += 1
    return [name for name, _ in mutations]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execution-id", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    record = {"schema": "hepta.research.temporal-logtau-q61.native.v1", "status": "running",
              "execution_id": args.execution_id, "scope": "version-4 finite numerical qualification",
              "new_independent_task_samples": 0, "model_calls": 0, "owner_adoptions": 0,
              "platform": {"system": platform.system(), "machine": platform.machine(),
                           "python": platform.python_version()}, "original_cell_cost_receipt": None,
              "original_owner_charged_ndu": None}
    checks = Counter()
    try:
        require(platform.system() == "Linux" and platform.machine().lower() in {"x86_64", "amd64"},
                "Linux x86-64 is required")
        build_raw = (args.build / "BUILD_RESULT.json").read_bytes()
        build = json.loads(build_raw)
        require(build["status"] == "passed" and build["kernel_functions"] == 14,
                "Exact admitted compiler output required")
        image = (args.build / build["image_file"]).read_bytes()
        require(sha(image) == build["image_sha256"], "Native image changed")
        record.update(build_result_sha256=sha(build_raw), image_sha256=sha(image),
                      kernel_source_sha256=build["kernel_source_sha256"])
        with (args.output / "NATIVE_CALLS.bin").open("xb") as ledger:
            kernel = NativeKernel(image, ledger, checks)
            rows, plateau = numerical_panel(kernel, checks)
            refusals = refusal_panel(kernel, checks)
            record.update(histories=rows, plateau=plateau, refusal_cases=refusals,
                          physical_scalar_calls=kernel.calls, native_ffi_wall_ns=kernel.elapsed_ns,
                          native_ffi_process_cpu_ns=kernel.cpu_ns, division_rounds=kernel.division_rounds)
        record["native_call_ledger_sha256"] = sha((args.output / "NATIVE_CALLS.bin").read_bytes())
        record["native_call_ledger_bytes"] = (args.output / "NATIVE_CALLS.bin").stat().st_size
        record["status"] = "passed"
    except Exception as error:
        record.update(status="failed", exception=repr(error), traceback=traceback.format_exc())
    record["checks"] = dict(sorted(checks.items()))
    record["elapsed_ns"] = time.perf_counter_ns() - started
    record["verification_driver_sha256"] = sha(Path(__file__).read_bytes())
    (args.output / "RESULT_NATIVE.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: record.get(key) for key in ("status", "physical_scalar_calls", "elapsed_ns", "exception")}))
    raise SystemExit(0 if record["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
