"""One saved-evidence postanalysis. No subprocess, model, array decode, LP or selector."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

START, CPU = time.monotonic(), time.process_time_ns()
BOOT = dict(attempts=0, reserved_bytes=0, seen_bytes=0, complete=0, complete_bytes=0)
INPUTS = {}
PYTHON_FILES = {"post_once.py", "post_io.py", "post_saved.py", "post_runtime.py"}
REFERENCE_HASHES = {
    "interval_math": "d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d",
    "usps_root_core": "97e8e31f23c465a882eac7b1c49484dbcf99b60cfbb3fa4a3eeae9a353eeae9e"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sig(st):
    return tuple(getattr(st, k) for k in
                 ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def initial_read(path, expected):
    need(time.monotonic() - START < 30, "bootstrap_deadline")
    need(path.is_absolute() and path.resolve(strict=True) == path, "bootstrap_canonical_source")
    before = path.lstat()
    size = expected["bytes"]
    need(type(size) is int and 0 < size <= 1 << 20 and before.st_size == size
         and stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "bootstrap_single_link_size")
    need(BOOT["attempts"] < 128 and BOOT["reserved_bytes"] + size + 1 <= 8 << 20, "bootstrap_read_reservation")
    BOOT["attempts"] += 1
    BOOT["reserved_bytes"] += size + 1
    with path.open("rb") as stream:
        need(sig(os.fstat(stream.fileno())) == sig(before), "bootstrap_opened_source")
        raw = stream.read(size + 1)
        BOOT["seen_bytes"] += len(raw)
        need(sig(os.fstat(stream.fileno())) == sig(before), "bootstrap_opened_stable")
    need(len(raw) == size and BOOT["seen_bytes"] <= 8 << 20 and sig(path.lstat()) == sig(before)
         and hashlib.sha256(raw).hexdigest() == expected["sha256"], "bootstrap_complete_hash")
    BOOT["complete"] += 1
    BOOT["complete_bytes"] += len(raw)
    INPUTS[str(path)] = dict(path=str(path), **expected)
    return raw


def module(name, path, raw):
    need(name not in sys.modules, "fresh_postanalysis_module:" + name)
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    exec(compile(raw, str(path), "exec"), value.__dict__)
    return value


def main():
    ap = argparse.ArgumentParser()
    for name in ("source-manifest", "bindings", "output"):
        ap.add_argument("--" + name, type=Path, required=True)
    for name in ("source-manifest-sha256", "bindings-sha256"):
        ap.add_argument("--" + name, required=True)
    a = ap.parse_args()
    io, math, primitive, admitted, runtime = None, None, None, None, None
    record = dict(schema="hepta.usps.fixed-three.root-postanalysis-result.v1", passed=False,
                  analysis_complete=False, errors=[], automatic_retry=False, new_models=0,
                  new_array_decodes=0, new_probability_laws=0, new_gradients=0, new_LP_solves=0)
    try:
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1, "fixed_python_flags")
        manifest_pin = dict(bytes=a.source_manifest.stat().st_size, sha256=a.source_manifest_sha256)
        mf = json.loads(initial_read(a.source_manifest, manifest_pin))
        source_root = a.source_manifest.parent
        need(mf["schema"] == "hepta.usps.root-postanalysis.source-manifest.v1"
             and mf["source_root"] == str(source_root) and set(mf["references"]) == set(REFERENCE_HASHES)
             and {n for n in mf["files"] if n.endswith(".py")} == PYTHON_FILES
             and Path(__file__).resolve(strict=True) == source_root / "post_once.py", "exact_postanalysis_source")
        own = {}
        for n, pin in mf["files"].items():
            need(not Path(n).is_absolute() and ".." not in Path(n).parts, "source_relative_name")
            own[n] = initial_read(source_root / n, pin)
        need(not a.bindings.is_relative_to(source_root), "separate_actual_control_from_frozen_source")
        bindings_pin = dict(bytes=a.bindings.stat().st_size, sha256=a.bindings_sha256)
        b = json.loads(initial_read(a.bindings, bindings_pin))
        need(a.output == Path(b["output"]) and not a.output.is_relative_to(source_root), "fixed_owned_result_path")
        iom = module("post_io", source_root / "post_io.py", own["post_io.py"])
        io = iom.IO(a.output, START, BOOT)
        io.inputs.update(INPUTS)
        saved = module("post_saved", source_root / "post_saved.py", own["post_saved.py"])
        runtime = module("post_runtime", source_root / "post_runtime.py", own["post_runtime.py"])
        admitted = saved.admit(b, io.json)
        prior_root = Path(admitted["source_root"])
        io.tree(source_root, mf["files"] | {"SOURCE_MANIFEST.json": manifest_pin})
        io.tree(prior_root, admitted["source_files"])
        approved = {str(source_root / n) for n in PYTHON_FILES}
        reference_raw = {}
        for name, p in mf["references"].items():
            need(p["sha256"] == REFERENCE_HASHES[name], "fixed_original_interval_and_core")
            reference_raw[name] = io.read(p)
            approved.add(str(Path(p["path"])))
        record["runtime_before"] = runtime.check(io, prior_root, admitted["source_files"], approved)
        for seed, summary in admitted["summaries"].items():
            io.save(seed + "/ORIGINAL_SUMMARY.json", summary)
        projection = {k: v for k, v in admitted.items() if k not in ("summaries", "source_files", "source_freeze")}
        io.save("ADMISSION.json", projection)
        io.save("INPUT_BINDINGS.json", b)
        math = module("interval_math", Path(mf["references"]["interval_math"]["path"]), reference_raw["interval_math"])
        need(math.COUNTS == {} and math._LOG2 is None, "fresh_original_interval_state")
        primitive = iom.PrimitiveBudget(io.check)
        math.COUNTS = primitive
        kernel = module("usps_root_core", Path(mf["references"]["usps_root_core"]["path"]), reference_raw["usps_root_core"])
        streams = {s: io.rows_from(p) for s, p in admitted["streams"].items()}
        record["analysis"] = kernel.execute(streams, admitted["summaries"], io.append, io.check)
        io.close()
        need(set(io.rows) == {str(s) + "/ROOT_MOMENTS.jsonl.gz" for s in (7103, 8207, 9301)}
             and all(n == 2007 for n in io.rows.values()), "all_6021_root_trace_rows_closed")
        record["runtime_after"] = runtime.check(io, prior_root, admitted["source_files"], approved)
        need(record["runtime_before"] == record["runtime_after"], "postanalysis_runtime_unchanged")
        io.closing = True
        io.recheck_inputs()
        io.inventory()
        io.check()
        record.update(passed=True, analysis_complete=True, actual_external_H_job_id=admitted["actual_external_H_job_id"],
                      original_training_H_job_id=admitted["original_training_H_job_id"],
                      retained_H_job_id=admitted["retained_H_job_id"], original_evaluation_cost=admitted["original_closed_cost"],
                      original_physical_work=admitted["original_physical_work"], source_manifest=manifest_pin,
                      actual_bindings=bindings_pin)
    except BaseException:
        record["errors"].append(traceback.format_exc())
    if io is not None:
        io.closing = True
        try:
            io.close()
        except BaseException:
            record["passed"] = False
            record["errors"].append(traceback.format_exc())
        record.update(IO_before_result=io.report(), primitive_work=dict(primitive or {}),
                      primitive_total=primitive.total if primitive is not None else 0,
                      primitive_denied=primitive.denied if primitive is not None else None,
                      wall_before_result_ns=int((time.monotonic() - START) * 1e9),
                      cpu_before_result_ns=time.process_time_ns() - CPU)
        io.save("RESULT.json", record)
        files = io.inventory()
        io.save("MANIFEST.json", files)
        closed = io.inventory()
        io.check()
        final = dict(passed=record["passed"], analysis_complete=record["analysis_complete"],
                     files=len(closed), bytes=sum(p["bytes"] for p in closed.values()),
                     wall_ns=int((time.monotonic() - START) * 1e9), cpu_ns=time.process_time_ns() - CPU,
                     IO=io.report(), result=closed["RESULT.json"])
    else:
        final = dict(passed=False, errors=record["errors"], bootstrap_IO=BOOT,
                     wall_ns=int((time.monotonic() - START) * 1e9), cpu_ns=time.process_time_ns() - CPU)
    need(len(json.dumps(final).encode()) <= 65536, "bounded_final_stdout")
    print(json.dumps(final, sort_keys=True), flush=True)
    if io is not None:
        io.check()
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
