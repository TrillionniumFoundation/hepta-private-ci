"""Serial owned build then 532-call worker; requires a separate real outer terminal."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
OWNER = {"bytes": 7343, "sha256": "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"}
FILES = {"collect.py", "owned_stage.py", "EXECUTION_PROTOCOL_ZH.md"}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def ident(path):
    path = Path(path)
    need(path.is_file() and all(not p.is_symlink() for p in (path, *path.parents)), "Ordinary nonlinked input")
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def load(path):
    return json.loads(Path(path).read_bytes())


def outer_gate(args, plan):
    freeze_path = HERE / "SOURCE_FREEZE.json"
    need(ident(freeze_path)["sha256"] == args.outer_freeze_sha256, "Fixed published execution freeze")
    freeze = load(freeze_path)
    need(freeze["schema"] == "hepta.ordered-f64-actor.execution-freeze.v1"
         and set(freeze["files"]) == FILES and freeze["owner"] == OWNER, "Exact reviewed collector/Owner scope")
    members = {}
    for p in HERE.rglob("*"):
        need(not p.is_symlink() and (p.is_file() or p.is_dir()), "Only ordinary execution sources")
        if p.is_file() and p != freeze_path:
            members[p.relative_to(HERE).as_posix()] = ident(p)
    need(members == freeze["files"], "Exact collector source bytes and no extras")
    science_root = Path(plan["source"])
    science_freeze = science_root / "SOURCE_FREEZE.json"
    need(ident(science_freeze) == freeze["science_freeze"]
         and ident(science_freeze)["sha256"] == args.freeze_sha256, "Exact approved scientific freeze")
    scientific = load(science_freeze)
    science_members = {}
    for p in science_root.rglob("*"):
        need(not p.is_symlink() and (p.is_file() or p.is_dir()), "Only ordinary scientific sources")
        if p.is_file() and p != science_freeze:
            science_members[p.relative_to(science_root).as_posix()] = ident(p)
    need(science_members == scientific["sources"], "Complete source closure before any candidate import")
    for name, expected in scientific["sources"].items():
        p = Path(name)
        need(not p.is_absolute() and ".." not in p.parts and str(p) == name, "Safe source name")
        need(ident(science_root / name) == expected, "Approved actual source before import: " + name)
    need(ident(plan["ownership"]) == OWNER, "Original unchanged ownership helper")
    receipt_path = Path(args.publication_receipt)
    need(ident(receipt_path)["sha256"] == args.publication_receipt_sha256, "Exact parent publication receipt")
    receipt = load(receipt_path)
    need(receipt["schema"] == "hepta.ordered-f64-actor.publication.v1"
         and receipt["publication"] == args.publication
         and receipt["science_freeze"] == ident(science_freeze)
         and receipt["execution_freeze"] == ident(freeze_path)
         and receipt["remote_content_and_git_blobs_verified"] is True
         and receipt["actual_git_ls_remote_exit"] == 0, "Actual pre-execution source publication/readback")
    return dict(execution_sources=members, execution_freeze=ident(freeze_path),
                science_freeze=ident(science_freeze), owner=OWNER, publication_receipt=ident(receipt_path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "freeze-sha256", "outer-freeze-sha256", "publication",
                 "publication-receipt", "publication-receipt-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    plan = load(args.plan)
    outer_before = outer_gate(args, plan)
    need("qualification_common" not in sys.modules and sys.flags.optimize == 0, "Fresh nonoptimized collector")
    sys.path[:0] = [str(HERE), str(Path(plan["source"]).resolve())]
    from qualification_common import PLAN, completed, new_output, require, save, seal, verify
    from owned_stage import run
    plan, frozen, before = verify(args)
    destination = Path(args.output).resolve()
    protected = (HERE, Path(plan["ownership"]), Path(args.plan), Path(args.publication_receipt))
    require(all(not destination.is_relative_to(p.resolve()) and not p.resolve().is_relative_to(destination)
                for p in protected), "Collector output cannot overlap its own sources or control inputs")
    output = new_output(args.output, plan)
    record = dict(schema="hepta.ordered-f64-actor.collector.v1", publication=args.publication,
        scientific_freeze_sha256=args.freeze_sha256, execution_freeze_sha256=args.outer_freeze_sha256,
        passed=False, exit_code=1, automatic_retry=False, stages={},
        external_actual_exit_and_durable_terminal_required=True, identity_before=before,
        outer_identity_before=outer_before, started_unix_ns=time.time_ns())
    save(output / "START.json", record)
    started = time.monotonic_ns()
    try:
        require(shutil.disk_usage(output).free >= PLAN["output_reserve_bytes"], "Actual total evidence reserve")
        spec = importlib.util.spec_from_file_location("ordered_f64_owned", plan["ownership"])
        ownership = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ownership)
        for phase in ("build", "worker"):
            driver = Path(plan["source"]) / ("build_actor.py" if phase == "build" else "worker.py")
            command = [plan["tools"]["python"], "-I", "-B", str(driver),
                "--plan", args.plan, "--freeze-sha256", args.freeze_sha256,
                "--publication", args.publication, "--output", str(output / phase / "inner")]
            if phase == "worker":
                completed(output / "build")
                command += ["--build", str(output / "build")]
            wait = PLAN["build_wait_seconds"] if phase == "build" else PLAN["native_worker_wait_seconds"]
            stage = run(args, plan, output, phase, ownership.Owner, command, wait)
            record["stages"][phase] = dict(passed=stage["passed"],
                actual_popen_wait_return=stage["actual_popen_wait_return"],
                timed_out=stage["timed_out"], result=ident(output / phase / "RESULT.json"),
                manifest=ident(output / phase / "MANIFEST.json"))
            require(stage["passed"] is True and stage["actual_popen_wait_return"] == 0,
                    "First unsuccessful stage stops; no retry or worker after a failed build")
        worker, _ = completed(output / "worker/inner")
        require(worker["state"]["validated_cases"] == 532 and worker["record_rows"] == 1064,
                "Actual completed finite worker, not a planned invocation count")
        record["saved_worker_summary"] = {key: worker[key] for key in
            ("state", "record_rows", "groups", "micro_status", "retained_status", "comparison_counts",
             "parameter_wires", "legacy_equivalence_required", "no_new_fallback_or_generator_execution")}
        # The final owned worker has already reached ECHILD. Everything below
        # reads/hashes bytes and writes evidence; it launches no new subprocess.
        _, _, record["identity_after"] = verify(args)
        record["outer_identity_after"] = outer_gate(args, plan)
        require(record["identity_after"] == before and record["outer_identity_after"] == outer_before,
                "All source/host/retained/publication/Owner bytes unchanged")
        record.update(passed=True, exit_code=0)
    except BaseException:
        record["first_failure"] = traceback.format_exc()
    record.update(ended_unix_ns=time.time_ns(), elapsed_ns=time.monotonic_ns() - started)
    save(output / "RESULT.json", record)
    seal(output, record["passed"])
    print(json.dumps({"passed": record["passed"], "exit_code": record["exit_code"],
                      "stages_completed": list(record["stages"])}), flush=True)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())

