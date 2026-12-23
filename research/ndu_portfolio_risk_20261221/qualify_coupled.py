"""One declared qualification; original regression is separate from new selected-only tests."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import unittest


PLAN = dict(fraction_atoms=320, fraction_checks=204, original_tests=38, new_tests=7,
            new_gradient_tensor_pairs=66, new_completed_selected_paths=202,
            new_optimizer_updates=0)
REGRESSION = ("test_selected_risk", "test_selected_risk_adversarial", "test_selected_state", "test_gradient_moments")


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected ordinary frozen file: " + str(path))
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def verify(root):
    freeze = json.loads((root / "SOURCE_FREEZE.json").read_text())
    if freeze["schema"] != "hepta.ndu.coupled-selected.freeze.v1":
        raise ValueError("Wrong source freeze schema")
    names = set(freeze["sources"]) | set(freeze["inputs"])
    if any(Path(name).name != name for name in names):
        raise ValueError("Freeze contains a nonlocal filename")
    actual = {name: identity(root / name) for name in sorted(names)}
    expected = {**freeze["sources"], **freeze["inputs"]}
    if actual != expected or {p.name for p in root.glob("*.py")} != {n for n in names if n.endswith(".py")}:
        raise ValueError("Source/input identities or Python module closure differ")
    return dict(files=actual, freeze=identity(root / "SOURCE_FREEZE.json"))


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    root, output = Path(__file__).resolve().parent, Path(args.output).resolve()
    if len(args.publication) != 40 or any(c not in "0123456789abcdef" for c in args.publication):
        raise ValueError("Fixed publication identity required")
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    result = dict(schema="hepta.ndu.coupled-selected-qualification.v1", passed=False,
                  publication=args.publication, plan=PLAN, suites=[])
    code = 1
    try:
        result["identity_before"] = verify(root)
        sys.path.insert(0, str(root))
        import coupling_fraction
        import test_coupled_selected as tests
        finite = coupling_fraction.run(output / "fraction")
        if len(finite["checks"]) != 204 or len(finite["atoms"]) != 320:
            raise AssertionError("Finite reference scope mismatch")
        tests.OUTPUT = output / "selected_only"
        tests.OUTPUT.mkdir()
        for label, names, expected in (("original_regression", REGRESSION, 38),
                                       ("new_selected_only", ("test_coupled_selected",), 7)):
            suite = unittest.defaultTestLoader.loadTestsFromNames(names)
            observed = unittest.TextTestRunner(verbosity=2, failfast=True).run(suite)
            row = dict(name=label, tests=observed.testsRun, failures=len(observed.failures),
                       errors=len(observed.errors), skipped=len(observed.skipped), passed=observed.wasSuccessful())
            result["suites"].append(row)
            write(output / "PARTIAL.json", result)
            if not row["passed"] or row["tests"] != expected or row["skipped"]:
                raise AssertionError("Required qualification suite did not close: " + label)
        write(output / "SELECTED_RECORDS.json", tests.RECORDS)
        if sum(len(row.get("gradient_comparisons", [])) for row in tests.RECORDS) != 66:
            raise AssertionError("Partial-gradient comparison inventory differs")
        result["identity_after"] = verify(root)
        if result["identity_after"] != result["identity_before"]:
            raise AssertionError("Qualification changed fixed inputs or source")
        result.update(passed=True, new_full_tree_calls=0, new_optimizer_updates=0)
        code = 0
    except BaseException:
        result["failure"] = traceback.format_exc()
        (output / "FAILED.txt").write_text(result["failure"])
        if "tests" in locals():
            write(output / "SELECTED_PARTIAL_RECORDS.json", tests.RECORDS)
    result["elapsed_ns"] = time.perf_counter_ns()-started
    write(output / "RESULT.json", result)
    write(output / "MANIFEST.json", {str(p.relative_to(output)): identity(p)
                                     for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(dict(passed=result["passed"], exit_code=code)), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
