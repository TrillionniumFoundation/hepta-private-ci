"""Fixed IV-W native qualification; independent Fraction values are computed after f0."""

import argparse
import hashlib
import json
import os
import resource
import struct
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType

REFERENCE_NAMES = {
    "reference_iv.py",
    "fraction_oracle.py",
    "fixture_cases.py",
    "verify_reference.py",
    "freeze.py",
    "protocol.json",
    "CONTRACT_ZH.md",
    "README.md",
}


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def append(path, value):
    with Path(path).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def capsule_helper(source, manifest_path, external_pin):
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != external_pin:
        raise ValueError("external manifest pin before project helper execution")
    entry = json.loads(raw)["files"]["source_capsule.py"]
    path = source / "source_capsule.py"
    helper_bytes = path.read_bytes()
    if (
        hashlib.sha256(helper_bytes).hexdigest() != entry["sha256"]
        or len(helper_bytes) != entry["bytes"]
    ):
        raise ValueError("capsule helper bytes before execution")
    module = ModuleType("iv_verify_capsule")
    module.__file__ = str(path)
    exec(compile(helper_bytes, str(path), "exec"), module.__dict__)  # noqa: S102 -- exact helper bytes verified above
    return module


def check_special_cases(helper, results):
    first, reverse = results["mixed_exact_512"], results["mixed_exact_reversed_512"]
    helper.require(first == reverse, "exact summation order independence")
    extreme = results["max_det_negative_numerator_512"]
    helper.require(
        extreme["statistics"]["D"] == str(1 << 133)
        and extreme["statistics"]["N_lambda"] == str(-(18 << 137))
        and extreme["statistics"]["N_omega"] == str(1 << 138)
        and list(extreme["coefficients"]) == [64, 32],
        "attained wide-domain witness",
    )
    helper.require(
        results["unchanged_candidate"]["return_status"] == 240
        and list(results["unchanged_candidate"]["coefficients"]) == [64, 0],
        "same coefficients remain a numerical candidate, not adoption progress",
    )
    helper.require(
        results["exact_single_x"] == results["alternate_prior"],
        "prior is not an estimator regularizer",
    )
    for name in (
        "zero_instrument_hold",
        "cancellation_two_hold",
        "cancellation_512_hold",
    ):
        helper.require(
            results[name]["return_status"] == 0, "zero-information HOLD: " + name
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "reference-root", "reference-manifest", "build", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("source-pin", "reference-pin", "build-result-pin"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    if any(
        output == root or output.is_relative_to(root)
        for root in (source, args.reference_root.resolve(), args.build.resolve())
    ):
        raise ValueError("qualification output must be outside source/reference/build")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    report = {
        "schema": "hepta.temporal-iv.native-fixture.v1",
        "status": "FAIL",
        "argv": sys.argv,
        "source_pin": args.source_pin,
        "reference_pin": args.reference_pin,
        "build_result_pin": args.build_result_pin,
        "planned_native_calls": 58,
    }
    save(output / "LAUNCH.json", report)
    helper = capsule = reference = native = None
    failure, watches = None, []
    completed = {
        "candidate_cases": 0,
        "hold_cases": 0,
        "rejected_cases": 0,
        "valid_completed_input_rows": 0,
        "candidate_fold_rows": 0,
    }
    oracle_cost = {}
    try:
        if sys.flags.optimize:
            raise ValueError("unoptimized qualification required")
        helper = capsule_helper(source, args.manifest, args.source_pin)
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
        build_path = args.build / "BUILD_RESULT.json"
        build_raw = build_path.read_bytes()
        helper.require(
            hashlib.sha256(build_raw).hexdigest() == args.build_result_pin,
            "external build-result pin",
        )
        watches.append((build_path, args.build_result_pin, len(build_raw)))
        build = json.loads(build_raw)
        helper.require(
            build["schema"] == "hepta.temporal-iv.native-build.v1"
            and build["status"] == "PASS"
            and build["source_pin"] == args.source_pin
            and build["source_unchanged"] is True
            and build["compiler_sources_unchanged"] is True
            and build["publication_commit"]
            == capsule["manifest"]["publication_commit"],
            "build belongs to exact IV source closure",
        )
        build_manifest = args.build / "SOURCE_MANIFEST.json"
        helper.require(
            build_manifest.read_bytes() == capsule["manifest_bytes"],
            "actual build source manifest bytes",
        )
        watches.append(
            (build_manifest, args.source_pin, len(capsule["manifest_bytes"]))
        )
        compiler = helper.load(
            capsule, "compiler_gate.py", "iv_verify_compiler_contract"
        )
        generator = helper.load(capsule, "generate_source.py", "iv_verify_generator")
        helper.require(
            build["compiler_revision"] == compiler.REVISION
            and build["compiler_sha256"] == compiler.BOOTSTRAP_SHA
            and build["driver_sha256"] == compiler.DRIVER_SHA
            and build["emitter_sha256"] == generator.G_SHA,
            "qualified compiler and emitter identities",
        )
        helper.require(
            build["generated_sha256"]
            == capsule["manifest"]["files"][generator.MODULE + ".hepta"]["sha256"]
            and build["library"] == "lib" + generator.MODULE + ".so",
            "separate-instrument native source and library identity",
        )
        library = args.build / build["library"]
        library_raw = library.read_bytes()
        helper.require(
            hashlib.sha256(library_raw).hexdigest() == build["library_sha256"]
            and len(library_raw) == build["library_bytes"],
            "actual native library bytes before fixture construction",
        )
        watches.append((library, build["library_sha256"], build["library_bytes"]))
        (output / "BUILD_RESULT.json").write_bytes(build_raw)
        factory = helper.load(reference, "fixture_cases.py", "iv_native_fixed_cases")
        oracle = helper.load(
            reference, "fraction_oracle.py", "iv_native_fraction_oracle"
        )
        runtime = helper.load(capsule, "native_runtime.py", "iv_native_runtime")
        protocol = json.loads(capsule["content"]["protocol.json"])
        ref_protocol = json.loads(reference["content"]["protocol.json"])
        valid, rejected = factory.valid_cases(), factory.rejection_cases()
        helper.require(
            [row[0] for row in valid] == ref_protocol["valid_cases"]
            and [row[0] for row in rejected] == ref_protocol["rejection_cases"],
            "fixed reference fixture identities",
        )
        helper.require(
            len({row[0] for row in valid + rejected}) == 58
            and len(valid) == 24
            and len(rejected) == 34
            and sum(len(rows) for _, rows, _ in valid) == 3091,
            "closed fixture input counts",
        )
        helper.require(
            protocol["native_calls"] == 58
            and protocol["row_format"] == "<iiiiHhhhh"
            and runtime.OUTPUT_BYTES == protocol["output_bytes"] == 240,
            "frozen native IV-W protocol",
        )
        native = runtime.NativeInstrumentalVariables(
            library, build["library_sha256"], output / "NATIVE_TRACE.jsonl"
        )
        results = {}
        for name, rows, prior in valid:
            source_bytes = b"".join(struct.pack("<iiiiHhhhh", *row) for row in rows)
            workspace = struct.pack("<QHhI", len(rows), *prior, 1)
            initial = b"\xa5" * 240
            actual = native.call(source_bytes, workspace, initial, label=name)
            completed["valid_completed_input_rows"] += len(rows)
            if actual["status"] == 240:
                completed["candidate_cases"] += 1
                completed["candidate_fold_rows"] += len(rows)
            elif actual["status"] == 0:
                completed["hold_cases"] += 1
            # Only now calculate independent expectations; no oracle values feed f0.
            expected, details = oracle.observation_oracle(rows, prior, oracle_cost)
            expected_status = 240 if expected is not None else 0
            expected_output = initial if expected is None else expected
            passed = (
                actual["status"] == expected_status
                and actual["after"]["buffers_hex"][1] == expected_output.hex()
            )
            append(
                output / "VALID_CASES.jsonl",
                {
                    "name": name,
                    "observations": rows,
                    "prior": prior,
                    "call": actual["after"]["call"],
                    "expected_status": expected_status,
                    "expected_output_hex": expected_output.hex(),
                    "oracle": details,
                    "passed": passed,
                },
            )
            helper.require(passed, "native/Fraction mismatch: " + name)
            results[name] = details
        for name, source_bytes, workspace, output_size in rejected:
            actual = native.call(
                source_bytes, workspace, b"\xa5" * output_size, label=name
            )
            passed = (
                actual["status"] == 0xFFFFFFFF
                and actual["before"]["buffers_hex"] == actual["after"]["buffers_hex"]
            )
            completed["rejected_cases"] += int(actual["status"] == 0xFFFFFFFF)
            append(
                output / "REJECTION_CASES.jsonl",
                {"name": name, "call": actual["after"]["call"], "passed": passed},
            )
            helper.require(passed, "zero-write rejection: " + name)
        helper.require(
            native.calls == 58
            and completed
            == {
                "candidate_cases": 18,
                "hold_cases": 6,
                "rejected_cases": 34,
                "valid_completed_input_rows": 3091,
                "candidate_fold_rows": 2575,
            },
            "actual decisions/calls/completed-validation/fold counts",
        )
        check_special_cases(helper, results)
        transport_cost = native.cost()
        helper.require(
            transport_cost["attempted_calls"]
            == transport_cost["returned_calls"]
            == transport_cost["validated_abi_calls"]
            == 58
            and transport_cost["returned_statuses"]
            == {"candidate": 18, "hold": 6, "reject": 34, "other": 0}
            and transport_cost["validated_statuses"]
            == {"candidate": 18, "hold": 6, "reject": 34}
            and transport_cost["completed_input_rows"] == 3091
            and transport_cost["candidate_fold_rows"] == 2575,
            "actual transport return/status/ABI/row ledgers",
        )
        report.update(
            status="PASS",
            source_publication=capsule["manifest"]["publication_commit"],
            reference_publication=reference["manifest"]["publication_commit"],
            library_sha256=build["library_sha256"],
            max_D_bits=max(item["magnitude_bits"]["D"] for item in results.values()),
            max_numerator_bits=max(
                max(
                    item["magnitude_bits"]["N_lambda"],
                    item["magnitude_bits"]["N_omega"],
                )
                for item in results.values()
            ),
            formal_training_or_confirmation_samples=0,
            adoptions=0,
            limits=protocol["limits"],
        )
    except BaseException as exc:  # noqa: BLE001 -- retain all failures before re-raising
        failure = exc
        report["error"] = traceback.format_exc()
    finally:
        post_errors = []
        if native is not None:
            report.update(native_calls=native.calls, native_elapsed_ns=native.native_ns)
            report["native_cost"] = native.cost()
            try:
                native.close()
            except BaseException:  # noqa: BLE001 -- retain close failure and fail qualification
                post_errors.append(traceback.format_exc())
        for name, item in (("native", capsule), ("reference", reference)):
            if item is not None:
                try:
                    helper.unchanged(item)
                    report[name + "_source_unchanged"] = True
                except BaseException:  # noqa: BLE001 -- retain source closure failure
                    report[name + "_source_unchanged"] = False
                    post_errors.append(traceback.format_exc())
        for path, expected, size in watches:
            try:
                raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() != expected or len(raw) != size:
                    raise ValueError("build dependency changed: " + str(path))
            except BaseException:  # noqa: BLE001 -- retain every dependency postcheck
                post_errors.append(traceback.format_exc())
        if failure is not None or post_errors:
            report["status"] = "FAIL"
        report.update(
            postcheck_errors=post_errors,
            build_inputs_unchanged=len(watches) == 3 and not post_errors,
            completed=completed,
            fraction_oracle_cost=oracle_cost,
            wall_elapsed_ns=time.perf_counter_ns() - started,
            process_cpu_ns=time.process_time_ns() - cpu,
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            python=sys.version,
        )
        try:
            save(output / "RESULT.json", report)
        except BaseException as logging_error:
            if failure is not None:
                raise BaseExceptionGroup(
                    "qualification and retention failed", [failure, logging_error]
                ) from None
            raise
        print(json.dumps({key: report[key] for key in ("status", "wall_elapsed_ns")}))
    if failure is not None:
        raise failure
    if report["status"] != "PASS":
        raise ValueError("qualification source/build closure failed")


if __name__ == "__main__":
    main()
