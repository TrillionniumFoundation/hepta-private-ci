"""Create-only ordinary byte copies for the fixed bias experiment; no candidate import."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

TASK_ROOT = Path("/home/qian-qi/.cache/ndu-image-head-weight-proposal-282018167c22-v1")
PARENT = Path("/home/qian-qi/.cache/ndu-rowwise-qplus-law-bridge-282018167c22-v2/frozen_v2")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def identity(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical:" + str(path))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 131072, "source_file")
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_file")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), raw


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def main():
    start = time.perf_counter_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    a = parser.parse_args()
    result = dict(passed=False, candidate_imports=0, array_decodes=0, model_calls=0, copied={}, errors=[])
    made = False
    output = TASK_ROOT / "staging_v1"
    try:
        need(TASK_ROOT.resolve(strict=True) == TASK_ROOT and a.plan == TASK_ROOT / "transport_v1/SOURCE_PLAN.json", "owned_plan")
        pid, raw = identity(a.plan)
        need(pid["sha256"] == a.plan_sha256, "plan_sha256")
        plan = json.loads(raw)
        need(plan["schema"] == "hepta.image-bias-proposal.source-plan.v1", "plan_schema")
        need(identity(Path(__file__))[0] == plan["preparation_entry"], "preparation_source")
        root = TASK_ROOT / "frozen_v1"
        locations = dict(frozen_root=str(root), metadata_output=str(TASK_ROOT / "metadata_v1"),
                         metadata_cache=str(TASK_ROOT / "metadata_cache_v1"), outer_output=str(TASK_ROOT / "run_v1"),
                         outer_cache=str(TASK_ROOT / "outer_cache_v1"), child_cache=str(TASK_ROOT / "child_cache_v1"))
        need(plan["locations"] == locations, "fixed_locations")
        for path in [output, TASK_ROOT / "byte_cache_v1", *(Path(v) for v in locations.values())]:
            need(not path.exists() and not path.is_symlink(), "absent_before_stage:" + str(path))
        need(__debug__ and sys.flags.isolated == sys.flags.no_site == sys.flags.dont_write_bytecode == 1
             and sys.flags.optimize == 0 and sys.pycache_prefix == str(TASK_ROOT / "byte_cache_v1"), "isolated_startup")
        disk = os.statvfs(TASK_ROOT)
        need(disk.f_bavail * disk.f_frsize >= 33554432, "stage_free_32MiB")
        files, origins = plan["files"], plan["origins"]
        need(set(files) == set(origins) and len(files) == 46 and sum(v["bytes"] for v in files.values()) == 231770,
             "fixed_source_extent")
        before, payloads, asts = {}, {}, []
        for name, pin in sorted(files.items()):
            rel, source = Path(name), Path(origins[name])
            need(not rel.is_absolute() and ".." not in rel.parts and str(rel) == name, "relative_member")
            need(source in (TASK_ROOT / rel, PARENT / rel), "exact_origin")
            before[name], payloads[name] = identity(source)
            need(before[name] == pin, "source_pin:" + name)
            if name.endswith(".py"):
                ast.parse(payloads[name].decode("utf-8"), filename=str(source))
                asts.append(name)
        need(len(asts) == 33, "fixed_ast_count")
        output.mkdir()
        made = True
        (TASK_ROOT / "byte_cache_v1").mkdir()
        root.mkdir()
        result["source_before"] = before
        for name, raw in sorted(payloads.items()):
            dest = root / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                need(stream.write(raw) == len(raw), "full_copy_write")
                stream.flush()
                os.fsync(stream.fileno())
            result["copied"][name] = identity(dest)[0]
            need(result["copied"][name] == files[name], "copied_pin:" + name)
        actual = {}
        for path in sorted(root.rglob("*")):
            need(not path.is_symlink() and (path.is_dir() or path.is_file()), "ordinary_copy_tree")
            if path.is_file():
                actual[str(path.relative_to(root))] = identity(path)[0]
        after = {n: identity(Path(origins[n]))[0] for n in files}
        need(after == before == actual and not any((TASK_ROOT / "byte_cache_v1").iterdir()), "source_and_copy_unchanged")
        result.update(passed=True, source_after=after, destination=actual, ast_members=asts,
                      plan_identity=pid, locations=locations, frozen_members=len(actual))
    except BaseException:
        result["errors"].append(traceback.format_exc())
    finally:
        result["wall_before_seal_ns"] = time.perf_counter_ns() - start
        if made:
            save(output / "RESULT.json", result)
            save(output / "MANIFEST.json", {"RESULT.json": identity(output / "RESULT.json")[0]})
        print(json.dumps({k: result.get(k) for k in ("passed", "frozen_members", "candidate_imports", "errors")}), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
