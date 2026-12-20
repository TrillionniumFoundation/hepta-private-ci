"""Run the published parameter codec and actual HIA forward cases once."""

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


def write(path, record):
    with Path(path).open("x") as stream:
        json.dump(record, stream, sort_keys=True, indent=2)
        stream.write("\n")


def validate_source(root, expected):
    manifest_path = root / "SOURCE_MANIFEST.json"
    if sha(manifest_path) != expected:
        raise ValueError("external source manifest identity differs")
    manifest = json.loads(manifest_path.read_bytes())
    source = root / "source"
    listed = {row["path"]: row["sha256"] for row in manifest["files"]}
    actual = {str(p.relative_to(source)): sha(p) for p in source.rglob("*.py")}
    if actual != listed or any(source.rglob("__pycache__")):
        raise ValueError("fresh retained Python sources differ")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source-pin", required=True)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--library-sha", required=True)
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error("run without optimized Python")
    root, source = args.root.resolve(), args.root.resolve() / "source"
    manifest = validate_source(root, args.source_pin)
    if sha(args.library) != args.library_sha:
        raise ValueError("separately fixed native library differs")
    result_dir = root / "result"
    result_dir.mkdir(exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    write(
        result_dir / "RUN_INPUT.json",
        {
            "argv": sys.argv,
            "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
            "source_manifest_sha256": args.source_pin,
            "publication": manifest["publication"],
            "launcher_sha256": sha(__file__),
            "library_sha256": args.library_sha,
            "intended_tests": 9,
            "new_training_or_evaluation_labels": 0,
        },
    )
    counters, stream = [], io.StringIO()
    report = {"status": "FAIL"}

    class RecordedResult(unittest.TextTestResult):
        def stopTest(self, test):
            runtime = getattr(test, "native", None)
            if runtime is not None:
                counters.append(
                    {
                        "test": test.id(),
                        "calls": runtime.calls,
                        "native_ns": runtime.native_ns,
                    }
                )
            super().stopTest(test)

    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(source / "scripts"))
        os.environ["HEPTA_TEMPORAL_NATIVE_LIBRARY"] = str(args.library.resolve())
        os.environ["HEPTA_TEMPORAL_NATIVE_SHA256"] = args.library_sha
        suite = unittest.defaultTestLoader.loadTestsFromName(
            "hepta_cells.test_native_temporal_parameters"
        )
        outcome = unittest.TextTestRunner(
            stream=stream, verbosity=2, resultclass=RecordedResult
        ).run(suite)
        imported = {}
        for name, module in sorted(sys.modules.items()):
            if (
                name == "hepta_cells"
                or name.startswith(("hepta_cells.", "hepta_pred1."))
                or name == "hepta_pred1"
            ):
                path = Path(module.__file__).resolve()
                if not path.is_relative_to(source):
                    raise ValueError("executed model source escaped frozen tree")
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
        if not outcome.wasSuccessful() or outcome.testsRun != 9 or outcome.skipped:
            raise AssertionError("all nine fixed cases must execute successfully")
        if len(counters) != 4 or sum(row["calls"] for row in counters) != 4:
            raise AssertionError("actual native counters differ from the fixed cases")
        validate_source(root, args.source_pin)
        if sha(args.library) != args.library_sha:
            raise ValueError("native library changed during validation")
        report.update(status="PASS", source_and_library_unchanged=True)
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        (result_dir / "unittest.log").write_text(stream.getvalue())
        report.update(
            native_per_test=counters,
            native_calls=sum(row["calls"] for row in counters),
            native_ns=sum(row["native_ns"] for row in counters),
            new_training_or_evaluation_labels=0,
            process_cpu_seconds=time.process_time() - cpu,
            wall_seconds=time.perf_counter() - started,
            source_manifest_sha256=args.source_pin,
            library_sha256=args.library_sha,
            scope="functional typed artifact and native forward; no fitting, EVAL, adoption, or population registration",
        )
        write(result_dir / "RESULT.json", report)
        print(
            json.dumps(
                {
                    key: report[key]
                    for key in (
                        "status",
                        "native_calls",
                        "wall_seconds",
                        "process_cpu_seconds",
                    )
                }
            )
        )


if __name__ == "__main__":
    main()
