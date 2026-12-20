"""One complete replay of fixed old observations; no data or model generation."""

import argparse
import datetime
import hashlib
import json
import os
import resource
import sys
import time
import traceback
from pathlib import Path
from types import ModuleType

FILES = {
    "migration_io.py",
    "study_inputs.py",
    "stored_candidate.py",
    "native_dependency.py",
    "run.py",
    "protocol.json",
    "README.md",
    "CONTRACT_ZH.md",
}
MODULES = ("migration_io", "stored_candidate", "study_inputs", "native_dependency")


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bootstrap(source, manifest_path, pin):
    raw = manifest_path.read_bytes()
    if digest(raw) != pin:
        raise ValueError("external migration source manifest pin")
    manifest = json.loads(raw)
    if (
        manifest["schema"] != "hepta.native-iv-migration.source.v1"
        or set(manifest["files"]) != FILES
        or type(manifest["publication_commit"]) is not str
        or len(manifest["publication_commit"]) != 40
    ):
        raise ValueError("published eight-file migration source closure")
    verified = {}
    for name, item in manifest["files"].items():
        data = (source / name).read_bytes()
        if len(data) != item["bytes"] or digest(data) != item["sha256"]:
            raise ValueError("source bytes before helper execution: " + name)
        verified[name] = data
    namespace = "_hepta_native_iv_migration_" + pin
    if any(
        name == namespace or name.startswith(namespace + ".") for name in sys.modules
    ):
        raise ValueError("fresh exact-byte project package required")
    package = ModuleType(namespace)
    package.__path__ = []
    sys.modules[namespace] = package
    modules = {}
    for stem in MODULES:
        name = namespace + "." + stem
        module = ModuleType(name)
        module.__package__, module.__file__ = namespace, str(source / (stem + ".py"))
        sys.modules[name] = module
        exec(compile(verified[stem + ".py"], module.__file__, "exec"), module.__dict__)  # noqa: S102 -- complete capsule bytes verified before first helper.
        modules[stem] = module
    return manifest, verified, namespace, modules


def origins(namespace, source, verified, native_root, runtime_pin):
    expected = {
        namespace + "." + stem: (
            source / (stem + ".py"),
            digest(verified[stem + ".py"]),
        )
        for stem in MODULES
    }
    expected[namespace + ".qualified_native_transport"] = (
        native_root / "native_runtime.py",
        runtime_pin,
    )
    rows = {}
    for name, module in list(sys.modules.items()):
        if not name.startswith(namespace + "."):
            continue
        if name not in expected:
            raise ValueError("unexpected project module: " + name)
        path, pin = expected[name]
        if (
            Path(module.__file__).resolve() != path.resolve()
            or digest(path.read_bytes()) != pin
        ):
            raise ValueError("actual project import origin changed: " + name)
        rows[name] = {"path": str(path), "sha256": pin}
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "manifest",
        "study-root",
        "native-source-root",
        "native-manifest",
        "build",
        "qualification-root",
        "output",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    args = parser.parse_args()
    source, output = Path(__file__).resolve().parent, args.output.resolve()
    for root in (
        source,
        args.study_root,
        args.native_source_root,
        args.build,
        args.qualification_root,
    ):
        if output.is_relative_to(Path(root).resolve()):
            raise ValueError(
                "fresh replay output must be outside every original input tree"
            )
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    record = {
        "schema": "hepta.native-iv-migration.result.v1",
        "status": "STARTED",
        "argv": sys.argv,
        "source_pin": args.source_pin,
        "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "planned_calls": 32,
        "new_study_samples": 0,
        "new_teacher_steps": 0,
        "new_forward_rollouts": 0,
        "new_host_fits": 0,
        "adoptions": 0,
    }
    save(output / "LAUNCH.json", record)
    cost = {
        "original_run_receipts_restored": 0,
        "case_capsules_restored": 0,
        "observation_rows_packed": 0,
        "stored_candidate_encodings": 0,
        "cases_started": 0,
        "cases_matched": 0,
        "compared_output_bytes": 0,
    }
    manifest = verified = namespace = modules = captured = native = protocol = None
    failure, post_errors = None, []
    decisions = {"candidate": 0, "hold": 0}
    try:
        if sys.flags.optimize:
            raise ValueError("unoptimized recorded execution required")
        manifest, verified, namespace, modules = bootstrap(
            source, args.manifest, args.source_pin
        )
        io = modules["migration_io"]
        protocol = json.loads(verified["protocol.json"])
        io.require(
            protocol["schema"] == "hepta.native-iv-migration.protocol.v1",
            "protocol schema",
        )
        captured = io.CapturedInputs(output)
        captured.read(args.manifest, args.source_pin, "migration/SOURCE_MANIFEST.json")
        for name, item in manifest["files"].items():
            captured.read(
                source / name, item["sha256"], "migration/source/" + name, item["bytes"]
            )
        cases = modules["study_inputs"].restore_study(
            args.study_root, protocol, captured, cost
        )
        io.require(
            cost["original_run_receipts_restored"] == 8
            and cost["case_capsules_restored"] == 32,
            "all original fit lineage restored before first native call",
        )
        save(
            output / "ALL_CASES_RESTORED.json",
            {
                "case_count": len(cases),
                "source_pin": args.source_pin,
                "original_fit_pin": protocol["original_study"]["root_files"][
                    "FIT_SEAL.json"
                ],
                "cases": [
                    {
                        "seed": c["seed"],
                        "amplitude_q24": c["amplitude_q24"],
                        "index_pin": c["index_pin"],
                        "source_sha256": digest(c["source"]),
                        "workspace_sha256": digest(c["workspace"]),
                        "original_return_status": c["old_host_detail"]["return_status"],
                    }
                    for c in cases
                ],
                "cost_before_native": dict(cost),
                "native_calls_before": 0,
            },
        )
        native = modules["native_dependency"].open_native(
            args, protocol, captured, namespace
        )
        save(
            output / "IMPORTED_ORIGINS_BEFORE.json",
            origins(
                namespace,
                source,
                verified,
                args.native_source_root,
                protocol["native"]["runtime_pin"],
            ),
        )
        for case in cases:
            label = f"seed={case['seed']}/A={case['amplitude_q24']}"
            cost["cases_started"] += 1
            row = {
                "label": label,
                "original_index_pin": case["index_pin"],
                "status": "STARTED",
                "source_sha256": digest(case["source"]),
                "workspace_sha256": digest(case["workspace"]),
                "old_host_detail": case["old_host_detail"],
            }
            io.append(output / "CASE_INTENTS.jsonl", row)
            try:
                actual = native.call(
                    case["source"], case["workspace"], b"\xa5" * 240, label=label
                )
                expected = (
                    b"\xa5" * 240 if case["expected"] is None else case["expected"]
                )
                expected_status = case["old_host_detail"]["return_status"]
                actual_raw = bytes.fromhex(actual["after"]["buffers_hex"][1])
                matched = actual["status"] == expected_status and actual_raw == expected
                cost["compared_output_bytes"] += len(expected)
                row.update(
                    status="PASS" if matched else "FAIL",
                    actual_return_status=actual["status"],
                    expected_return_status=expected_status,
                    actual_output_hex=actual_raw.hex(),
                    expected_output_hex=expected.hex(),
                    native_call=actual["after"]["call"],
                    native_cost_after=native.cost(),
                )
                io.append(output / "CASE_RESULTS.jsonl", row)
                io.require(
                    matched, "migration differs from original host bytes: " + label
                )
                decisions["hold" if expected_status == 0 else "candidate"] += 1
                cost["cases_matched"] += 1
            except BaseException as original_error:
                error_text = traceback.format_exc()
                try:
                    io.append(
                        output / "CASE_FAILURES.jsonl",
                        dict(
                            row,
                            status="FAIL",
                            error=error_text,
                            native_cost_after=native.cost(),
                        ),
                    )
                except BaseException as logging_error:  # noqa: BLE001 -- retain both failures in the exception group.
                    raise BaseExceptionGroup(
                        "case and failure retention failed",
                        [original_error, logging_error],
                    ) from None
                raise
        final_cost = native.cost()
        io.require(
            cost["cases_matched"] == 32
            and cost["compared_output_bytes"] == 7680
            and final_cost["attempted_calls"]
            == final_cost["returned_calls"]
            == final_cost["validated_abi_calls"]
            == 32
            and final_cost["completed_input_rows"] == 4096
            and final_cost["candidate_fold_rows"] == decisions["candidate"] * 128
            and final_cost["returned_statuses"]
            == {
                "candidate": decisions["candidate"],
                "hold": decisions["hold"],
                "reject": 0,
                "other": 0,
            }
            and final_cost["validated_statuses"]
            == {
                "candidate": decisions["candidate"],
                "hold": decisions["hold"],
                "reject": 0,
            },
            "complete 32-case migration/cost consistency",
        )
        record.update(
            status="PASS",
            decisions=decisions,
            original_statistical_units=8,
            new_statistical_units=0,
            limits=protocol["limits"],
            publication_commit=manifest["publication_commit"],
            native_library_pin=protocol["native"]["library_pin"],
            original_study=protocol["original_study"],
        )
    except BaseException as exc:  # noqa: BLE001 -- retain partial work; never retry.
        failure = exc
        record.update(status="FAIL", error=traceback.format_exc())
    finally:
        if native is not None:
            record["native_cost"] = native.cost()
            try:
                native.close()
            except BaseException:  # noqa: BLE001 -- fail result but retain all remaining postchecks.
                post_errors.append(
                    {"stage": "close_native", "error": traceback.format_exc()}
                )
        if captured is not None:
            try:
                post_errors.extend(captured.verify())
                save(output / "INPUT_MANIFEST.json", captured.manifest())
            except BaseException:  # noqa: BLE001 -- retain finalization failure and partial cost.
                post_errors.append(
                    {
                        "stage": "input_postcheck_retention",
                        "error": traceback.format_exc(),
                    }
                )
            record["input_cost"] = captured.cost
        if verified is not None:
            try:
                if digest(args.manifest.read_bytes()) != args.source_pin:
                    raise ValueError("migration source manifest changed")
                if any(
                    (source / name).read_bytes() != raw
                    for name, raw in verified.items()
                ):
                    raise ValueError("migration source changed")
                actual_origins = origins(
                    namespace,
                    source,
                    verified,
                    args.native_source_root,
                    protocol["native"]["runtime_pin"],
                )
                if record["status"] == "PASS" and len(actual_origins) != 5:
                    raise ValueError("incomplete actual helper origins")
                save(output / "IMPORTED_ORIGINS_AFTER.json", actual_origins)
                record["source_unchanged"] = True
            except BaseException:  # noqa: BLE001 -- retain all closure failures before final result.
                post_errors.append(
                    {"stage": "source_origins", "error": traceback.format_exc()}
                )
        if post_errors:
            record["status"] = "FAIL"
        record.update(
            postcheck_errors=post_errors,
            cost=cost,
            completed_decisions=decisions,
            captured_inputs_unchanged=captured is not None and not post_errors,
            finished_utc=datetime.datetime.now(datetime.UTC).isoformat(),
            wall_ns=time.perf_counter_ns() - started,
            process_cpu_ns=time.process_time_ns() - cpu,
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            python=sys.version,
        )
        record["files"] = []
        try:
            for path in sorted(output.rglob("*")):
                if path.is_file():
                    raw = path.read_bytes()
                    record["files"].append(
                        {
                            "path": path.relative_to(output).as_posix(),
                            "bytes": len(raw),
                            "sha256": digest(raw),
                        }
                    )
        except BaseException:  # noqa: BLE001 -- keep the original failure and completed cost visible.
            record["status"] = "FAIL"
            post_errors.append(
                {"stage": "output_index", "error": traceback.format_exc()}
            )
        try:
            save(output / "RESULT.json", record)
        except BaseException as logging_error:
            if failure is not None:
                raise BaseExceptionGroup(
                    "migration and retention failed", [failure, logging_error]
                ) from None
            raise
        print(
            json.dumps(
                {"status": record["status"], "matched_cases": cost["cases_matched"]}
            )
        )
    if failure is not None:
        raise failure
    if record["status"] != "PASS":
        raise ValueError("migration postcheck failed")


if __name__ == "__main__":
    main()
