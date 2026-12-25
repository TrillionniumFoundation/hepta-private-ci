"""One explicit export OR saved-array score; the H supervisor supplies OS closure."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback


def bootstrap(request_path, request_sha):
    raw = request_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != request_sha:
        raise ValueError("fixed_request_sha256")
    request = json.loads(raw)
    if request["schema"] != "hepta.stateflag.mnist-request.v1":
        raise ValueError("request_schema")
    root = Path(__file__).resolve().parent
    freeze_raw = (root / "SOURCE_FREEZE.json").read_bytes()
    if hashlib.sha256(freeze_raw).hexdigest() != request["source_freeze_sha256"]:
        raise ValueError("bootstrap_freeze")
    expected = json.loads(freeze_raw)["files"] | {"SOURCE_FREEZE.json": dict(
        bytes=len(freeze_raw), sha256=hashlib.sha256(freeze_raw).hexdigest())}
    actual = {}
    for p in sorted(root.rglob("*")):
        s = p.lstat()
        if stat.S_ISDIR(s.st_mode):
            continue
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
            raise ValueError("bootstrap_ordinary_tree")
        value = p.read_bytes()
        actual[str(p.relative_to(root))] = dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())
    if actual != expected:
        raise ValueError("bootstrap_exact_source_tree")
    sys.path.insert(0, str(root))
    return root, request


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    root, request = bootstrap(args.request, args.request_sha256)
    from eval_evidence import identity, inventory, need, save, save_arrays
    from eval_gate import module_paths, snapshot
    request_identity = identity(args.request)
    need(request_identity["sha256"] == args.request_sha256, "request_identity_after_bootstrap")
    need(__debug__ and sys.flags.optimize == 0 and sys.flags.isolated == 1
         and sys.flags.dont_write_bytecode == 1 and sys.flags.no_site == 0
         and sys.byteorder == "little", "fixed_startup_flags")
    mode = request["mode"]
    need(mode in ("export", "score"), "one_explicit_phase")
    wall = 1800 if mode == "export" else 900
    need(request["wall_seconds"] == wall, "fixed_phase_deadline")
    output, cache = Path(request["output"]), Path(request["cache"])
    old_root, data_root = Path(request["legacy_root"]), Path(request["data"]["root"])
    protected = [root, old_root, data_root, args.request.resolve(), Path(request["source_publication"]["path"])]
    if mode == "score":
        protected.append(Path(request["export"]["root"]))
    for p in (output, cache):
        need(p.is_absolute() and p.resolve(strict=False) == p and not p.exists(), "fresh_canonical_output_cache")
        need(all(p != x and p not in x.parents and x not in p.parents for x in protected), "output_input_separation")
    need(output != cache and output not in cache.parents and cache not in output.parents, "separate_fresh_cache")
    need(sys._xoptions.get("pycache_prefix") == str(cache), "explicit_fresh_pycache")
    free = os.statvfs(output.parent)
    need(free.f_bavail*free.f_frsize >= (2 << 30 if mode == "export" else 128 << 20), "initial_disk_budget")
    output.mkdir(exist_ok=False); cache.mkdir(exist_ok=False)
    result = dict(schema="hepta.stateflag.mnist-run.v1", mode=mode, complete=False,
                  errors=[], io_errors=[], request_sha256=args.request_sha256,
                  request_identity=request_identity,
                  before=None, after=None, before_after_equal=False, science=None)
    log = None
    stage = "initial_evidence"
    def emit(value):
        try:
            log.write(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n")
            log.flush(); os.fsync(log.fileno())
        except BaseException as error:
            result["io_errors"].append(dict(stage=stage, type=type(error).__name__, message=str(error)))
            raise
    def checkpoint():
        need(time.monotonic()-started < wall, "cooperative_phase_deadline")
        free = os.statvfs(output)
        need(free.f_bavail*free.f_frsize >= 64 << 20, "remaining_disk_budget")
        need(not result["io_errors"], "earlier_log_failure")
    try:
        save(output / "REQUEST.json", request)
        log = (output / "EVENTS.jsonl").open("x", encoding="utf-8")
        stage = "input_and_runtime_gates"
        result["before"] = snapshot(root, request)
        save(output / "BEFORE.json", result["before"])
        checkpoint()
        emit(dict(event="all_before_gates_passed", mode=mode))
        if mode == "export":
            sys.path.insert(1, str(old_root / "source"))
            import export_core
            import numpy as np
            with np.load(data_root / "inputs.npz", allow_pickle=False) as source:
                inputs = {k: source[k].copy() for k in source.files}
            stage = "target_blind_export"
            module_paths(root, old_root, mode)
            result["science"] = export_core.run(old_root, output, inputs, emit, checkpoint)
        else:
            import score_core
            stage = "saved_array_score"
            module_paths(root, old_root, mode)
            result["science"] = score_core.run(Path(request["export"]["root"]), data_root / "targets.npz",
                                               output, emit, checkpoint, save, save_arrays)
        checkpoint()
        need(result["science"]["complete"] is True, "complete_phase_result")
    except BaseException as error:
        result["errors"].append(dict(stage=stage, type=type(error).__name__, message=str(error),
                                     traceback=traceback.format_exc()))
    finally:
        stage = "final_identity_and_logs"
        try:
            result["after"] = snapshot(root, request)
            save(output / "AFTER.json", result["after"])
            need(result["before"] is not None and result["after"] == result["before"], "input_source_runtime_unchanged")
            result["before_after_equal"] = True
            module_paths(root, old_root, mode)
            need(identity(args.request) == request_identity, "fixed_request_unchanged")
            need(not any(cache.iterdir()), "fresh_cache_remained_empty")
            checkpoint()
        except BaseException as error:
            result["errors"].append(dict(stage=stage, type=type(error).__name__, message=str(error),
                                         traceback=traceback.format_exc()))
        if log is not None:
            try:
                emit(dict(event="phase_finished", errors=len(result["errors"]), io_errors=len(result["io_errors"])))
            except BaseException:
                pass
            try:
                log.close()
            except BaseException as error:
                result["io_errors"].append(dict(stage="close", type=type(error).__name__, message=str(error)))
        result["complete"] = (not result["errors"] and not result["io_errors"]
                              and result["before_after_equal"] and result["science"] is not None
                              and result["science"].get("complete") is True)
        result["elapsed_before_final_seal_seconds"] = time.monotonic()-started
        save(output / "RUN_RESULT.json", result)
        save(output / "MANIFEST.json", dict(complete=result["complete"], members=inventory(output)))
    need(time.monotonic()-started < wall, "final_seal_deadline")
    print(json.dumps(dict(complete=result["complete"], mode=mode, errors=len(result["errors"]))))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
