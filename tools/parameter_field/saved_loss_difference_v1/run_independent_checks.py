"""Run the 16 mathematical and 12 portable-entry independent checks.

Usage from a checkout whose tools package is importable:
  python -B -m tools.parameter_field.saved_loss_difference_v1.run_independent_checks

This entry discovers source locations through actual imports and uses tempfile
for all fixtures. It performs no 50k run, remote task, training or parameter search.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

EXPECTED_TESTS = 28
CORE_PACKAGE = "tools.parameter_field.hierarchical_probability_v1"


def source_record(path):
    path = Path(path).resolve()
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def test_ids(suite):
    result = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            result.extend(test_ids(item))
        else:
            result.append(item.id())
    return result


def run_checks(verbosity=2):
    sys.dont_write_bytecode = True
    package = importlib.import_module(__package__)
    core = importlib.import_module(CORE_PACKAGE)
    mathematical = importlib.import_module(__package__ + ".independent_math_checks")
    entry_checks = importlib.import_module(__package__ + ".independent_entry_checks")
    loader = unittest.TestLoader()
    suite = unittest.TestSuite([loader.loadTestsFromModule(mathematical),
                                loader.loadTestsFromModule(entry_checks)])
    identifiers = test_ids(suite)
    if len(identifiers) != EXPECTED_TESTS or len(set(identifiers)) != EXPECTED_TESTS:
        raise RuntimeError("independent check inventory must contain exactly 28 unique tests")
    package_dir = Path(package.__file__).resolve().parent
    core_dir = Path(core.__file__).resolve().parent
    start = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix="hepta_saved_loss_checks_") as scratch:
        previous = entry_checks.REVIEW
        entry_checks.REVIEW = Path(scratch)
        try:
            result = unittest.TextTestRunner(stream=sys.stderr, verbosity=verbosity).run(suite)
        finally:
            entry_checks.REVIEW = previous
    imports = {}
    names = [__package__, __package__ + ".meter", __package__ + ".bounded_log",
             __package__ + ".loss", __package__ + ".independent_math_checks",
             __package__ + ".independent_entry_checks", CORE_PACKAGE]
    names += [CORE_PACKAGE + "." + name for name in ("arithmetic", "model", "statistics", "saving")]
    for name in names:
        module = sys.modules[name]
        imports[name] = source_record(module.__file__)
    files = {}
    for name in ("__init__.py", "meter.py", "bounded_log.py", "loss.py", "runner.py",
                 "portable_runner.py", "run_independent_checks.py", "independent_math_checks.py",
                 "independent_entry_checks.py"):
        files[name] = source_record(package_dir / name)
    return {"schema": "hepta.saved-loss.release-independent-checks.v1",
            "status": "passed" if result.wasSuccessful() else "failed",
            "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
            "wall_seconds": time.perf_counter() - start,
            "python": sys.version, "package": __package__, "package_directory": str(package_dir),
            "core_directory": str(core_dir), "expected_tests": EXPECTED_TESTS,
            "tests_run": result.testsRun, "failures": len(result.failures),
            "errors": len(result.errors), "skipped": len(result.skipped),
            "test_ids": identifiers, "actual_imports": imports, "package_source_files": files,
            "temporary_fixtures_removed": True,
            "scope": "16 mathematical checks and 12 isolated 4-token/1-component/2-observation entry fixtures; no 50k, remote task or training",
            "portability_scope": "New checkout can prepare new requests. Existing prepared requests retain their absolute origin bindings and relocation is expected to refuse."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result-json", type=Path,
                        help="Optional new output file; refuses to overwrite an existing result.")
    parser.add_argument("--verbosity", type=int, choices=(0, 1, 2), default=2)
    args = parser.parse_args(argv)
    if args.result_json is not None and args.result_json.exists():
        parser.error("--result-json already exists; choose a new result path")
    try:
        report = run_checks(args.verbosity)
        if args.result_json is not None:
            args.result_json.parent.mkdir(parents=True, exist_ok=True)
            with args.result_json.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2, sort_keys=True)
                stream.write("\n")
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0 if report["status"] == "passed" else 1
    except Exception as error:
        print(json.dumps({"schema": "hepta.saved-loss.release-independent-checks.v1",
                          "status": "entry_failure", "error_type": type(error).__name__,
                          "error": str(error)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
