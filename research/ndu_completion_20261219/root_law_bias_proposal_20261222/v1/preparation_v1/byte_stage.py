"""Create-only source-byte staging; no candidate, array, model or Owner import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback


def need(ok, code):
    if not ok:
        raise ValueError(code)


def identity(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_source")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "ordinary_single_link_source")
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")), "stable_source")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), raw


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    started = time.perf_counter_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    a = parser.parse_args()
    output, record = None, dict(passed=False, scientific_imports=0, arrays_decoded=0, errors=[])
    try:
        pin, raw = identity(a.plan)
        need(pin["sha256"] == a.plan_sha256, "source_plan_identity")
        plan = json.loads(raw)
        need(plan["schema"] == "hepta.root-law-bias.source-plan.v1", "source_plan_schema")
        locations = plan["locations"]
        run = Path(locations["run_root"])
        root = Path(locations["frozen_root"])
        candidate_output = Path(locations["byte_stage_output"])
        need(run.is_absolute() and not run.exists() and not run.is_symlink()
             and run.parent.resolve(strict=True) == run.parent
             and root.parent == candidate_output.parent == run and root != candidate_output, "new_owned_run_root")
        need(set(plan["copies"]) == set(plan["files"]) and "SOURCE_FREEZE.json" not in plan["files"]
             and "execution/RUNTIME_EXTRA.json" not in plan["files"], "unexecuted_source_set")
        before = {}
        for name, source in plan["copies"].items():
            relative = Path(name)
            need(not relative.is_absolute() and ".." not in relative.parts, "relative_member")
            found, _ = identity(Path(source))
            need(found == plan["files"][name], "original_source:" + name)
            before[name] = found
        run.mkdir()
        candidate_output.mkdir()
        output = candidate_output
        root.mkdir()
        for name, source in plan["copies"].items():
            found, raw = identity(Path(source))
            need(found == before[name], "unchanged_source_before_copy")
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        actual = {str(p.relative_to(root)): identity(p)[0] for p in sorted(root.rglob("*")) if p.is_file()}
        after = {name: identity(Path(source))[0] for name, source in plan["copies"].items()}
        need(actual == before == after == plan["files"] and identity(a.plan)[0] == pin, "complete_stage_readback")
        record.update(passed=True, source_plan=pin, before=before, after=after,
                      target=actual, source_members=len(actual), source_bytes=sum(p["bytes"] for p in actual.values()))
    except BaseException:
        record["errors"].append(traceback.format_exc())
    finally:
        record["wall_before_artifacts_ns"] = time.perf_counter_ns() - started
        if output is not None:
            save(output / "RESULT.json", record)
            save(output / "MANIFEST.json", {"RESULT.json": identity(output / "RESULT.json")[0]})
        print(json.dumps({k: record.get(k) for k in ("passed", "source_members", "source_bytes", "errors")}), flush=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
