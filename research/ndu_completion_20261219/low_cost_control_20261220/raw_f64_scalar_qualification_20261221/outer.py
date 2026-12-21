"""Fresh ownership wrapper; overall acceptance additionally needs its real caller exit."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode = True
import time
import traceback

from common import (HERE, PLAN, SCALAR, SCALAR_FILES, SOURCES, complete_files, dump, environment,
                    forwarded, identity, members, ownership_class, parser, require, verify)


def publication_gate(args):
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Fixed publication commit required")
    require(args.freeze.resolve() == HERE / "SOURCE_FREEZE.json", "Use the published qualification freeze")
    repo, files = HERE.parents[3], {}
    for base, names in ((HERE, (*SOURCES, "SOURCE_FREEZE.json")), (SCALAR, tuple(SCALAR_FILES))):
        for name in names:
            path = base / name
            relative = str(path.relative_to(repo))
            shown = subprocess.run(["git", "cat-file", "blob", args.publication + ":" + relative],
                                   cwd=repo, capture_output=True, timeout=10, check=False)
            require(shown.returncode == 0, "Publication blob is unavailable: " + relative)
            actual = dict(bytes=len(shown.stdout), sha256=hashlib.sha256(shown.stdout).hexdigest())
            require(actual == identity(path), "Executed source differs from publication: " + relative)
            files[relative] = actual
    return files


def main():
    options = parser(__doc__)
    options.add_argument("--publication", required=True)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    output = args.output.resolve()
    require(not any(output.is_relative_to(p.resolve()) for p in (HERE.parents[3], args.hepta_source, args.abi_root)),
            "Fresh output must be outside repository, compiler and previous qualification")
    output.mkdir(parents=True, exist_ok=False)
    started, failed, owner = time.monotonic(), False, None
    record = dict(schema="hepta.raw-f64-scalar.outer.v1", publication=args.publication, command=sys.argv,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), automatic_retry=False,
        source_freeze_sha256=args.freeze_sha256, output_complete=False, timed_out=None,
        all_timeout_descendants_termination_guaranteed=False, timeout_seconds=PLAN["outer_wait_seconds"],
        timeout_scope="owned driver wait; preflight, bounded cleanup and final hashing/I/O are separate",
        overall_acceptance_requires_real_outer_caller_exit_zero=True)
    dump(output / "START.json", record)
    with (output / "events.jsonl").open("x", encoding="utf-8") as journal:
        def emit(value):
            journal.write(json.dumps(dict(elapsed_seconds=time.monotonic() - started, **value), sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        try:
            environment()
            record["identity_before"] = verify(args)
            record["published_before"] = publication_gate(args)
            (output / "SOURCE_FREEZE.json").write_bytes(args.freeze.read_bytes())
            command = [sys.executable, "-B", str(HERE / "run_scalar.py"), *forwarded(args),
                       "--output", str(output / "qualification")]
            record["driver_command"] = command
            owner = ownership_class()(emit)
            owner.prepare()
            with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
                owner.launch(command, stdout, stderr)
                record["timed_out"] = owner.wait_leader(PLAN["outer_wait_seconds"])
        except BaseException:
            failed = True
            record["failure"] = traceback.format_exc()
            emit(dict(event="outer_failure", failure=record["failure"]))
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
            failed |= (record.get("driver_exit_code") != 0 or record["timed_out"] is not False
                       or not record["output_complete"] or cleanup.get("final_waitid") != "ECHILD"
                       or cleanup.get("observed") != [])
        else:
            failed = True
            record["no_new_leader_created"] = True
        try:
            record["identity_after"] = verify(args)
            record["published_after"] = {name: identity(HERE.parents[3] / name) for name in record["published_before"]}
            record["publication_after_mode"] = "bytes against checked Git blobs; no subprocess after final ECHILD"
            require(record["identity_before"] == record["identity_after"]
                    and record["published_before"] == record["published_after"], "Outer identity drift")
            if not failed:
                root = output / "qualification"
                record["qualification_manifest"] = identity(root / "MANIFEST.json")
                complete_files(root, record["qualification_manifest"]["sha256"])
                inner = json.loads((root / "RESULT.json").read_bytes())
                require(inner["schema"] == "hepta.raw-f64-scalar.driver.v1" and inner["passed"] is True
                        and inner["exit_code"] == 0 and inner["completed"] == ["build", "worker"]
                        and inner["not_started"] == [], "Incomplete scientific driver")
                record["counts"] = inner["counts"]
        except BaseException:
            failed = True
            record["identity_or_inner_failure"] = traceback.format_exc()
            emit(dict(event="identity_or_inner_failure", failure=record["identity_or_inner_failure"]))
        record.update(passed=not failed, exit_code=int(failed), elapsed_seconds=time.monotonic() - started,
                      ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        emit(dict(event="outer_final", passed=not failed, output_complete=record["output_complete"]))
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", dict(output_complete=record["output_complete"], files=members(output)))
    print(json.dumps(dict(passed=not failed, exit_code=int(failed), driver_exit_code=record.get("driver_exit_code"),
                         output_complete=record["output_complete"], counts=record.get("counts"))), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
