"""Overall ownership gate; its wait deadline excludes preflight and final I/O."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from qualification_common import (HERE, NATIVE, NATIVE_NAMES, PLAN, SOURCES, THREAD_ENV,
                                  dump, forwarded, identity, ownership_class, parser, require, verify)
from stage_receipts import complete_files


def publication_gate(args):
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Published commit required")
    require(args.freeze.resolve() == HERE / "SOURCE_FREEZE.json"
            and args.native_freeze.resolve() == NATIVE / "SOURCE_FREEZE.json", "Use the published source-freeze files")
    repo, files = HERE.parents[3], {}
    for base, names in ((HERE, (*SOURCES, "SOURCE_FREEZE.json")), (NATIVE, (*NATIVE_NAMES, "SOURCE_FREEZE.json"))):
        for name in names:
            path = base / name
            relative = str(path.relative_to(repo))
            shown = subprocess.run(["git", "cat-file", "blob", args.publication + ":" + relative],
                                   cwd=repo, capture_output=True, timeout=10, check=False)
            require(shown.returncode == 0, "Published source object is not locally available: " + relative)
            actual = dict(bytes=len(shown.stdout), sha256=hashlib.sha256(shown.stdout).hexdigest())
            require(actual == identity(path), "Executed source differs from the published blob: " + relative)
            files[relative] = actual
    return files


def main():
    options = parser(__doc__)
    options.add_argument("--publication", required=True)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    output = args.output.resolve()
    require(not any(output.is_relative_to(p) for p in (HERE, NATIVE, args.hepta_source.resolve())), "Separate run output required")
    output.mkdir(parents=True, exist_ok=False)
    started, failed, owner = time.monotonic(), False, None
    record = dict(schema="hepta.quantized-native.overall.v1", publication=args.publication,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), automatic_retry=False,
        output_complete=False, all_timeout_descendants_termination_guaranteed=False,
        timeout_seconds=PLAN["deadlines_seconds"]["overall"],
        timeout_scope="owned run_all leader wait; preflight, cleanup grace and final hashing/I/O are separate",
        original_thread_environment={name: os.environ.get(name) for name in THREAD_ENV})
    os.environ.update(THREAD_ENV)
    record["effective_child_thread_environment"] = {name: os.environ.get(name) for name in THREAD_ENV}
    with (output / "events.jsonl").open("x", encoding="utf-8") as journal:
        def emit(row):
            journal.write(json.dumps(dict(elapsed_seconds=time.monotonic() - started, **row), sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        try:
            record["identity_before"] = verify(args)
            record["published_before"] = publication_gate(args)
            for name, path in (("qualification_SOURCE_FREEZE.json", args.freeze), ("native_SOURCE_FREEZE.json", args.native_freeze)):
                (output / name).write_bytes(path.read_bytes())
            command = [sys.executable, "-B", str(HERE / "run_all.py"), *forwarded(args),
                       "--publication", args.publication, "--output", str(output / "qualification")]
            record["command"] = command
            dump(output / "START.json", record)
            owner = ownership_class()(emit)
            owner.prepare()
            with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
                owner.launch(command, stdout, stderr)
                record["timed_out"] = owner.wait_leader(PLAN["deadlines_seconds"]["overall"])
        except BaseException:
            failed = True
            record["failure"] = traceback.format_exc()
            emit(dict(event="overall_failure", failure=record["failure"]))
        if owner is not None and owner.process is not None:
            for name, action in (("group_termination", owner.terminate_group_once),
                                 ("driver_exit_code", owner.reap_leader), ("descendant_cleanup", owner.drain_adopted)):
                try:
                    record[name] = action()
                except BaseException:
                    failed = True
                    record[name + "_failure"] = traceback.format_exc()
                    emit(dict(event="cleanup_failure", operation=name, failure=record[name + "_failure"]))
            cleanup = record.get("descendant_cleanup", {})
            record["output_complete"] = owner.reaped and cleanup.get("complete") is True
            failed |= (record.get("driver_exit_code") != 0 or record.get("timed_out") is not False
                       or not record["output_complete"] or cleanup.get("final_waitid") != "ECHILD"
                       or cleanup.get("observed") != [])
        else:
            failed = True
            record["no_new_leader_created"] = True
        try:
            record["identity_after"] = verify(args)
            record["published_after"] = {name: identity(HERE.parents[3] / name)
                                         for name in record["published_before"]}
            record["publication_after_mode"] = "rehash against previously checked commit blobs; no post-drain child process"
            require(record["identity_before"] == record["identity_after"]
                    and record["published_before"] == record["published_after"], "Overall input/publication identity changed")
            if not failed:
                complete_files(output / "qualification")
                inner = json.loads((output / "qualification/RESULT.json").read_bytes())
                require(inner["schema"] == "hepta.quantized-native.all-stages.v1" and inner["passed"] is True
                        and inner["exit_code"] == 0 and not inner["not_started"] and len(inner["completed"]) == 55,
                        "Scientific qualification did not complete")
                record["scientific_counts"] = inner["counts"]
                record["qualification_manifest"] = identity(output / "qualification/MANIFEST.json")
        except BaseException:
            failed = True
            record["identity_or_inner_failure"] = traceback.format_exc()
            emit(dict(event="identity_or_inner_failure", failure=record["identity_or_inner_failure"]))
        record.update(passed=not failed, exit_code=int(failed), elapsed_seconds=time.monotonic() - started,
                      ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        emit(dict(event="overall_final", passed=not failed, output_complete=record["output_complete"]))
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", dict(output_complete=record["output_complete"], files={
        str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}))
    print(json.dumps(dict(passed=not failed, exit_code=int(failed), driver_exit_code=record.get("driver_exit_code"),
        output_complete=record["output_complete"], scientific_counts=record.get("scientific_counts"))), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
