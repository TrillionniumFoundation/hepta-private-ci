"""One fresh owned wrapper per stage; consumers also require its actual OS exit."""
import datetime
import json
import os
from pathlib import Path
import sys
import time
import traceback

from qualification_common import (HERE, IDS, NATIVE, PLAN, THREAD_ENV, bound_json, dump,
                                  identity, ownership_class, parser, require, safe_member, verify)
from native_identity import verify_files

SCHEMAS = dict(build="hepta.quantized-native.build.v1", integer="hepta.quantized-native.integer-qualification.v1",
               fixtures="hepta.quantized-native.fixtures.v1", paths="hepta.quantized-native.paths.v1")
DRIVERS = dict(build=NATIVE / "build_native.py", integer=NATIVE / "qualify_native.py",
               fixtures=HERE / "input_fixtures.py", paths=HERE / "path_worker.py")


def complete_files(root, manifest_sha=None, nested=False):
    root = Path(root).resolve()
    path = root / "MANIFEST.json"
    content = (json.loads(path.read_bytes()) if manifest_sha is None else bound_json(path, manifest_sha))
    if nested:
        require(content["output_complete"] is True, "Incomplete artifact manifest")
        content = content["files"]
    require(set(content) == {str(p.relative_to(root)) for p in root.rglob("*")
                            if p.is_file() and p != path}, "Artifact member set changed")
    verify_files(root, content)
    return content


def verify_stage(run_root, entry):
    """Bind closed wrapper, actual dispatch exit, complete inner files and profile."""
    run_root = Path(run_root).resolve()
    completion_path = safe_member(run_root, entry["completion"])
    completed = bound_json(completion_path, entry["completion_sha256"])
    require(completed["wrapper_exit_code"] == 0 and completed["automatic_retry"] is False,
            "Stage wrapper did not actually exit successfully")
    verify_files(completion_path.parent, completed["dispatch_files"])
    stage = safe_member(run_root, entry["stage_manifest"]).parent
    require(identity(stage / "MANIFEST.json")["sha256"] == completed["stage_manifest_sha256"]
            == entry["stage_manifest_sha256"], "Dispatch/owned-stage identity mismatch")
    complete_files(stage, entry["stage_manifest_sha256"], nested=True)
    terminal = json.loads((stage / "RESULT.json").read_bytes())
    require(terminal["schema"] == "hepta.quantized-native.owned-stage.v1" and terminal["passed"] is True
            and terminal["exit_code"] == terminal["driver_exit_code"] == 0 and terminal["timed_out"] is False
            and terminal["output_complete"] is True and terminal["descendant_cleanup"]["complete"] is True
            and terminal["descendant_cleanup"]["final_waitid"] == "ECHILD"
            and terminal["descendant_cleanup"]["observed"] == [], "Owned stage lifecycle did not close")
    require(terminal["spec_sha256"] == completed["dispatch_files"]["SPEC.json"]["sha256"], "Stage spec changed")
    require(terminal["spec"] == json.loads((completion_path.parent / "SPEC.json").read_bytes()), "Stage spec content differs")
    artifact = safe_member(run_root, entry["artifact_manifest"]).parent
    require(str(artifact) == terminal["spec"]["artifact_directory"], "Stage artifact directory changed")
    require(identity(artifact / "MANIFEST.json")["sha256"] == entry["artifact_manifest_sha256"]
            == terminal["inner_manifest_sha256"], "Inner artifact identity mismatch")
    complete_files(artifact, entry["artifact_manifest_sha256"])
    return terminal, json.loads((artifact / "RESULT.json").read_bytes()), artifact


def main():
    options = parser(__doc__)
    options.add_argument("--spec", type=Path, required=True)
    options.add_argument("--spec-sha256", required=True)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    started, failed, owner = time.monotonic(), False, None
    record = dict(schema="hepta.quantized-native.owned-stage.v1", spec_sha256=args.spec_sha256,
                  started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), automatic_retry=False,
                  all_timeout_descendants_termination_guaranteed=False, output_complete=False)
    with (output / "events.jsonl").open("x", encoding="utf-8") as journal:
        def emit(row):
            journal.write(json.dumps(dict(elapsed_seconds=time.monotonic() - started, **row), sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        try:
            record["identity_before"] = verify(args)
            spec = record["spec"] = bound_json(args.spec, args.spec_sha256)
            phase, command = spec["phase"], spec["command"]
            require(phase in DRIVERS and spec["actor_id"] in (*IDS, "all"), "Unknown stage")
            require(command[:2] == [sys.executable, "-B"] and Path(command[2]).resolve() == DRIVERS[phase],
                    "Stage is not the fixed Python driver")
            require(spec["source_freeze_sha256"] == args.freeze_sha256
                    and (spec["actor_id"] == "all") == (phase == "fixtures"), "Stage/spec plan mismatch")
            require(all(os.environ.get(k) == v for k, v in THREAD_ENV.items()), "Fixed child thread environment required")
            deadline = PLAN["deadlines_seconds"][phase]
            record.update(timeout_seconds=deadline, command=command, python_executable=identity(Path(sys.executable).resolve()))
            dump(output / "START.json", record)
            owner = ownership_class()(emit)
            owner.prepare()
            with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
                owner.launch(command, stdout, stderr)
                record["timed_out"] = owner.wait_leader(deadline)
        except BaseException:
            failed = True
            record["failure"] = traceback.format_exc()
            emit(dict(event="stage_failure", failure=record["failure"]))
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
            require(record["identity_before"] == record["identity_after"], "Stage input identity changed")
            if not failed:
                artifact = Path(record["spec"]["artifact_directory"]).resolve()
                files = complete_files(artifact)
                inner = json.loads((artifact / "RESULT.json").read_bytes())
                require(inner["schema"] == SCHEMAS[record["spec"]["phase"]] and inner["passed"] is True
                        and inner["exit_code"] == 0, "Inner stage did not pass")
                record["inner_manifest_sha256"] = identity(artifact / "MANIFEST.json")["sha256"]
                record["inner_result"] = files["RESULT.json"]
        except BaseException:
            failed = True
            record["identity_or_inner_failure"] = traceback.format_exc()
            emit(dict(event="identity_or_inner_failure", failure=record["identity_or_inner_failure"]))
        record.update(passed=not failed, exit_code=int(failed), elapsed_seconds=time.monotonic() - started,
                      ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        emit(dict(event="owned_stage_final", passed=not failed, output_complete=record["output_complete"]))
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", dict(output_complete=record["output_complete"], files={
        str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}))
    print(json.dumps(dict(passed=not failed, driver_exit_code=record.get("driver_exit_code"),
                         output_complete=record["output_complete"])), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
