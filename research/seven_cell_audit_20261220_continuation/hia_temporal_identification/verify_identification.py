"""Published-source-gated exact limb/reference fixture; no HIA or training."""

import argparse
import hashlib
import json
import struct
import sys
import time
import types
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

SOURCE_NAMES = {
    "wide_integer.py",
    "reference_identification.py",
    "fixture_cases.py",
    "verify_identification.py",
    "protocol.json",
    "CONTRACT_ZH.md",
    "README.md",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def limbs(value):
    """Oracle conversion only; the native-oriented reference never calls this."""
    return tuple((value >> (16 * i)) & 65535 for i in range(8))


def signed_limbs(value):
    return (value > 0) - (value < 0), limbs(abs(value))


def rounding_oracle(numerator, denominator, lower, upper):
    exact = Fraction(numerator, denominator) + Fraction(1, 2)
    return max(lower, min(upper, exact.numerator // exact.denominator))


def observation_oracle(rows, prior):
    """Derive in physical rational units, independently of limb arithmetic."""
    d, lam, omg = Fraction(0), Fraction(0), Fraction(0)
    for hx, hy, zx, zy, tick, ux, uy in rows:
        h = (Fraction(hx, 1 << 24), Fraction(hy, 1 << 24))
        z = (Fraction(zx, 1 << 24), Fraction(zy, 1 << 24))
        delta = Fraction(tick, 256)
        v = (Fraction(ux, 4096), Fraction(uy, 4096))
        residual = (z[0] - h[0] - delta * v[0], z[1] - h[1] - delta * v[1])
        d += delta * delta * (z[0] * z[0] + z[1] * z[1])
        lam -= delta * (z[0] * residual[0] + z[1] * residual[1])
        omg += delta * (-z[1] * residual[0] + z[0] * residual[1])
    scaled = (d * (1 << 64), lam * (1 << 72), omg * (1 << 72))
    if any(x.denominator != 1 for x in scaled):
        raise AssertionError("physical-grid statistics did not scale to integers")
    denominator, nl, no = (x.numerator for x in scaled)
    coefficients = (
        tuple(prior)
        if not d
        else (
            rounding_oracle(nl, denominator, 64, 512),
            rounding_oracle(no, denominator, -768, 768),
        )
    )
    encoded = struct.pack("<IIHhI", 1, int(bool(d)), *coefficients, len(rows))
    encoded += denominator.to_bytes(16, "little")
    for value in (nl, no):
        sign = (value > 0) - (value < 0)
        encoded += sign.to_bytes(8, "little", signed=True) + abs(value).to_bytes(
            16, "little"
        )
    return encoded if d else None, {
        "D": str(denominator),
        "N_lambda": str(nl),
        "N_omega": str(no),
        "D_bits": denominator.bit_length(),
        "N_lambda_magnitude_bits": abs(nl).bit_length(),
        "N_omega_magnitude_bits": abs(no).bit_length(),
        "coefficients": coefficients,
        "status": int(bool(d)),
    }


def exercise_valid(reference, cases, counters, append):
    results = {}
    for name, rows, prior in cases:
        source = bytearray(b"".join(struct.pack("<iiiiHhh", *row) for row in rows))
        header = bytearray(struct.pack("<QHhI", len(rows), *prior, 1))
        before_source, before_header = bytes(source), bytes(header)
        output = bytearray([165] * 80)
        expected, details = observation_oracle(rows, prior)
        expected_return = 80 if details["status"] else 0
        if expected is None:
            expected = bytes(output)
        returned = reference.apply_abi(source, output, header, counters)
        passed = returned == expected_return and bytes(output) == expected
        unchanged = bytes(source) == before_source and bytes(header) == before_header
        append(
            "VALID_CASES.jsonl",
            {
                "name": name,
                "observations": rows,
                "prior": prior,
                "source_hex": before_source.hex(),
                "workspace_hex": before_header.hex(),
                "output_initial_hex": bytes([165] * 80).hex(),
                "returned": returned,
                "expected_return": expected_return,
                "output_hex": output.hex(),
                "expected_hex": expected.hex(),
                "oracle": details,
                "input_bytes_unchanged": unchanged,
                "passed": passed,
            },
        )
        if not passed or not unchanged:
            raise AssertionError("exact observation fixture failed: " + name)
        results[name] = details
    if results["mixed"] != results["mixed_reversed"]:
        raise AssertionError("order-independent exact sufficient statistics differed")
    if results["max_D_512"]["D"] != str(1 << 81):
        raise AssertionError("maximum-denominator boundary was not attained")
    if (
        results["signed_cancellation_512"]["N_lambda"] != "0"
        or results["signed_cancellation_512"]["N_omega"] != "0"
    ):
        raise AssertionError("signed sufficient statistics did not cancel exactly")
    return results


def exercise_rejections(reference, cases, counters, append):
    for name, source, header, output_size in cases:
        source, header = bytearray(source), bytearray(header)
        output = bytearray([165] * output_size)
        before = (bytes(source), bytes(output), bytes(header))
        returned = reference.apply_abi(source, output, header, counters)
        unchanged = before == (bytes(source), bytes(output), bytes(header))
        append(
            "REJECTION_CASES.jsonl",
            {
                "name": name,
                "source_hex": before[0].hex(),
                "output_before_hex": before[1].hex(),
                "workspace_hex": before[2].hex(),
                "returned": returned,
                "all_bytes_unchanged": unchanged,
            },
        )
        if returned != 0xFFFFFFFF or not unchanged:
            raise AssertionError("zero-write rejection failed: " + name)


def exercise_ratios(wide, cases, counters, append):
    for name, numerator, denominator in cases:
        for lower, upper in ((64, 512), (-768, 768)):
            actual, trace = wide.rounded_clipped_ratio(
                signed_limbs(numerator), limbs(denominator), lower, upper, counters
            )
            expected = rounding_oracle(numerator, denominator, lower, upper)
            append(
                "RATIO_CASES.jsonl",
                {
                    "name": name,
                    "numerator": str(numerator),
                    "denominator": str(denominator),
                    "range": [lower, upper],
                    "actual": actual,
                    "expected": expected,
                    "comparison_trace": trace,
                },
            )
            if actual != expected or len(trace) > (9 if lower == 64 else 11):
                raise AssertionError("bounded wide quantization failed: " + name)


def exercise_wide(wide, counters, append):
    a, largest = (1 << 48) - 1, (1 << 128) - 1
    cases = [
        ("carry", lambda: wide.add(limbs(a), limbs(1), counters), limbs(a + 1), None),
        (
            "borrow",
            lambda: wide.subtract(limbs(a + 1), limbs(1), counters),
            limbs(a),
            None,
        ),
        (
            "multiply",
            lambda: wide.multiply_small(limbs((1 << 80) + 65535), 65536, counters),
            limbs(((1 << 80) + 65535) * 65536),
            None,
        ),
        (
            "multiply_combined_factor",
            lambda: wide.multiply_small(limbs((1 << 57) - 1), 1 << 25, counters),
            limbs(((1 << 57) - 1) * (1 << 25)),
            None,
        ),
        (
            "signed_cancel",
            lambda: wide.signed_add(signed_limbs(a), signed_limbs(-a), counters),
            signed_limbs(0),
            None,
        ),
        (
            "overflow_add",
            lambda: wide.add(limbs(largest), limbs(1), counters),
            None,
            OverflowError,
        ),
        (
            "overflow_shift",
            lambda: wide.shift_word(limbs(largest), counters),
            None,
            OverflowError,
        ),
        (
            "overflow_multiply",
            lambda: wide.multiply_small(limbs(1 << 127), 2, counters),
            None,
            OverflowError,
        ),
        ("negative_zero", lambda: wide.signed(-1, limbs(0)), None, ValueError),
    ]
    for name, operation, expected, exception in cases:
        actual, error = None, None
        try:
            actual = operation()
        except (ValueError, OverflowError) as caught:
            error = type(caught)
        passed = (
            (error is exception)
            if exception
            else (error is None and actual == expected)
        )
        append(
            "WIDE_PROBES.jsonl",
            {
                "name": name,
                "actual": actual,
                "expected": expected,
                "exception": error.__name__ if error else None,
                "passed": passed,
            },
        )
        if not passed:
            raise AssertionError("wide arithmetic probe failed: " + name)
    return [row[0] for row in cases]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    if output == source or output.is_relative_to(source):
        raise ValueError("results must be outside the published source directory")
    output.mkdir(parents=True, exist_ok=False)
    counters = {}
    started = datetime.now(UTC).isoformat()
    wall, cpu = time.perf_counter(), time.process_time()

    def save(name, value):
        with (output / name).open("x") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")

    def append(name, value):
        with (output / name).open("a") as stream:
            stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")

    try:
        if sys.flags.optimize:
            raise ValueError("qualification requires unoptimized Python execution")
        manifest_bytes = args.manifest.read_bytes()
        if hashlib.sha256(manifest_bytes).hexdigest() != args.source_pin:
            raise ValueError("external source-manifest pin differs")
        manifest = json.loads(manifest_bytes)
        commit = manifest["publication_commit"]
        if len(commit) != 40 or any(x not in "0123456789abcdef" for x in commit):
            raise ValueError("a verified published source commit is required")
        if set(manifest["files"]) != SOURCE_NAMES:
            raise ValueError("all seven fixed sources must be indexed")
        pinned_bytes = {name: (source / name).read_bytes() for name in SOURCE_NAMES}
        for name, entry in manifest["files"].items():
            if (
                hashlib.sha256(pinned_bytes[name]).hexdigest() != entry["sha256"]
                or len(pinned_bytes[name]) != entry["bytes"]
            ):
                raise ValueError("source bytes differ: " + name)
        protocol = json.loads(pinned_bytes["protocol.json"])
        snapshot = output / "SOURCE_SNAPSHOT"
        snapshot.mkdir()
        for name in sorted(SOURCE_NAMES):
            (snapshot / name).write_bytes(pinned_bytes[name])
        (output / "SOURCE_MANIFEST.json").write_bytes(manifest_bytes)
        save(
            "RUN_INPUT.json",
            {
                "source_pin": args.source_pin,
                "publication_commit": commit,
                "protocol_sha256": digest(source / "protocol.json"),
                "argv": sys.argv,
                "python": sys.version,
                "utc_start": started,
            },
        )
        modules = {}
        for name in ("wide_integer", "reference_identification", "fixture_cases"):
            if name in sys.modules:
                raise ValueError("reference modules must not be preloaded: " + name)
            path = source / (name + ".py")
            module = types.ModuleType(name)
            module.__file__ = str(path)
            sys.modules[name] = module
            # Only the externally verified source capsule executes; no pyc is read.
            verified_code = compile(pinned_bytes[name + ".py"], str(path), "exec")
            exec(verified_code, module.__dict__)  # noqa: S102
            if Path(module.__file__).resolve() != path:
                raise ValueError("loaded module origin differs")
            modules[name] = module
        wide, reference, factory = (
            modules[x]
            for x in ("wide_integer", "reference_identification", "fixture_cases")
        )
        valid, rejected, ratios = (
            factory.valid_cases(),
            factory.rejection_cases(),
            factory.ratio_cases(),
        )
        for key, values in (
            ("valid_cases", valid),
            ("rejection_cases", rejected),
            ("ratio_cases", ratios),
        ):
            if [row[0] for row in values] != protocol[key]:
                raise AssertionError("fixed fixture list differs: " + key)
        results = exercise_valid(reference, valid, counters, append)
        exercise_rejections(reference, rejected, counters, append)
        exercise_ratios(wide, ratios, counters, append)
        wide_names = exercise_wide(wide, counters, append)
        if wide_names != protocol["wide_arithmetic_probes"]:
            raise AssertionError("wide arithmetic probe list differs")
        for name, expected in protocol[
            "expected_selected_counters_if_completed"
        ].items():
            if counters.get(name, 0) != expected:
                raise AssertionError("measured operation count differs: " + name)
        for name, entry in manifest["files"].items():
            if digest(source / name) != entry["sha256"]:
                raise ValueError("source changed during qualification")
        outcome = {
            "status": "PASS",
            "source_pin": args.source_pin,
            "publication_commit": commit,
            "protocol_sha256": digest(source / "protocol.json"),
            "measured_reference_counters": counters,
            "valid_abi_cases": len(valid),
            "rejected_abi_cases": len(rejected),
            "ratio_probes": 2 * len(ratios),
            "wide_arithmetic_probes": len(wide_names),
            "hold_cases": sum(x["status"] == 0 for x in results.values()),
            "candidate_cases": sum(x["status"] == 1 for x in results.values()),
            "max_D_bits": max(x["D_bits"] for x in results.values()),
            "max_numerator_magnitude_bits": max(
                max(x["N_lambda_magnitude_bits"], x["N_omega_magnitude_bits"])
                for x in results.values()
            ),
            "hia_kernel_calls": 0,
            "optimizer_updates": 0,
            "adoptions": 0,
            "formal_training_or_confirmation_samples": 0,
            "teacher_rollouts": 0,
            "limits": protocol["limits"],
            "python": sys.version,
            "utc_start": started,
            "utc_end": datetime.now(UTC).isoformat(),
            "wall_seconds": time.perf_counter() - wall,
            "process_cpu_seconds": time.process_time() - cpu,
        }
        save("RESULT.json", outcome)
        inventory = {
            str(p.relative_to(output)): {"sha256": digest(p), "bytes": p.stat().st_size}
            for p in sorted(output.rglob("*"))
            if p.is_file()
        }
        save(
            "ARTIFACT_MANIFEST.json",
            {
                "files": inventory,
                "bytes_excluding_this_manifest": sum(
                    x["bytes"] for x in inventory.values()
                ),
            },
        )
        print(json.dumps(outcome, sort_keys=True))
    except Exception as error:
        save(
            "FAILURE.json",
            {
                "error": repr(error),
                "source_pin": args.source_pin,
                "measured_reference_counters": counters,
                "argv": sys.argv,
                "utc_start": started,
                "utc_end": datetime.now(UTC).isoformat(),
                "wall_seconds": time.perf_counter() - wall,
                "process_cpu_seconds": time.process_time() - cpu,
                "hia_kernel_calls": 0,
                "optimizer_updates": 0,
                "adoptions": 0,
                "formal_training_or_confirmation_samples": 0,
                "teacher_rollouts": 0,
                "automatic_restart": False,
            },
        )
        raise


if __name__ == "__main__":
    main()
