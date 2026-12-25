"""Identity-gated local entry. No candidate modules are imported before observe()."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback

FILES = ("ce_math.py", "ce_tree.py", "saved_reference.py", "ce_family.py",
         "finite_checks.py", "run_qualification.py", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json")
INPUTS = ("ALL_RECORDS.jsonl.gz", "PUBLIC_MANIFEST.json", "SUMMARY.json", "ACTUAL_EXIT_RECEIPTS.json")

def identity(path):
    before = path.lstat()
    assert stat.S_ISREG(before.st_mode), str(path)
    raw = path.read_bytes()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_nlink")
    assert all(getattr(before, k) == getattr(after, k) for k in fields), str(path)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def observe(source, inputs, freeze):
    if not (sys.flags.isolated == 1 and sys.flags.no_site == 1 and
            sys.flags.optimize == 0 and __debug__ and sys.dont_write_bytecode):
        raise RuntimeError("require -I -S -B, optimize=0")
    if "sitecustomize" in sys.modules or "usercustomize" in sys.modules:
        raise RuntimeError("unexpected customize import")
    assert sorted(p.name for p in source.iterdir()) == sorted((*FILES, "SOURCE_FREEZE.json"))
    assert freeze["schema"] == "hepta.h3-global-ce.science-freeze.v1"
    assert set(freeze["files"]) == set(FILES) and set(freeze["inputs"]) == set(INPUTS)
    assert tuple(freeze["runtime"]["version"]) == sys.version_info[:3]
    executable = str(Path(sys.executable).resolve())
    assert executable == freeze["runtime"]["executable"]
    assert executable in freeze["runtime"]["files"] and len(freeze["runtime"]["files"]) >= 2
    observed = {"source": {}, "inputs": {}, "runtime": {}}
    for name in FILES:
        observed["source"][name] = identity(source/name)
    for name in INPUTS:
        observed["inputs"][name] = identity(inputs/name)
    for path in freeze["runtime"]["files"]:
        observed["runtime"][path] = identity(Path(path))
    assert observed["source"] == freeze["files"]
    assert observed["inputs"] == freeze["inputs"]
    assert observed["runtime"] == freeze["runtime"]["files"]
    old = json.loads((inputs/"SUMMARY.json").read_text())
    exits = json.loads((inputs/"ACTUAL_EXIT_RECEIPTS.json").read_text())
    assert old["passed"] is True and old["counters"] == {"checks": 612, "records": 2506}
    assert exits["v2"]["actual_exit_code"] == 0 and exits["v2"]["output_complete"] is True
    assert exits["v2"]["output_durable"] is True and exits["v2"]["terminal_state"] == "succeeded"
    return observed

def encode(value):
    if hasattr(value, "v") and hasattr(value, "g"):
        return {"value": str(value.v), "gradient": [str(x) for x in value.g]}
    return str(value)

def dump(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, default=encode)
        f.write("\n"); f.flush(); os.fsync(f.fileno())

def line(stream, value):
    stream.write(json.dumps(value, ensure_ascii=False, sort_keys=True, default=encode)+"\n")
    stream.flush()

class Checks:
    def __init__(self, cases, checks):
        self.cases, self.checks = cases, checks
        self.case_count, self.check_count = 0, 0
        self.ids, self.max_errors = set(), {}

    def case(self, name, value):
        assert name not in self.ids
        self.ids.add(name); self.case_count += 1
        line(self.cases, {"case": name, "data": value})

    def exact(self, name, actual, expected):
        self.check_count += 1
        ok = actual == expected
        line(self.checks, dict(name=name, kind="exact", actual=actual, expected=expected, passed=ok))
        assert ok, name

    def close(self, name, actual, expected, tolerance):
        self.check_count += 1
        finite = actual.is_finite() and expected.is_finite()
        error = abs(actual-expected) if finite else None
        ok = finite and error <= tolerance
        group = "fd" if "/fd/" in name else ("limit" if name.startswith("gamma_limit/") else "algebra")
        if error is not None:
            self.max_errors[group] = max(error, self.max_errors.get(group, 0))
        line(self.checks, dict(name=name, kind="decimal", actual=actual, expected=expected,
                              tolerance=tolerance, error=error, passed=ok))
        assert ok, name

def main():
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", required=True); p.add_argument("--output", required=True)
    p.add_argument("--publication", required=True)
    args = p.parse_args()
    source, inputs, out = Path(__file__).resolve().parent, Path(args.inputs).resolve(), Path(args.output).resolve()
    assert re.fullmatch("[0-9a-f]{40}", args.publication)
    assert not (out == source or out in source.parents or source in out.parents)
    assert not (out == inputs or out in inputs.parents or inputs in out.parents)
    out.mkdir(parents=True, exist_ok=False)
    streams, observed, after, checks, policy_rows, work, error = [], None, None, None, 0, None, None
    try:
        freeze_identity = identity(source/"SOURCE_FREEZE.json")
        freeze = json.loads((source/"SOURCE_FREEZE.json").read_text())
        observed = observe(source, inputs, freeze)
        sys.path.insert(0, str(source))
        import ce_math
        from finite_checks import PLAN, run_all
        assert PLAN == freeze["plan"]
        ce_math.configure()
        dump(out/"START.json", dict(publication=args.publication, freeze=freeze_identity,
             plan=PLAN, identity_before=observed, decimal_precision=ce_math.PRECISION))
        for name in ("cases.jsonl", "checks.jsonl", "policy_moments.jsonl"):
            streams.append((out/name).open("x", encoding="utf-8"))
        checks = Checks(streams[0], streams[1])
        def emit_policy(row):
            nonlocal policy_rows
            policy_rows += 1
            line(streams[2], row)
        work = run_all(inputs/"ALL_RECORDS.jsonl.gz", checks, emit_policy)
        assert checks.case_count == PLAN["cases"] and checks.check_count == PLAN["checks"]
        assert policy_rows == PLAN["saved_policy_rows"]
        assert work["saved_policy_moments"] == PLAN["saved_feasible_moments"]
        assert work["family_direct"] == PLAN["family_direct_evaluations"]
        assert work["family_recursive"] == PLAN["family_recursive_evaluations"]
        assert work["bellman_roots"] == PLAN["bellman_roots"]
        assert work["bellman_nodes"] <= PLAN["bellman_nodes_upper_bound"]
    except BaseException:
        error = traceback.format_exc()
    if observed is not None:
        try:
            after = observe(source, inputs, freeze)
            assert after == observed
            assert identity(source/"SOURCE_FREEZE.json") == freeze_identity
        except BaseException:
            error = (error or "")+traceback.format_exc()
    if "ce_math" in locals():
        work = dict(ce_math.WORK)
    for stream in streams:
        try:
            stream.flush(); os.fsync(stream.fileno()); stream.close()
        except BaseException:
            error = (error or "")+traceback.format_exc()
    result = dict(passed=error is None, cases=0 if checks is None else checks.case_count,
        checks=0 if checks is None else checks.check_count, policy_rows=policy_rows, work=work,
        max_errors={} if checks is None else checks.max_errors,
        main_to_result_ns=time.perf_counter_ns()-start, cpu_to_result_ns=time.process_time_ns()-cpu,
        timing_scope="includes gates and saved-data IO; excludes final result/manifest writes and interpreter startup",
        model_calls=0, optimizer_updates=0, identity_after=after,
        source_before_after_equal=observed is not None and observed == after)
    if error is not None:
        dump(out/"FAILED.json", {"traceback": error})
        sys.stderr.write(error); sys.stderr.flush()
    dump(out/"RESULT.json", result)
    dump(out/"MANIFEST.json", {x.name: identity(x) for x in sorted(out.iterdir()) if x.is_file()})
    print(json.dumps({"passed": result["passed"], "cases": result["cases"], "checks": result["checks"]}), flush=True)
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
