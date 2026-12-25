"""Three synthetic clock cases only; no child, model, ACT or WSP replay."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import traceback


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    success = False
    result = {"schema": "hepta.launch-gate.synthetic-result.v1", "passed": False,
              "real_Popen_calls": 0, "legacy_10_plus_4_repeated": 0, "cases": []}
    try:
        here = Path(__file__).resolve().parent
        raw = (here / "EXECUTOR_MANIFEST.json").read_bytes()
        if pin(raw)["sha256"] != args.manifest_sha256:
            raise ValueError("Executor manifest differs")
        members = json.loads(raw)["files"]
        found = {str(p.relative_to(here)) for p in here.rglob("*") if p.is_file()}
        if found != set(members) | {"EXECUTOR_MANIFEST.json"}:
            raise ValueError("Complete source set differs")
        for name, identity in members.items():
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Invalid relative member")
            if (here / name).is_symlink() or pin((here / name).read_bytes()) != identity:
                raise ValueError("Source member differs")
        if not sys.dont_write_bytecode or not sys.flags.isolated or not sys.flags.no_site:
            raise ValueError("The isolated child must use -I -S -B")
        save(args.output / "ADMISSION.json", {"manifest_sha256": args.manifest_sha256,
             "members": members, "imported_science": False})
        spec = importlib.util.spec_from_file_location("retention_executor_v2", here / "execute_once.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cases = (("positive_before_io_then_expired", 29.0, 31.0, 0),
                 ("remaining_positive", 29.0, 29.75, 1),
                 ("exact_deadline_boundary", 29.0, 30.0, 0))
        for index, (name, before, after, expected_calls) in enumerate(cases):
            save(args.output / (str(index) + ".INTENT.json"),
                 {"name": name, "deadline": 30.0, "before_io": before,
                  "after_io": after, "expected_launcher_calls": expected_calls})
            now = before
            calls = []
            clock_reads = []

            def clock():
                clock_reads.append(now)
                return now

            def launch():
                calls.append({"observed_now": now})
                return "fake_child_only"

            initial_remaining = 30.0 - clock()
            now = after  # Fixed simulation of intent/fsync/file-open time; no sleep.
            returned, error = None, None
            try:
                returned = module.launch_before_deadline(30.0, clock, launch)
            except TimeoutError as caught:
                error = {"type": type(caught).__name__, "message": str(caught)}
            observed = {"name": name, "initial_remaining": initial_remaining,
                        "clock_reads": clock_reads, "launcher_calls": calls,
                        "returned": returned, "error": error}
            save(args.output / (str(index) + ".RETURNED.json"), observed)
            if initial_remaining <= 0 or clock_reads != [before, after]:
                raise AssertionError("The positive initial admission and late clock were not exercised")
            if len(calls) != expected_calls or (error is None) != bool(expected_calls):
                raise AssertionError("The late admission decision differs")
            if returned != ("fake_child_only" if expected_calls else None):
                raise AssertionError("The launcher result differs")
            result["cases"].append(observed)
        result["passed"] = success = True
    except BaseException as error:
        result.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        save(args.output / "RESULT.json", result)
        save(args.output / "FILE_MANIFEST.json", {"files": {
            str(p.relative_to(args.output)): pin(p.read_bytes())
            for p in sorted(args.output.rglob("*")) if p.is_file()}})
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
