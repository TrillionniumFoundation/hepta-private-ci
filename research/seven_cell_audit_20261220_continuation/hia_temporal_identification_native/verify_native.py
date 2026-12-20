"""Frozen 38-call native qualification against an independently derived oracle."""

import argparse
import hashlib
import json
import struct
import sys
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType

REFERENCE_NAMES = {
    "wide_integer.py",
    "reference_identification.py",
    "fixture_cases.py",
    "verify_identification.py",
    "protocol.json",
    "CONTRACT_ZH.md",
    "README.md",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "reference-root", "reference-manifest", "build", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("source-pin", "reference-pin", "build-result-pin"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    if (
        output == source
        or output.is_relative_to(source)
        or output.is_relative_to(args.reference_root.resolve())
    ):
        raise ValueError("qualification output must be outside published source")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    report = dict(
        schema="hepta.temporal-identification.native-fixture.v1",
        status="FAIL",
        argv=sys.argv,
        utc_start=datetime.now(UTC).isoformat(),
        source_pin=args.source_pin,
        reference_pin=args.reference_pin,
        build_result_pin=args.build_result_pin,
        planned_native_calls=38,
    )
    helper_path = source / "source_capsule.py"
    manifest_bytes = args.manifest.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != args.source_pin:
        raise ValueError("external manifest pin before helper execution")
    helper_entry = json.loads(manifest_bytes)["files"]["source_capsule.py"]
    helper_bytes = helper_path.read_bytes()
    if (
        hashlib.sha256(helper_bytes).hexdigest() != helper_entry["sha256"]
        or len(helper_bytes) != helper_entry["bytes"]
    ):
        raise ValueError("helper source pin before execution")
    helper = ModuleType("wide_verify_capsule")
    helper.__file__ = str(helper_path)
    exec(compile(helper_bytes, str(helper_path), "exec"), helper.__dict__)
    capsule = reference = native = None

    def append(name, value):
        with (output / name).open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")

    try:
        helper.require(not sys.flags.optimize, "unoptimized qualification required")
        capsule = helper.read_capsule(source, args.manifest, args.source_pin)
        reference = helper.read_capsule(
            args.reference_root,
            args.reference_manifest,
            args.reference_pin,
            REFERENCE_NAMES,
        )
        helper.snapshot(capsule, output / "SOURCE_SNAPSHOT")
        helper.snapshot(reference, output / "REFERENCE_SNAPSHOT")
        (output / "SOURCE_MANIFEST.json").write_bytes(capsule["manifest_bytes"])
        (output / "REFERENCE_MANIFEST.json").write_bytes(reference["manifest_bytes"])
        build_result = args.build / "BUILD_RESULT.json"
        helper.require(
            helper.digest(build_result) == args.build_result_pin,
            "external build-result pin",
        )
        build_bytes = build_result.read_bytes()
        build = json.loads(build_bytes)
        helper.require(
            build["status"] == "PASS"
            and build["source_pin"] == args.source_pin
            and build["source_unchanged"] is True,
            "build belongs to exact source capsule",
        )
        builder = helper.load(capsule, "build.py", "wide_verify_build_contract")
        helper.require(
            build["compiler_revision"] == builder.REVISION
            and build["compiler_sha256"] == builder.COMPILER_SHA
            and build["driver_sha256"] == builder.DRIVER_SHA,
            "qualified compiler identity",
        )
        generator = helper.load(capsule, "generate_source.py", "wide_verify_generator")
        helper.require(
            build["generated_sha256"]
            == capsule["manifest"]["files"][generator.MODULE + ".hepta"]["sha256"],
            "native source identity",
        )
        helper.require(
            Path(build["library"]).name == build["library"], "build library filename"
        )
        (output / "BUILD_RESULT.json").write_bytes(build_bytes)
        factory = helper.load(reference, "fixture_cases.py", "wide_native_fixed_cases")
        oracle = helper.load(
            reference, "verify_identification.py", "wide_native_fraction_oracle"
        )
        runtime = helper.load(capsule, "native_runtime.py", "wide_native_runtime")
        protocol = json.loads(capsule["content"]["protocol.json"])
        reference_protocol = json.loads(reference["content"]["protocol.json"])
        valid, rejected = factory.valid_cases(), factory.rejection_cases()
        helper.require(
            [row[0] for row in valid] == reference_protocol["valid_cases"]
            and [row[0] for row in rejected] == reference_protocol["rejection_cases"],
            "fixed fixture identities",
        )
        helper.require(
            len(valid) == 15 and len(rejected) == 23, "closed fixture counts"
        )
        native = runtime.NativeWideLeastSquares(
            args.build / build["library"],
            build["library_sha256"],
            output / "NATIVE_TRACE.jsonl",
        )
        results = {}
        for name, rows, prior in valid:
            packed = b"".join(struct.pack("<iiiiHhh", *row) for row in rows)
            workspace = struct.pack("<QHhI", len(rows), *prior, 1)
            initial = b"\xa5" * 80
            actual = native.call(packed, workspace, initial, label=name)
            # The estimator has already returned; the oracle cannot supply its values.
            expected, details = oracle.observation_oracle(rows, prior)
            expected_status = 80 if expected is not None else 0
            expected_output = expected if expected is not None else initial
            passed = (
                actual["status"] == expected_status
                and actual["after"]["buffers_hex"][1] == expected_output.hex()
            )
            append(
                "VALID_CASES.jsonl",
                dict(
                    name=name,
                    observations=rows,
                    prior=prior,
                    call=actual["after"]["call"],
                    expected_status=expected_status,
                    expected_output_hex=expected_output.hex(),
                    oracle=details,
                    passed=passed,
                ),
            )
            helper.require(passed, "native/oracle mismatch: " + name)
            results[name] = details
        for name, packed, workspace, output_size in rejected:
            actual = native.call(packed, workspace, b"\xa5" * output_size, label=name)
            passed = (
                actual["status"] == 0xFFFFFFFF
                and actual["before"]["buffers_hex"] == actual["after"]["buffers_hex"]
            )
            append(
                "REJECTION_CASES.jsonl",
                dict(name=name, call=actual["after"]["call"], passed=passed),
            )
            helper.require(passed, "zero-write rejection: " + name)
        helper.require(
            native.calls == protocol["native_calls"] == 38, "actual native calls"
        )
        helper.require(
            results["mixed"] == results["mixed_reversed"],
            "exact summation order independence",
        )
        helper.require(
            results["max_D_512"]["D"] == str(1 << 81), "attained denominator bound"
        )
        helper.require(
            results["signed_cancellation_512"]["N_lambda"] == "0"
            and results["signed_cancellation_512"]["N_omega"] == "0",
            "canonical cancellation",
        )
        helper.require(
            helper.digest(build_result) == args.build_result_pin,
            "build receipt changed",
        )
        helper.require(
            helper.digest(args.build / build["library"]) == build["library_sha256"],
            "native library changed",
        )
        candidates = sum(item["status"] for item in results.values())
        holds = len(results) - candidates
        folded_rows = sum(
            len(rows) for name, rows, prior in valid if results[name]["status"]
        )
        helper.require(
            (candidates, holds, folded_rows) == (12, 3, 1042),
            "actual fold/decision counts",
        )
        report.update(
            status="PASS",
            source_publication=capsule["manifest"]["publication_commit"],
            reference_publication=reference["manifest"]["publication_commit"],
            library_sha256=build["library_sha256"],
            candidate_cases=candidates,
            hold_cases=holds,
            rejected_cases=len(rejected),
            candidate_folded_rows=folded_rows,
            max_D_bits=max(x["D_bits"] for x in results.values()),
            max_numerator_bits=max(
                max(x["N_lambda_magnitude_bits"], x["N_omega_magnitude_bits"])
                for x in results.values()
            ),
            formal_training_or_confirmation_samples=0,
            adoptions=0,
            limits=protocol["limits"],
        )
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if native is not None:
            native.close()
            report.update(native_calls=native.calls, native_elapsed_ns=native.native_ns)
        for name, item in (("native", capsule), ("reference", reference)):
            if item is not None:
                try:
                    helper.unchanged(item)
                    report[name + "_source_unchanged"] = True
                except BaseException:
                    report.update(status="FAIL", source_error=traceback.format_exc())
        report.update(
            wall_elapsed_ns=time.perf_counter_ns() - started,
            process_cpu_ns=time.process_time_ns() - cpu,
            utc_end=datetime.now(UTC).isoformat(),
            python=sys.version,
        )
        helper.save(output / "RESULT.json", report)
        print(json.dumps({key: report[key] for key in ("status", "wall_elapsed_ns")}))
    if report["status"] != "PASS":
        raise ValueError("qualification closure failed")


if __name__ == "__main__":
    main()
