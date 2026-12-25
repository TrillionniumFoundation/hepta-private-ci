"""Frozen eight-case finite qualification; stdlib only, never a model runner."""
import argparse
from contextlib import ExitStack
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import time
import traceback

PLAN = {
    "cases": 8, "checks": 78,
    "case_order": ["F1_affine", "F2_ce", "F3_recursive", "F4_representation",
                   "F5_projection", "F6_gradient", "F7_partition", "F8_fees"],
    "checks_per_case": {"F1_affine": 10, "F2_ce": 8, "F3_recursive": 11,
                       "F4_representation": 8, "F5_projection": 8,
                       "F6_gradient": 17, "F7_partition": 8, "F8_fees": 8},
    "work": {"physical_atoms": 28, "quadratic_roots": 4, "linear_steps": 5,
             "rational_square_roots": 5, "dual_reference_evaluations": 3},
    "model_calls": 0, "random_draws": 0, "optimizer_updates": 0
}
SOURCES = {"finite_bridge.py", "qualify.py", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json"}
FREEZE_SCHEMA = "hepta.recursive-shared-policy.qualification-freeze.v1"

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def identity(path):
    a = path.lstat()
    require(stat.S_ISREG(a.st_mode), "ordinary nonlink file required: " + str(path))
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block); size += len(block)
    b = path.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    require(all(getattr(a, k) == getattr(b, k) for k in fields) and size == b.st_size,
            "file changed during read: " + str(path))
    return {"bytes": size, "sha256": digest.hexdigest()}

def encode(value):
    if isinstance(value, Fraction):
        return {"numerator": value.numerator, "denominator": value.denominator}
    raise TypeError(type(value).__name__)

def line(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=encode) + "\n"

def write_record(stream, value):
    stream.write(line(value))
    stream.flush()

def dump(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        write_record(stream, value)

def manifest(out, name="MANIFEST.json"):
    members = {p.name: identity(p) for p in sorted(out.iterdir())}
    dump(out / name, {"schema": "hepta.finite-qualification.manifest.v1",
                      "files": members, "excluded": [name]})

def observe(source, freeze, bindings, freeze_sha):
    require(set(p.name for p in source.iterdir()) == SOURCES | {"SOURCE_FREEZE.json"}, "source closure")
    require(set(freeze["files"]) == SOURCES and freeze["plan"] == PLAN, "source/PLAN mismatch")
    require(set(freeze["references"]) == set(bindings["references"]), "reference names")
    result = {"source": {}, "references": {}, "runtime": {}}
    for name in sorted(SOURCES):
        result["source"][name] = identity(source / name)
        require(result["source"][name] == freeze["files"][name], "source identity: " + name)
    result["source"]["SOURCE_FREEZE.json"] = identity(source / "SOURCE_FREEZE.json")
    require(result["source"]["SOURCE_FREEZE.json"]["sha256"] == freeze_sha, "freeze changed")
    for name, ref in freeze["references"].items():
        expected = {k: bindings["references"][name][k] for k in ("bytes", "sha256")}
        require({k: ref[k] for k in expected} == expected, "reference binding: " + name)
        result["references"][name] = identity(Path(ref["path"]))
        require(result["references"][name] == expected, "reference bytes: " + name)
    runtime = freeze["runtime"]
    require(runtime["version"] == list(sys.version_info[:3]), "Python version")
    require(runtime["executable"] == str(Path(sys.executable).resolve()), "Python executable")
    require(runtime["executable"] in runtime["files"], "binary absent from selected runtime pins")
    for path, expected in runtime["files"].items():
        require(Path(path).is_absolute(), "absolute runtime path required")
        result["runtime"][path] = identity(Path(path))
        require(result["runtime"][path] == expected, "runtime identity: " + path)
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--freeze-sha", required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    out = Path(args.output)
    require(out.is_absolute() and source != out.resolve() and source not in out.resolve().parents, "output/source separation")
    out.mkdir()
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    completed, count, before = [], 0, None
    try:
        require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and
                sys.flags.optimize == 0 and __debug__, "required -I -S -B without -O")
        require(not {"sitecustomize", "usercustomize"} & set(sys.modules), "customization module loaded")
        require(re.fullmatch("[0-9a-f]{40}", args.publication) is not None, "publication shape")
        require(re.fullmatch("[0-9a-f]{64}", args.freeze_sha) is not None, "freeze SHA shape")
        require(identity(source / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha, "initial freeze SHA")
        freeze = json.loads((source / "SOURCE_FREEZE.json").read_text())
        bindings = json.loads((source / "SOURCE_BINDINGS.json").read_text())
        require(freeze["schema"] == FREEZE_SCHEMA, "freeze schema")
        require(all(Path(r["path"]).is_absolute() and Path(r["path"]).resolve().parent not in
                    (out.resolve(), *out.resolve().parents) for r in freeze["references"].values()), "output/reference separation")
        before = observe(source, freeze, bindings, args.freeze_sha)
        dump(out / "START.json", {"plan": PLAN, "publication": args.publication, "identity": before})
        sys.path.insert(0, str(source))
        import finite_bridge as core
        require(Path(core.__file__).resolve() == source / "finite_bridge.py", "import location")
        require(tuple(PLAN["case_order"]) == core.NAMES and all(v == 0 for v in core.WORK.values()), "fresh finite module")
        with ExitStack() as stack:
            attempts, cases, checks_out = [stack.enter_context((out / n).open("x", encoding="utf-8", newline="\n"))
                                          for n in ("ATTEMPTS.jsonl", "CASES.jsonl", "CHECKS.jsonl")]
            for name in PLAN["case_order"]:
                write_record(attempts, {"case": name, "input": core.INPUTS[name], "event": "started"})
                payload, checks = core.evaluate(name)
                write_record(cases, {"case": name, "input": core.INPUTS[name], "payload": payload, "checks": checks})
                require(len(checks) == PLAN["checks_per_case"][name], "case check count: " + name)
                for check, actual, expected in checks:
                    passed = actual == expected
                    write_record(checks_out, {"case": name, "check": check, "actual": actual, "expected": expected, "passed": passed})
                    count += 1
                    require(passed, name + "/" + check)
                completed.append(name)
        require(count == PLAN["checks"] and len(completed) == PLAN["cases"], "aggregate count")
        require(core.WORK == PLAN["work"], "arithmetic work count")
        after = observe(source, freeze, bindings, args.freeze_sha)
        require(after == before, "first/last identity")
        dump(out / "RESULT.json", {"passed": True, "plan": PLAN, "completed_cases": completed, "checks": count,
             "work": core.WORK, "identity_before": before, "identity_after": after,
             "wall_ns_before_final_record": time.monotonic_ns()-start,
             "cpu_ns_before_final_record": time.process_time_ns()-cpu})
        manifest(out)
        print(line({"passed": True, "cases": len(completed), "checks": count}), end="", flush=True)
    except BaseException as exc:
        final_observation = None
        if before is not None:
            try:
                final_observation = observe(source, freeze, bindings, args.freeze_sha)
            except BaseException as read_error:
                final_observation = {"observation_error": repr(read_error)}
        try:
            dump(out / "FAILED.json", {"type": type(exc).__name__, "message": str(exc),
                 "traceback": traceback.format_exc(), "completed_cases": completed, "checks_written": count,
                 "identity_before": before, "final_observation": final_observation,
                 "work": dict(core.WORK) if "core" in locals() else None})
            manifest(out, "FAILED_MANIFEST.json" if (out / "MANIFEST.json").exists() else "MANIFEST.json")
        except BaseException as record_error:
            print("Failure-record error: " + repr(record_error), file=sys.stderr, flush=True)
        raise

if __name__ == "__main__":
    main()
