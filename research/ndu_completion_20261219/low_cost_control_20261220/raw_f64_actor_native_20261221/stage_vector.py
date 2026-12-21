"""Fresh owned stage: final ECHILD before publishing any consumable result."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
import traceback

from vector_identity import (HERE, PLAN, closed_bundle, dump, environment, forwarded,
    identity, members, ownership_class, parser, require, space_guard, target_ids, verify)


def child_command(args):
    require(args.role in ("build", "worker") and args.target in target_ids(), "Unplanned stage")
    command = [sys.executable, "-B", str(HERE / ("build_vector.py" if args.role == "build" else "worker_vector.py")),
        *forwarded(args), "--target", args.target, "--output", str(args.output.resolve() / "inner"),
        "--run-root", str(args.run_root.resolve())]
    binding = (args.build, args.build_completion, args.build_completion_sha256)
    require(all(v is None for v in binding) if args.role == "build" else all(v is not None for v in binding),
            "Build receipt arguments belong only to workers")
    if args.role == "worker":
        command += ["--build", str(args.build.resolve()), "--build-completion", str(args.build_completion.resolve()),
                    "--build-completion-sha256", args.build_completion_sha256]
    return command


def main():
    options = parser(__doc__)
    options.add_argument("--role", choices=("build", "worker"), required=True)
    options.add_argument("--target", required=True)
    for name in ("output", "run-root"):
        options.add_argument("--" + name, type=Path, required=True)
    for name in ("build", "build-completion"):
        options.add_argument("--" + name, type=Path)
    options.add_argument("--build-completion-sha256")
    args = options.parse_args()
    output, run = args.output.resolve(), args.run_root.resolve()
    require(run.is_dir() and output == run / "stages" / (args.role + "_" + args.target)
            and not run.is_relative_to(args.hepta_source.resolve()), "Fresh fixed stage location")
    output.mkdir(parents=True, exist_ok=False)
    start, failed, owner = time.monotonic(), False, None
    record = dict(schema="hepta.raw-f64-actor-native.owned-stage.v1", command=sys.argv,
        role=args.role, target_id=args.target, source_freeze_sha256=args.freeze_sha256,
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False, output_complete=False,
        timed_out=None, all_timeout_descendants_termination_guaranteed=False,
        timeout_seconds=PLAN[args.role + "_wait_seconds"],
        timeout_scope="owned child wait; preflight, final byte checks, I/O and cleanup are separate")
    dump(output / "START.json", record)
    with (output / "events.jsonl").open("x", encoding="utf-8") as journal:
        def emit(value):
            journal.write(json.dumps(dict(elapsed_seconds=time.monotonic() - start, **value), sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        try:
            record["runtime"] = environment()
            record["space_before"] = space_guard(run)
            record["identity_before"] = verify(args)
            record["child_command"] = child_command(args)
            owner = ownership_class()(emit)
            owner.prepare()
            with (output / "child.stdout.log").open("xb") as stdout, (output / "child.stderr.log").open("xb") as stderr:
                owner.launch(record["child_command"], stdout, stderr)
                record["timed_out"] = owner.wait_leader(record["timeout_seconds"])
        except BaseException:
            failed = True
            record["failure"] = traceback.format_exc()
            emit(dict(event="stage_failure", failure=record["failure"]))
        if owner is not None and owner.process is not None:
            for name, operation in (("group_termination", owner.terminate_group_once),
                                    ("child_exit_code", owner.reap_leader), ("descendant_cleanup", owner.drain_adopted)):
                try:
                    record[name] = operation()
                except BaseException:
                    failed = True
                    record[name + "_failure"] = traceback.format_exc()
                    emit(dict(event="cleanup_failure", operation=name, failure=record[name + "_failure"]))
            cleanup = record.get("descendant_cleanup", {})
            record["output_complete"] = owner.reaped and cleanup.get("complete") is True
            failed |= (record.get("child_exit_code") != 0 or record["timed_out"] is not False
                       or not record["output_complete"] or cleanup.get("final_waitid") != "ECHILD"
                       or cleanup.get("observed") != [])
        else:
            failed = True
            record["no_new_leader_created"] = True
        try:
            record["identity_after"] = verify(args)
            require(record["identity_after"] == record["identity_before"], "Owned stage source identity changed")
            record["space_after"] = space_guard(run)
            if not failed:
                inner = output / "inner"
                record["child_manifest"], record["child_result"] = identity(inner / "MANIFEST.json"), identity(inner / "RESULT.json")
                closed_bundle(inner, record["child_manifest"]["sha256"])
                result = json.loads((inner / "RESULT.json").read_bytes())
                require(result["schema"] == "hepta.raw-f64-actor-native." + args.role + ".v1"
                        and result["passed"] is True and result["exit_code"] == 0
                        and result["target_id"] == args.target and result["command"] == record["child_command"][2:]
                        and result["source_freeze_sha256"] == args.freeze_sha256
                        and result["identity_before"] == result["identity_after"] == record["identity_before"],
                        "Closed child is not the successful fixed stage")
        except BaseException:
            failed = True
            record["identity_or_child_failure"] = traceback.format_exc()
            emit(dict(event="identity_or_child_failure", failure=record["identity_or_child_failure"]))
        record.update(passed=not failed, exit_code=int(failed), elapsed_seconds=time.monotonic() - start,
                      ended_utc=datetime.now(timezone.utc).isoformat())
        emit(dict(event="owned_stage_final", passed=not failed, output_complete=record["output_complete"]))
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", dict(output_complete=record["output_complete"], files=members(output)))
    print(json.dumps(dict(passed=not failed, exit_code=int(failed), child_exit_code=record.get("child_exit_code"),
                         output_complete=record["output_complete"])), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
