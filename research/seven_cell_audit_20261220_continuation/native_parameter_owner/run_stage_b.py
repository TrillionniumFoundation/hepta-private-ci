"""Run six published owner tests and retain all original and reopened costs."""

import argparse
import datetime
import hashlib
import io
import json
import os
import sys
import time
import traceback
import unittest
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def source_check(root, pin):
    manifest_path = root / "SOURCE_MANIFEST.json"
    if sha(manifest_path) != pin:
        raise ValueError("external source manifest identity differs")
    manifest = json.loads(manifest_path.read_bytes())
    listed = {
        row["path"]: {"sha256": row["sha256"], "bytes": row["bytes"]}
        for row in manifest["files"]
    }
    source = root / "source"
    actual = {
        str(path.relative_to(source)): {
            "sha256": sha(path),
            "bytes": path.stat().st_size,
        }
        for path in source.rglob("*.py")
    }
    if (
        listed != actual
        or len(listed) != len(manifest["files"])
        or any(source.rglob("__pycache__"))
    ):
        raise ValueError("source closure differs from the fixed source manifest")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "library"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("source-pin", "library-sha"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error("unoptimized Python is required")
    root = args.root.resolve()
    manifest = source_check(root, args.source_pin)
    if sha(args.library) != args.library_sha:
        raise ValueError("fixed native library differs")
    output = root / "result"
    output.mkdir(exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    write(
        output / "RUN_INPUT.json",
        {
            "argv": sys.argv,
            "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
            "publication": manifest["publication"],
            "source_manifest_sha256": args.source_pin,
            "launcher_sha256": sha(__file__),
            "library_sha256": args.library_sha,
            "intended_tests": 6,
            "new_training_or_evaluation_labels": 0,
            "accounting": "test retains previous_native before reopen; result reads old and current objects once each; no runtime wrapper",
        },
    )
    stream, records = io.StringIO(), []
    report = {"status": "FAIL"}

    class RecordedResult(unittest.TextTestResult):
        def stopTest(self, test):
            instances = {}
            for attribute in ("previous_native", "native"):
                runtime = getattr(test, attribute, None)
                if runtime is not None:
                    instances[id(runtime)] = runtime
            observed = [
                {"calls": runtime.calls, "native_ns": runtime.native_ns}
                for runtime in instances.values()
            ]
            records.append(
                {
                    "test": test.id(),
                    "runtime_instances": observed,
                    "native_calls": sum(row["calls"] for row in observed),
                    "native_ns": sum(row["native_ns"] for row in observed),
                }
            )
            super().stopTest(test)

    try:
        sys.dont_write_bytecode = True
        source = root / "source"
        sys.path.insert(0, str(source / "scripts"))
        os.environ["HEPTA_TEMPORAL_NATIVE_LIBRARY"] = str(args.library.resolve())
        os.environ["HEPTA_TEMPORAL_NATIVE_SHA256"] = args.library_sha
        suite = unittest.defaultTestLoader.loadTestsFromName(
            "hepta_cells.test_native_parameter_population"
        )
        outcome = unittest.TextTestRunner(
            stream=stream, verbosity=2, resultclass=RecordedResult
        ).run(suite)
        imported = {}
        for name, module in tuple(sys.modules.items()):
            if name.split(".", 1)[0] in ("hepta_cells", "hepta_pred1"):
                path = Path(module.__file__).resolve()
                if not path.is_relative_to(source):
                    raise ValueError("executed model source escaped the fixed tree")
                imported[name] = {
                    "path": str(path.relative_to(source)),
                    "sha256": sha(path),
                }
        report.update(
            tests_run=outcome.testsRun,
            failures=len(outcome.failures),
            errors=len(outcome.errors),
            skipped=len(outcome.skipped),
            imported_sources=imported,
        )
        if not outcome.wasSuccessful() or outcome.testsRun != 6 or outcome.skipped:
            raise AssertionError("all six owner tests must actually pass")
        if (
            len(records) != 6
            or sum(len(row["runtime_instances"]) for row in records) != 7
            or sum(row["native_calls"] for row in records) != 11
        ):
            raise AssertionError(
                "actual runtime accounting differs from the fixed test plan"
            )
        reopened = [
            row
            for row in records
            if row["test"].endswith(
                "test_retained_parameter_session_reopens_without_training_manifest"
            )
        ]
        if len(reopened) != 1 or [
            row["calls"] for row in reopened[0]["runtime_instances"]
        ] != [1, 1]:
            raise AssertionError(
                "reopen must include both original and recovered calls"
            )
        source_check(root, args.source_pin)
        if sha(args.library) != args.library_sha:
            raise ValueError("native library changed during validation")
        report.update(status="PASS", source_and_library_unchanged=True)
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        (output / "unittest.log").write_text(stream.getvalue())
        report.update(
            native_per_test=records,
            runtime_instances=sum(len(row["runtime_instances"]) for row in records),
            native_calls=sum(row["native_calls"] for row in records),
            native_ns=sum(row["native_ns"] for row in records),
            new_training_or_evaluation_labels=0,
            wall_seconds=time.perf_counter() - started,
            process_cpu_seconds=time.process_time() - cpu,
            ended_utc=datetime.datetime.now(datetime.UTC).isoformat(),
            source_manifest_sha256=args.source_pin,
            library_sha256=args.library_sha,
            scope="registry, exact observation-set validation and retained request reopen; no fitting, EVAL or adoption",
        )
        write(output / "RESULT.json", report)
        print(
            json.dumps(
                {key: report[key] for key in ("status", "native_calls", "wall_seconds")}
            )
        )


if __name__ == "__main__":
    main()
