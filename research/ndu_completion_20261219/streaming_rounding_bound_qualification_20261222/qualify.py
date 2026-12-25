"""One source-bound, standard-library-only saved-row aggregation qualification."""
import argparse
import ast
import fractions
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/.cache/ndu-scalar-streaming-bound-282018167c22-v1")
SOURCE = ROOT / "source"
OUTPUT = ROOT / "run_v1"
MAX_READ = 8388608
MAX_WRITE = 33554432


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= MAX_READ,
         "bounded_regular_file:" + str(path))
    raw = path.read_bytes(); after = path.lstat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), "stable_read")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), raw


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= MAX_WRITE, "bounded_output_json")
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def inventory(root):
    result = {}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink() and (p.is_file() or p.is_dir()), "ordinary_source_tree")
        if p.is_file():
            result[p.relative_to(root).as_posix()] = read(p)[0]
    return result


def load(name):
    spec = importlib.util.spec_from_file_location(name, SOURCE / (name + ".py"))
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    need(Path(__file__).resolve() == SOURCE / "qualify.py", "fixed_source_location")
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
         and not sys.flags.optimize and __debug__, "isolated_no_site_assertions")
    OUTPUT.mkdir(exist_ok=False)
    began, cpu = time.perf_counter_ns(), time.process_time_ns()
    phases, errors, before, runtime_before, input_before = {}, [], None, None, None
    after = runtime_after = input_after = None
    cases = qualification = None
    def phase(name, action):
        w, c = time.perf_counter_ns(), time.process_time_ns()
        try:
            return action()
        finally:
            phases[name] = dict(wall_ns=time.perf_counter_ns()-w, cpu_ns=time.process_time_ns()-c)
    try:
        before = phase("source_before", lambda: inventory(SOURCE))
        need(before["SOURCE_FREEZE.json"]["sha256"] == args.freeze_sha256, "source_freeze_pin")
        frozen = json.loads((SOURCE / "SOURCE_FREEZE.json").read_bytes())
        need(frozen["schema"] == "hepta.scalar-c.streaming-bound.freeze.v1"
             and before == frozen["files"] | {"SOURCE_FREEZE.json": before["SOURCE_FREEZE.json"]}, "exact_source_closure")
        need(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "publication_record")
        runtime = frozen["runtime"]
        need(sys.executable == runtime["executable"] and sys.version == runtime["python_version"], "fixed_python")
        runtime_paths = dict(python_binary=Path(sys.executable).resolve(), fractions_source=Path(fractions.__file__).resolve())
        runtime_before = {k: read(p)[0] for k, p in runtime_paths.items()}
        for k, p in runtime_paths.items():
            need(str(p) == runtime[k]["path"] and runtime_before[k] == {n: runtime[k][n] for n in ("bytes", "sha256")}, "selected_runtime_pin")
        plan_tree = ast.parse((SOURCE / "finite_cases.py").read_bytes())
        plan = ast.literal_eval(next(n.value for n in plan_tree.body if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "PLAN" for t in n.targets)))
        need(frozen["plan"] == plan, "literal_plan")
        bindings = json.loads((SOURCE / "SOURCE_BINDINGS.json").read_bytes())
        def read_inputs():
            identities, contents = {}, {}
            for role, pin in bindings["inputs"].items():
                identities[role], contents[role] = read(Path(pin["path"]))
                need(identities[role] == {k: pin[k] for k in ("bytes", "sha256")}, "saved_input_pin:" + role)
            return identities, contents
        input_before, contents = phase("input_hash_and_read", read_inputs)
        def parse_inputs():
            complete = [r for line in contents["journal"].splitlines()
                        if (r := json.loads(line))["event"] == "input_complete"]
            ids = json.loads(contents["proposal_inputs"])
            need(len(complete) == len(ids) == 512, "512_saved_rows")
            parsed = []
            for i, (r, origin) in enumerate(zip(complete, ids)):
                need(r["start"] + r["row"] == origin["input_index"] == i and r["id"] == origin["id"]
                     and r["complete"] is True and len(r["qplus_bounds"]) == 2, "saved_row_identity_and_endpoints")
                parsed.append((i, fractions.Fraction(r["actual_reference_TV_upper"]),
                    tuple(fractions.Fraction(q["CE_absolute_upper"]) for q in r["qplus_bounds"])))
            proposal, fixture = json.loads(contents["proposal"]), json.loads(contents["fixture"])
            need(fixture["complete_saved_rows"] == 512 and fixture["source_job"] == bindings["source_job"]
                 and fixture["source_identities"] == {k: input_before[k] for k in ("journal", "proposal")}, "actual_failed_object_binding")
            return tuple(parsed), fractions.Fraction(proposal["LB"]), fixture
        parsed, lower, fixture = phase("parse_saved_rows_once", parse_inputs)
        save(OUTPUT / "START.json", dict(publication=args.publication, freeze=before["SOURCE_FREEZE.json"],
             runtime=runtime_before, inputs=input_before, plan=plan, full_scalar_workflow=False,
             flags={k: getattr(sys.flags, k) for k in ("isolated", "no_site", "dont_write_bytecode", "optimize")}))
        kernel = load("streaming_bounds"); qualification = load("finite_cases"); cases = qualification.Cases()
        phase("synthetic_cases", lambda: qualification.synthetic(kernel, cases))
        phase("saved_case_with_independent_comparison", lambda: qualification.actual(kernel, cases, parsed, lower, fixture))
        need(len(cases.records) == plan["cases"] and cases.checks == plan["checks"]
             and [len(r["checks"]) for r in cases.records] == plan["checks_by_case"]
             and all(r["complete"] for r in cases.records), "complete_declared_cases")
        need("torch" not in sys.modules and "numpy" not in sys.modules, "no_model_libraries")
    except BaseException:
        errors.append(traceback.format_exc())
    finally:
        try:
            need(before is not None and runtime_before is not None and input_before is not None, "initial_bindings_complete")
            after = phase("source_after", lambda: inventory(SOURCE))
            need(after == before, "source_changed")
            runtime_after = phase("runtime_after", lambda: {k: read(p)[0] for k, p in runtime_paths.items()})
            need(runtime_after == runtime_before, "selected_runtime_changed")
            input_after = phase("input_after", lambda: {k: read(Path(p["path"]))[0] for k, p in bindings["inputs"].items()})
            need(input_after == input_before, "saved_inputs_changed")
        except BaseException:
            errors.append(traceback.format_exc())
    records = [] if cases is None else cases.records
    record_id = save(OUTPUT / "CASES.json", records)
    result = dict(schema="hepta.scalar-c.streaming-bound.results.v1", passed=not errors,
        cases=len(records), checks=0 if cases is None else cases.checks, failures=errors,
        records=record_id, source_before=before, runtime_before=runtime_before, input_before=input_before,
        source_after=after, runtime_after=runtime_after, input_after=input_after,
        phases=phases, before_final_output_wall_ns=time.perf_counter_ns()-began,
        before_final_output_cpu_ns=time.process_time_ns()-cpu, MaxRSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        model_calls=0, npz_decodes=0, rng_calls=0, numerical_scope="Only the declared finite algebra and saved-bound aggregation.")
    save(OUTPUT / "RESULT.json", result)
    save(OUTPUT / "MANIFEST.json", {p.name: dict(bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                                   for p in sorted(OUTPUT.iterdir()) if p.is_file()})
    print(json.dumps(dict(passed=result["passed"], cases=result["cases"], checks=result["checks"])), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
