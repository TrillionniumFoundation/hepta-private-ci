"""Read-only prelaunch observations; no candidate module, NumPy, Torch or Owner import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

TASK_ROOT = Path("/home/qian-qi/.cache/ndu-image-head-weight-proposal-282018167c22-v1")


def need(ok, name):
    if not ok:
        raise ValueError(name)


def read(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical_file:" + str(path))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 1048576, "ordinary_bounded_file")
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable_file")
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), raw


def inventory(root):
    need(root.resolve(strict=True) == root, "canonical_source")
    result = {}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink() and (path.is_dir() or path.is_file()), "ordinary_source_tree")
        if path.is_file():
            result[str(path.relative_to(root))] = read(path)[0]
    return result


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    began = time.perf_counter_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("metadata", "science"), required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256", required=True)
    for name in ("freeze-sha256", "publication", "receipt-sha256"):
        parser.add_argument("--" + name)
    a = parser.parse_args()
    report = dict(passed=False, phase=a.phase, candidate_imports=0, arrays_decoded=0, model_calls=0, errors=[])
    output = TASK_ROOT / ("preflight_" + a.phase + "_v1")
    cache = TASK_ROOT / ("preflight_" + a.phase + "_cache_v1")
    made = False
    try:
        need(TASK_ROOT.resolve(strict=True) == TASK_ROOT
             and a.plan == TASK_ROOT / "transport_v1/SOURCE_PLAN.json", "fixed_task_and_plan")
        need(not output.exists() and not output.is_symlink() and not cache.exists() and not cache.is_symlink(), "preflight_absent")
        output.mkdir()
        made = True
        need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == sys.flags.no_site
             == sys.flags.dont_write_bytecode == 1 and sys.pycache_prefix == str(cache), "fixed_startup")
        cache.mkdir()
        pid, raw = read(a.plan)
        need(pid["sha256"] == a.plan_sha256, "plan_sha256")
        plan = json.loads(raw)
        need(plan["schema"] == "hepta.image-bias-proposal.source-plan.v1"
             and read(Path(__file__))[0] == plan["prelaunch_entry"], "prelaunch_source")
        root = Path(plan["locations"]["frozen_root"])
        need(root == TASK_ROOT / "frozen_v1", "fixed_frozen_root")
        actual = inventory(root)
        if a.phase == "metadata":
            need(a.freeze_sha256 is a.publication is a.receipt_sha256 is None
                 and actual == plan["files"] and len(actual) == 46, "metadata_source_set")
            absent = [Path(plan["locations"][k]) for k in ("metadata_output", "metadata_cache")]
            required_free = 33554432
        else:
            fid, raw = read(root / "SOURCE_FREEZE.json")
            f = json.loads(raw)
            need(fid["sha256"] == a.freeze_sha256 and f["schema"] == "hepta.image-bias-proposal.freeze.v1"
                 and f["locations"] == plan["locations"] and f["plan"] == plan["plan"]
                 and f["limits"] == plan["limits"], "science_freeze")
            need(len(f["files"]) == 47 and actual == f["files"] | {"SOURCE_FREEZE.json": fid}
                 and {n: actual[n] for n in plan["files"]} == plan["files"], "exact_science_source_set")
            receipt = TASK_ROOT / "transport_v1/PUBLICATION_RECEIPT.json"
            rid, raw = read(receipt)
            p = json.loads(raw)
            need(rid["sha256"] == a.receipt_sha256 and p["schema"] == "hepta.image-bias-proposal.publication.v1"
                 and p["commit"] == a.publication and len(a.publication) == 40
                 and all(c in "0123456789abcdef" for c in a.publication)
                 and p["files"] == actual and p["source_freeze_sha256"] == a.freeze_sha256
                 and p["all_content_and_blob_equal"] is True and p["actual_ref"]["exit_code"] == 0
                 and p["actual_ref"]["observed_commit"] == a.publication, "actual_publication_receipt")
            report["publication"] = dict(commit=a.publication, receipt=rid, source_freeze=fid)
            absent = [Path(plan["locations"][k]) for k in ("outer_output", "outer_cache", "child_cache")]
            required_free = plan["limits"]["start_free_bytes"]
        for path in absent:
            need(path.parent == TASK_ROOT and not path.exists() and not path.is_symlink(), "target_absent:" + str(path))
        disk = os.statvfs(TASK_ROOT)
        free = disk.f_bavail * disk.f_frsize
        need(free >= required_free and not any(cache.iterdir()), "space_and_empty_cache")
        after = inventory(root)
        need(after == actual and read(a.plan)[0] == pid, "source_and_plan_unchanged")
        report.update(passed=True, plan=pid, source_before=actual, source_after=after,
                      absent=[str(p) for p in absent], free_bytes=free, required_free_bytes=required_free)
    except BaseException:
        report["errors"].append(traceback.format_exc())
    finally:
        report["wall_before_seal_ns"] = time.perf_counter_ns() - began
        if made:
            save(output / "RESULT.json", report)
            save(output / "MANIFEST.json", {"RESULT.json": read(output / "RESULT.json")[0]})
        print(json.dumps({k: report.get(k) for k in ("passed", "phase", "free_bytes", "absent", "errors")}), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
