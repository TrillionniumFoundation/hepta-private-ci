"""Pinned finite virtual-module qualification; does not import Torch."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys
import time
import traceback

def identity(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError("ordinary_single_link_input")
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode and
            sys.flags.optimize == 0 and __debug__ and "sitecustomize" not in sys.modules and
            "usercustomize" not in sys.modules):
        raise ValueError("isolated_no_site_runtime")
    raw = args.freeze.read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.freeze_sha256:
        raise ValueError("freeze_identity")
    freeze = json.loads(raw)
    if Path(sys.executable).resolve(strict=True) != Path(freeze["python"]["path"]):
        raise ValueError("python_path")
    if identity(Path(freeze["python"]["path"])) != freeze["python"]["identity"]:
        raise ValueError("python_identity")
    if len(args.publication) != 40 or any(x not in "0123456789abcdef" for x in args.publication):
        raise ValueError("publication_format_only")
    before = {name: identity(Path(item["path"])) for name, item in freeze["files"].items()}
    if any(before[name] != item["identity"] for name, item in freeze["files"].items()):
        raise ValueError("fixed_input_identity")
    args.output.mkdir(exist_ok=False)
    summary = {"source_publication": args.publication, "freeze_sha256": args.freeze_sha256,
               "identities_before": before, "runtime": freeze["python"],
               "scope": "18 finite guard fixtures; no actual Torch/model readiness"}
    failure = None
    try:
        sys.argv = [freeze["files"]["test"]["path"], "--candidate",
                    freeze["files"]["candidate"]["path"], "--official-torch-source",
                    str(Path(freeze["files"]["official_init"]["path"]).parent),
                    "--output", str(args.output / "test")]
        runpy.run_path(freeze["files"]["test"]["path"], run_name="__main__")
        summary["test_result"] = json.loads((args.output / "test/RESULT.json").read_text())
        if not summary["test_result"]["passed"] or summary["test_result"]["accepts"] != 3 or summary["test_result"]["refusals"] != 15:
            raise ValueError("declared_18_case_outcome")
        if "torch" in sys.modules:
            raise ValueError("unexpected_torch_import")
    except BaseException:
        failure = traceback.format_exc()
    after = {name: identity(Path(item["path"])) for name, item in freeze["files"].items()}
    python_same = identity(Path(freeze["python"]["path"])) == freeze["python"]["identity"]
    summary.update(identities_after=after, inputs_unchanged=before == after,
                   python_unchanged=python_same,
                   passed=failure is None and before == after and python_same, traceback=failure,
                   measured_window="gate start through test and final identity read; excludes SUMMARY write",
                   wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu)
    with (args.output / "SUMMARY.json").open("x") as stream:
        stream.write(json.dumps(summary, sort_keys=True)+"\n"); stream.flush(); os.fsync(stream.fileno())
    if not summary["passed"] or not summary["python_unchanged"]:
        raise RuntimeError("finite_guard_qualification_failed")

if __name__ == "__main__":
    main()
