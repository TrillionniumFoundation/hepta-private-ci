"""Two released native calls on one fixed diagnostic; no quality-study samples."""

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
    "balanced_probe.py",
    "fraction_check.py",
    "probe_check.py",
    "run.py",
    "protocol.json",
    "MATH_PROPOSAL_ZH.md",
    "CONTRACT_ZH.md",
    "README.md",
}
MODULES = ("balanced_probe", "fraction_check", "probe_check")


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_capsule(path, pin, source, schema, names, publication=None):
    raw = path.read_bytes()
    if digest(raw) != pin:
        raise ValueError("external source manifest pin: " + str(path))
    manifest = json.loads(raw)
    if (
        manifest["schema"] != schema
        or set(manifest["files"]) != set(names)
        or type(manifest["publication_commit"]) is not str
        or len(manifest["publication_commit"]) != 40
        or (publication is not None and manifest["publication_commit"] != publication)
    ):
        raise ValueError("complete published source closure")
    verified = {}
    for name, item in manifest["files"].items():
        if Path(name).name != name:
            raise ValueError("flat source capsule")
        data = (source / name).read_bytes()
        if len(data) != item["bytes"] or digest(data) != item["sha256"]:
            raise ValueError("source bytes before helper execution: " + name)
        verified[name] = data
    return manifest, verified


def bootstrap(args, source):
    manifest, verified = read_capsule(
        args.manifest,
        args.source_pin,
        source,
        "hepta.exogenous-probe.source.v1",
        FILES,
    )
    protocol = json.loads(verified["protocol.json"])
    if protocol["schema"] != "hepta.exogenous-probe.fixed-witness.v1":
        raise ValueError("fixed witness protocol")
    spec = protocol["transport_capsule"]
    transport_root = args.transport_source_root.resolve()
    transport, transport_bytes = read_capsule(
        args.transport_manifest,
        spec["source_pin"],
        transport_root,
        spec["schema"],
        spec["files"],
        spec["publication_commit"],
    )
    namespace = "_hepta_probe_witness_" + args.source_pin
    if any(
        name == namespace or name.startswith(namespace + ".") for name in sys.modules
    ):
        raise ValueError("fresh exact-byte project package required")
    package = ModuleType(namespace)
    package.__path__ = []
    sys.modules[namespace] = package
    modules, expected_origins = {}, {}
    for stem, root, contents in [
        *[(name, transport_root, transport_bytes) for name in spec["executed_helpers"]],
        *[(name, source, verified) for name in MODULES],
    ]:
        name = namespace + "." + stem
        module = ModuleType(name)
        module.__package__, module.__file__ = namespace, str(root / (stem + ".py"))
        sys.modules[name] = module
        exec(compile(contents[stem + ".py"], module.__file__, "exec"), module.__dict__)  # noqa: S102 -- both complete externally pinned source capsules checked first.
        modules[stem] = module
        expected_origins[name] = (Path(module.__file__), digest(contents[stem + ".py"]))
    expected_origins[namespace + ".qualified_native_transport"] = (
        args.native_source_root / "native_runtime.py",
        protocol["native"]["runtime_pin"],
    )
    return (
        manifest,
        verified,
        transport,
        transport_bytes,
        protocol,
        namespace,
        modules,
        expected_origins,
    )


def origins(namespace, expected):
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
        rows[name] = {"path": str(path.resolve()), "sha256": pin}
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "manifest",
        "transport-manifest",
        "transport-source-root",
        "native-manifest",
        "native-source-root",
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
        args.transport_source_root,
        args.native_source_root,
        args.build,
        args.qualification_root,
    ):
        if output.is_relative_to(Path(root).resolve()):
            raise ValueError(
                "new witness output must be outside every original input tree"
            )
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    record = {
        "schema": "hepta.exogenous-probe.result.v1",
        "status": "STARTED",
        "argv": sys.argv,
        "source_pin": args.source_pin,
        "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "timing_scope": {
            "inner_start": "after stdlib import, argument parsing and fresh output mkdir",
            "inner_end": "after input postchecks and output index, before RESULT write and process exit",
            "outer_launcher": "records fresh-process startup, imports, RESULT retention and exit",
        },
        "planned_calls": 2,
        "new_quality_samples": 0,
        "new_quality_seeds": 0,
        "new_study_teacher_experiences": 0,
        "new_native_forward_calls": 0,
        "adoptions": 0,
    }
    save(output / "LAUNCH.json", record)
    cost = dict.fromkeys(
        (
            "constructed_diagnostic_rows",
            "constructed_true_state_vectors",
            "true_relation_rows_checked",
            "recorded_rows_reloaded",
            "packed_native_rows",
            "common_input_prefix_rows_compared",
            "oracle_input_validation_rows",
            "fraction_oracle_rows",
            "fraction_incomplete_rows_upper_bound",
            "candidate_solutions_encoded",
            "compared_output_bytes",
            "cases_started",
            "cases_matched",
        ),
        0,
    )
    captured = native = protocol = namespace = expected_origins = None
    failure, post_errors, results = None, [], []
    try:
        if sys.flags.optimize:
            raise ValueError("unoptimized recorded execution required")
        (
            manifest,
            verified,
            transport,
            transport_bytes,
            protocol,
            namespace,
            modules,
            expected_origins,
        ) = bootstrap(args, source)
        io, data, oracle = (
            modules["migration_io"],
            modules["balanced_probe"],
            modules["probe_check"],
        )
        captured = io.CapturedInputs(output)
        for prefix, root, path, pin, capsule, contents in (
            ("witness", source, args.manifest, args.source_pin, manifest, verified),
            (
                "transport",
                args.transport_source_root,
                args.transport_manifest,
                protocol["transport_capsule"]["source_pin"],
                transport,
                transport_bytes,
            ),
        ):
            captured.read(path, pin, prefix + "/SOURCE_MANIFEST.json")
            for name, item in capsule["files"].items():
                raw = captured.read(
                    root / name,
                    item["sha256"],
                    prefix + "/source/" + name,
                    item["bytes"],
                )
                io.require(
                    raw == contents[name], "loaded and retained source bytes agree"
                )
        native = modules["native_dependency"].open_native(
            args, protocol, captured, namespace
        )
        before_origins = origins(namespace, expected_origins)
        io.require(
            len(before_origins) == 6,
            "complete actual project origins before construction",
        )
        save(output / "IMPORTED_ORIGINS_BEFORE.json", before_origins)
        observation_path = output / "OBSERVATIONS.jsonl"
        for row in data.rows(cost):
            io.append(observation_path, row)
            data.check_true_relation(row, cost)
        observation_pin = digest(observation_path.read_bytes())
        recorded = captured.read(
            observation_path, observation_pin, "witness/OBSERVATIONS.jsonl"
        )
        saved_rows = []
        for line in recorded.splitlines():
            saved_rows.append(json.loads(line))
            cost["recorded_rows_reloaded"] += 1
        frames = {
            name: data.pack_observations(saved_rows, name, cost)
            for name in protocol["cases"]
        }
        io.require(
            list(frames) == ["actual_U", "independent_probe"], "fixed two-call order"
        )
        for index in range(64):
            start = 26 * index
            matched = (
                frames["actual_U"][start : start + 22]
                == frames["independent_probe"][start : start + 22]
            )
            cost["common_input_prefix_rows_compared"] += 1
            io.require(matched, "same H/Z/T/U for both instruments")
        workspace = data.workspace()
        frames_path = output / "INPUT_FRAMES.json"
        save(
            frames_path,
            {
                "source_pin": args.source_pin,
                "observations_pin": observation_pin,
                "sources_hex": {name: raw.hex() for name, raw in frames.items()},
                "workspace_hex": workspace.hex(),
                "output_before_hex": (b"\xa5" * 240).hex(),
                "cost_before_native": dict(cost),
                "native_calls_before": native.cost()["attempted_calls"],
            },
        )
        captured.read(
            frames_path, digest(frames_path.read_bytes()), "witness/INPUT_FRAMES.json"
        )
        for label, frame in frames.items():
            cost["cases_started"] += 1
            intent = {
                "label": label,
                "status": "STARTED",
                "source_sha256": digest(frame),
                "workspace_sha256": digest(workspace),
            }
            io.append(output / "CASE_INTENTS.jsonl", intent)
            try:
                actual = native.call(frame, workspace, b"\xa5" * 240, label=label)
                checked = oracle.check(actual, frame, workspace, label, cost)
                checked["native_cost_after"] = native.cost()
                io.append(output / "CASE_RESULTS.jsonl", checked)
                io.require(
                    checked["status"] == "PASS",
                    "native witness differs from exact oracle: " + label,
                )
                results.append(checked)
                cost["cases_matched"] += 1
            except BaseException as original_error:
                error_text = traceback.format_exc()
                try:
                    io.append(
                        output / "CASE_FAILURES.jsonl",
                        dict(
                            intent,
                            status="FAIL",
                            error=error_text,
                            native_cost_after=native.cost(),
                            host_cost_after=dict(cost),
                        ),
                    )
                except BaseException as logging_error:  # noqa: BLE001 -- retain both failures.
                    raise BaseExceptionGroup(
                        "case and failure retention failed",
                        [original_error, logging_error],
                    ) from None
                raise
        expected_cost = {
            "constructed_diagnostic_rows": 64,
            "constructed_true_state_vectors": 64,
            "true_relation_rows_checked": 64,
            "recorded_rows_reloaded": 64,
            "packed_native_rows": 128,
            "common_input_prefix_rows_compared": 64,
            "oracle_input_validation_rows": 128,
            "fraction_oracle_rows": 128,
            "fraction_incomplete_rows_upper_bound": 0,
            "candidate_solutions_encoded": 2,
            "compared_output_bytes": 480,
            "cases_started": 2,
            "cases_matched": 2,
        }
        native_cost = native.cost()
        io.require(cost == expected_cost, "complete diagnostic host work accounting")
        io.require(
            native_cost["attempted_calls"]
            == native_cost["returned_calls"]
            == native_cost["validated_abi_calls"]
            == 2
            and native_cost["completed_input_rows"]
            == native_cost["candidate_fold_rows"]
            == 128
            and native_cost["returned_statuses"]
            == {"candidate": 2, "hold": 0, "reject": 0, "other": 0}
            and native_cost["validated_statuses"]
            == {"candidate": 2, "hold": 0, "reject": 0},
            "complete two-call native accounting",
        )
        record.update(
            status="CHECKED",
            cases=results,
            limits=protocol["limits"],
            publication_commit=manifest["publication_commit"],
            native_identity=protocol["native"],
            observations_sha256=observation_pin,
        )
    except BaseException as exc:  # noqa: BLE001 -- retain prefixes and never retry a call.
        failure = exc
        record.update(status="FAIL", error=traceback.format_exc())
    finally:
        if native is not None:
            record["native_cost"] = native.cost()
            try:
                native.close()
            except BaseException:  # noqa: BLE001 -- retain the error and continue postchecks.
                post_errors.append(
                    {"stage": "close_native", "error": traceback.format_exc()}
                )
        if captured is not None:
            try:
                post_errors.extend(captured.verify())
                save(output / "INPUT_MANIFEST.json", captured.manifest())
            except BaseException:  # noqa: BLE001 -- preserve both execution and postcheck failures.
                post_errors.append(
                    {
                        "stage": "input_postcheck_retention",
                        "error": traceback.format_exc(),
                    }
                )
            record["input_cost"] = captured.cost
        if expected_origins is not None:
            try:
                after_origins = origins(namespace, expected_origins)
                if record["status"] == "CHECKED" and len(after_origins) != 6:
                    raise ValueError("incomplete project origins after execution")
                save(output / "IMPORTED_ORIGINS_AFTER.json", after_origins)
            except BaseException:  # noqa: BLE001 -- preserve actual origin closure errors.
                post_errors.append(
                    {"stage": "source_origins", "error": traceback.format_exc()}
                )
        record["status"] = (
            "PASS" if record["status"] == "CHECKED" and not post_errors else "FAIL"
        )
        record.update(
            postcheck_errors=post_errors,
            cost=cost,
            captured_inputs_unchanged=captured is not None and not post_errors,
            python=sys.version,
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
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
        except BaseException:  # noqa: BLE001 -- retain any earlier failure and output indexing failure.
            record["status"] = "FAIL"
            post_errors.append(
                {"stage": "output_index", "error": traceback.format_exc()}
            )
        record.update(
            finished_utc=datetime.datetime.now(datetime.UTC).isoformat(),
            wall_ns=time.perf_counter_ns() - started,
            process_cpu_ns=time.process_time_ns() - cpu,
        )
        try:
            save(output / "RESULT.json", record)
        except BaseException as logging_error:
            if failure is not None:
                raise BaseExceptionGroup(
                    "witness and retention failed", [failure, logging_error]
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
        raise ValueError("witness finalization failed")


if __name__ == "__main__":
    main()
