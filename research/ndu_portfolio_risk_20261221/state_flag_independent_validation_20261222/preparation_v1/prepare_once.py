"""Prepare the fixed official test set once after the adapter qualification."""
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


def require(ok, name):
    if not bool(ok):
        raise ValueError(name)


def identity(path):
    path = Path(path)
    a = path.lstat()
    require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "ordinary_single_link")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    b = path.lstat()
    require(all(getattr(a, k) == getattr(b, k) for k in
                ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "changed_input")
    return dict(bytes=b.st_size, sha256=h.hexdigest())


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    args = parser.parse_args()
    raw = args.plan.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.plan_sha256, "fixed_plan_bytes")
    plan = json.loads(raw)
    require(plan["schema"] == "hepta.mnist-test.prepare-plan.v1", "plan_schema")
    out, evidence, cache = [Path(plan[k]) for k in ("output", "evidence", "pycache")]
    require(all(p.is_absolute() and p.resolve(strict=False) == p and not p.exists()
                for p in (out, evidence, cache)), "fresh_canonical_output_paths")
    require(all(a != b and a not in b.parents and b not in a.parents
                for a, b in ((out, evidence), (out, cache), (evidence, cache))), "separate_outputs")
    evidence.mkdir(); cache.mkdir()
    result = dict(complete=False, model_forward_calls=0, training_updates=0, errors=[])
    expected = None
    try:
        require(sys.version_info[:3] == (3, 14, 4) and sys.byteorder == "little"
                and sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
                and not sys.flags.optimize and sys.pycache_prefix == str(cache), "fixed_interpreter_flags")
        require(not any(cache.iterdir()), "initial_empty_cache")
        expected = {str(args.plan): dict(bytes=len(raw), sha256=args.plan_sha256),
                    str(Path(__file__).resolve()): plan["wrapper"]}
        for role in ("adapter", "runtime", "images", "labels", "qualification", "actual_qualification"):
            row = plan[role]; path = Path(row["path"])
            require(path.is_absolute() and path.resolve(strict=True) == path, "canonical_input")
            require(all(p != path and p not in path.parents for p in (out, evidence, cache)), "input_output_separation")
            pin = {k: row[k] for k in ("bytes", "sha256")}
            require(identity(path) == pin, "fixed_role:" + role)
            expected[str(path)] = pin
        runtime = json.loads(Path(plan["runtime"]["path"]).read_bytes())
        require(runtime["version"] == [3, 14, 4] and runtime["numpy_version"] == "2.3.5"
                and str(Path(sys.executable).resolve()) == runtime["executable"], "measured_runtime")
        for path, pin in runtime["files"].items():
            require(path not in expected or expected[path] == pin, "runtime_pin_conflict")
            expected[path] = pin
        before = {path: identity(path) for path in sorted(expected)}
        require(before == expected, "all_identities_before")
        save(evidence / "BEFORE.json", before)
        qualified = json.loads(Path(plan["qualification"]["path"]).read_bytes())
        actual = json.loads(Path(plan["actual_qualification"]["path"]).read_bytes())
        require(qualified["passed"] is True and qualified["actual_cases"] == 19
                and qualified["actual_checks"] == 31 and qualified["identities_before_after_equal"] is True,
                "qualified_fixed_adapter")
        require(actual["job_id"] == "1a2a25f7117-d253-120a2" and actual["state"] == "succeeded"
                and actual["exit_code"] == 0 and actual["both_eof"] is True
                and all(actual[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")),
                "root_verified_actual_qualification_projection")
        sys.path.append(runtime["numpy_site"])
        spec = importlib.util.spec_from_file_location("fixed_mnist_adapter", plan["adapter"]["path"])
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        result["prepared"] = adapter.prepare(Path(plan["images"]["path"]), Path(plan["labels"]["path"]), out)
        require(result["prepared"]["complete"] is True and result["prepared"]["count"] == 10000,
                "complete_all_test_rows")
        result["complete"] = True
    except BaseException as error:
        result["errors"].append(dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        if expected is not None:
            try:
                after = {path: identity(path) for path in sorted(expected)}
                save(evidence / "AFTER.json", after)
                require(after == expected and not any(cache.iterdir()), "unchanged_inputs_empty_cache")
                result["identities_before_after_equal"] = True
            except BaseException as error:
                result["errors"].append(dict(stage="after", type=type(error).__name__, message=str(error)))
        result["complete"] = result["complete"] and not result["errors"]
        result["elapsed_before_final_record_seconds"] = time.monotonic() - start
        result["plan_sha256"] = args.plan_sha256
        save(evidence / "RESULT.json", result)
        save(evidence / "MANIFEST.json", dict(complete=result["complete"],
             members={p.name: identity(p) for p in sorted(evidence.iterdir())}))
    print(json.dumps(dict(complete=result["complete"], count=10000 if result["complete"] else None)), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
