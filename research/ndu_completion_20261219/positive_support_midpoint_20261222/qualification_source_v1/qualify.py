"""Single-process SOURCE ONLY qualifier; verify all pins before candidate imports."""
import argparse
import fractions
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

PLAN = {
    "schema": "hepta.positive-support-midpoint.finite-plan.v1",
    "manual_examples": 8, "composition_vectors": 56, "composition_profiles": 280,
    "profile_cases": 288, "accepted_profiles": 225, "support_refusals": 63,
    "compile_input_refusals": 17, "cell_refusals": 4, "path_cases": 5,
    "cost_scope_counterexamples": 1, "scientific_cases": 315,
    "mathematical_checks": 4547, "ledger_checks": 1, "checks": 4548, "records": 4863,
    "small_final_cells": 1696, "large_boundary_probes": 3,
    "grid_sizes": [1, 2, 4, 8, 16], "large_grid": 4503599627370496,
    "exact_tolerance": "0", "ce_gamma": "log(2)",
    "work": {
        "compile_calls": 320, "compile_refusals": 80, "successful_compiles": 240,
        "select_calls": 1703, "select_refusals": 4, "successful_selects": 1699,
        "profile_cases": 288, "manual_cases": 8, "composition_profiles": 280,
        "reference_calls": 240, "reference_residual_tables": 241,
        "reference_small_cells": 1266, "reference_binary_tables": 8,
        "reference_binary_comparisons": 1734, "path_cases": 5,
        "path_kernel_tables": 15, "path_leaves": 916, "interface_float_cdf_additions": 26,
    },
}
MEMBERS = (
    "grid_cases.py", "path_checks.py", "qualify.py", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json",
    "references/positive_midpoint.py", "references/THEORY_ZH.md",
    "references/PROTOCOL_ZH.md", "references/SOURCE_BINDINGS.json",
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def identity(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "File is not ordinary: " + str(path))
    data = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, key) == getattr(after, key) for key in fields), "File changed while read")
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def runtime_file(path):
    resolved = path.resolve(strict=True)
    before = resolved.stat()
    require(stat.S_ISREG(before.st_mode), "Runtime target not regular")
    data = resolved.read_bytes()
    after = resolved.stat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "Runtime target changed while read")
    return {"resolved_path": str(resolved), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def verify(root, requested):
    require(sys.flags.isolated == sys.flags.no_site == sys.flags.no_user_site == 1
            and sys.flags.ignore_environment == 1 and sys.flags.dont_write_bytecode
            and sys.flags.optimize == 0 and __debug__, "Interpreter flags")
    require("sitecustomize" not in sys.modules and "usercustomize" not in sys.modules, "Customize imported")
    freeze_path = root / "SOURCE_FREEZE.json"
    frozen_identity = identity(freeze_path)
    require(frozen_identity["sha256"] == requested, "Requested freeze hash")
    freeze = json.loads(freeze_path.read_text())
    require(freeze["schema"] == "hepta.positive-support-midpoint.qualification-freeze.v1", "Freeze schema")
    require(freeze["plan"] == PLAN and set(freeze["files"]) == set(MEMBERS), "Freeze plan or members")
    observed = {}
    for path in root.rglob("*"):
        require(not path.is_symlink(), "Link in closed source")
        if path.is_dir():
            require(path == root / "references", "Unexpected source directory")
        else:
            observed[str(path.relative_to(root))] = identity(path)
    require(set(observed) == set(MEMBERS) | {"SOURCE_FREEZE.json"}, "Closed source inventory")
    require(all(observed[name] == freeze["files"][name] for name in MEMBERS), "Source identity")
    py = {"version": list(sys.version_info[:3]), **runtime_file(Path(sys.executable))}
    frac = runtime_file(Path(fractions.__file__))
    require(py == freeze["python"] and frac == freeze["fractions"], "Runtime pin")
    return {"files": observed, "python": py, "fractions": frac}


def packed(value):
    if isinstance(value, fractions.Fraction):
        return str(value.numerator) + "/" + str(value.denominator)
    if type(value) is float:
        return {"binary64_hex": value.hex()}
    if isinstance(value, dict):
        return {str(key): packed(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [packed(item) for item in value]
    return value


def write_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(packed(value), stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


class Journal:
    def __init__(self, path):
        self.stream = path.open("x", encoding="utf-8", newline="\n")
        self.cases, self.checks, self.records, self.current = 0, 0, 0, None

    def emit(self, value):
        self.stream.write(json.dumps(packed(value), sort_keys=True, allow_nan=False) + "\n")
        self.records += 1

    def begin(self, name, detail):
        self.cases += 1
        self.current = name
        self.emit({"type": "case", "case": name, "detail": detail})
        self.stream.flush()

    def check(self, name, passed, detail=None):
        self.checks += 1
        self.emit({"type": "check", "case": self.current, "name": name,
                   "passed": bool(passed), "detail": detail})
        if not passed:
            self.stream.flush()
            raise AssertionError(self.current + ": " + name)

    def close(self):
        self.stream.flush()
        os.fsync(self.stream.fileno())
        self.stream.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root, output = Path(__file__).resolve().parent, Path(args.output).resolve()
    require(output != root and root not in output.parents and output not in root.parents, "Output/source overlap")
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication),
            "Publication identity format; actual Git readback remains external")
    output.mkdir()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    work, errors, journal, before, after = {key: 0 for key in PLAN["work"]}, [], None, None, None
    write_json(output / "START.json", {"publication": args.publication,
               "requested_freeze": args.freeze_sha256, "argv": sys.argv, "plan": PLAN})
    try:
        before = verify(root, args.freeze_sha256)
        require(not {"positive_midpoint", "grid_cases", "path_checks"} & set(sys.modules),
                "Candidate imported before source gate")
        journal = Journal(output / "records.jsonl")
        sys.path[:0] = [str(root), str(root / "references")]
        from positive_midpoint import compile_positive_midpoint, select_cell
        from grid_cases import run_grid, run_refusals
        from path_checks import run_paths
        base = run_grid(journal, compile_positive_midpoint, select_cell, work)
        run_refusals(journal, compile_positive_midpoint, select_cell, work, base)
        run_paths(journal, compile_positive_midpoint, work)
        journal.check("fixed_execution_ledger", work == PLAN["work"]
                      and journal.cases == PLAN["scientific_cases"]
                      and journal.checks == PLAN["mathematical_checks"]
                      and journal.records == PLAN["records"] - 1,
                      {"actual_work": work, "expected_work": PLAN["work"],
                       "cases": journal.cases, "checks_before_ledger": journal.checks,
                       "records_before_ledger": journal.records})
    except BaseException as error:
        errors.append({"phase": "gate_or_science", "type": type(error).__name__, "message": str(error),
                       "traceback": traceback.format_exc()})
    finally:
        if journal is not None:
            try:
                journal.close()
            except BaseException as error:
                errors.append({"phase": "journal_close", "type": type(error).__name__, "message": str(error)})
        try:
            after = verify(root, args.freeze_sha256)
            require(before == after, "Initial/final identities differ")
        except BaseException as error:
            errors.append({"phase": "final_identity", "type": type(error).__name__, "message": str(error)})
    elapsed = {"wall_ns": time.perf_counter_ns() - wall, "process_cpu_ns": time.process_time_ns() - cpu}
    if errors:
        write_json(output / "FAILED.json", {"first_failure": errors[0], "all_failures": errors,
                   "partial_work": work, "partial_cases": journal.cases if journal else 0})
    passed = not errors
    write_json(output / "RESULT.json", {"passed": passed, "plan": PLAN, "actual_work": work,
               "cases": journal.cases if journal else 0, "checks": journal.checks if journal else 0,
               "records": journal.records if journal else 0, "elapsed": elapsed,
               "identity_before": before, "identity_after": after, "failures": errors,
               "scope": "Finite component/path algebra only; zero RNG/model/Torch/native/optimizer calls."})
    manifest = {path.name: identity(path) for path in sorted(output.iterdir())}
    write_json(output / "MANIFEST.json", {"excludes": ["MANIFEST.json"], "files": manifest})
    print(json.dumps({"passed": passed, "cases": journal.cases if journal else 0,
                      "checks": journal.checks if journal else 0, "records": journal.records if journal else 0}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
