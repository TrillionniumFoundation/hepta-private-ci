"""One frozen synthetic qualification only; no actual graph or model arguments."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent

def bootstrap(expected):
    # Only standard-library source admission runs before the pinned loader.
    if not (sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize):
        raise ValueError("Run one fresh Python -I -B process without optimization")
    def raw(path):
        if path.resolve() != path:
            raise ValueError("No symlink source")
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > 262144:
            raise ValueError("Ordinary bounded source")
        keys = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if any(getattr(before, k) != getattr(os.fstat(stream.fileno()), k) for k in keys):
                raise ValueError("Changed opened source")
            data = stream.read(262145)
            if any(getattr(before, k) != getattr(os.fstat(stream.fileno()), k) for k in keys):
                raise ValueError("Changed complete source descriptor")
        after = path.lstat()
        if len(data) != before.st_size or any(getattr(before, k) != getattr(after, k) for k in keys):
            raise ValueError("Changed source")
        return data
    manifest_raw = raw(ROOT / "SOURCE_MANIFEST.json")
    if hashlib.sha256(manifest_raw).hexdigest() != expected:
        raise ValueError("External source manifest SHA256")
    manifest = json.loads(manifest_raw)
    verified_loader = None
    for name in ("qualify_constrained_lp.py", "lp_sources.py"):
        data = raw(ROOT / name)
        if manifest["files"][name] != {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}:
            raise ValueError("Current entry or loader source mismatch")
        if name == "lp_sources.py":
            verified_loader = data
    if "lp_sources" in sys.modules:
        raise ValueError("Fresh loader namespace")
    path = ROOT / "lp_sources.py"
    module = types.ModuleType("lp_sources")
    module.__file__ = str(path)
    sys.modules["lp_sources"] = module
    exec(compile(verified_loader, str(path), "exec"), module.__dict__)
    return module

def run(args):
    os.umask(0o077)
    started = time.monotonic_ns()
    source = bootstrap(args.source_manifest_sha256)
    source.need(len(args.preexecution_commit) == 40
                and all(c in "0123456789abcdef" for c in args.preexecution_commit),
                "Exact prior publication identity")
    context = source.admit(args.source_manifest_sha256)
    modules = source.activate(context)
    Output = modules["lp_evidence"].Output
    output = Output(args.output, (ROOT.parent,))
    canonical = modules["a16_model_types"].canonical
    cases = modules["lp_cases"]
    protocol = source.parse(context["words"]["runtime/PROTOCOL.json"])
    completed, errors, cache = [], [], {}
    def failure(stage, error):
        trace = "".join(traceback.TracebackException.from_exception(
            error, capture_locals=False, max_group_width=sys.maxsize,
            max_group_depth=sys.maxsize).format())
        sys.stderr.write(trace)
        row = {"stage": stage, "type": type(error).__name__}
        errors.append(row)
        try:
            row["original_trace"] = output.write("FAILURE_%03d.original.txt" % len(errors), trace.encode())
        except BaseException:
            traceback.print_exc()
    try:
        for name, raw in sorted(context["words"].items()):
            output.write("source_before/" + name, raw, 262144)
        output.json("SOURCE_IDENTITIES_BEFORE.json", context["identities"])
        output.json("REQUEST.json", {"schema": "a16-constrained-LP-synthetic-request-v1",
                    "source_manifest_sha256": args.source_manifest_sha256,
                    "preexecution_commit": args.preexecution_commit, "argv": sys.argv,
                    "python": sys.version, "automatic_retry": False,
                    "actual_graph_model_media_or_training_inputs": False})
        source.need(list(cases.CASES) == protocol["case_order"] and len(cases.CASES) == 10,
                    "Complete fixed prospective case order")
        for index, name in enumerate(cases.CASES):
            prefix = "cases/%02d_%s/" % (index, name)
            capture = lambda tag, value, p=prefix: output.json(p + tag + ".json", value)
            result = cases.execute(name, modules, cache, capture)
            capture("COMPLETE", {"name": name, "passed": True, "result": result})
            completed.append(name)
    except BaseException as error:
        failure("synthetic_qualification", error)
    finally:
        after = {}
        for name, path in sorted(context["paths"].items()):
            try:
                raw, item = source.read(path)
                after[name] = item
                if raw != context["words"][name]:
                    output.write("source_after_changed/" + name, raw, 262144)
                source.need(raw == context["words"][name] and item == context["identities"][name],
                            "Every source word/stat unchanged")
            except BaseException as error:
                failure("source_postcheck:" + name, error)
        try:
            output.json("SOURCE_IDENTITIES_AFTER.json", after)
            source.postcheck(modules)
        except BaseException as error:
            failure("complete_source_postcheck", error)
    try:
        content = {"schema": "a16-constrained-LP-synthetic-content-v1", "passed": False,
                   "finalization_pending": True, "completed_cases": completed, "failures": errors,
                   "all_cases_passed": not errors and tuple(completed) == cases.CASES,
                   "source_manifest_sha256": args.source_manifest_sha256,
                   "preexecution_commit": args.preexecution_commit,
                   "real_graphs_solved": 0, "model_training_codec_or_rng_executed": False,
                   "elapsed_nanoseconds_before_finalization": time.monotonic_ns() - started}
        terminal = output.finish(content)
        return terminal, canonical
    except BaseException as error:
        output.finalizing = True
        failure("finalization", error)
        try:
            output.json("FINALIZATION_FAILURE.json", {"passed": False, "failures": errors,
                        "complete_original_native_stderr_and_exit_required": True})
        except BaseException:
            traceback.print_exc()
        return {"passed": False, "finalization_complete": False}, canonical

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--preexecution-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result, canonical = run(args)
        sys.stdout.write(canonical(result).decode("ascii"))
        return 0 if result.get("passed") is True and result.get("finalization_complete") is True else 1
    except BaseException as error:
        sys.stderr.write("".join(traceback.TracebackException.from_exception(
            error, capture_locals=False, max_group_width=sys.maxsize,
            max_group_depth=sys.maxsize).format()))
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
