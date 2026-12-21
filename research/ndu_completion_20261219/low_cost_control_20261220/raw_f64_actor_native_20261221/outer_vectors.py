"""One fresh raw96 qualification owner; real caller exit remains a final gate."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from vector_identity import (HERE, HELPER, OWNER, PLAN, SAVED, SOURCES, bound_json, closed_bundle,
    dump, environment, forwarded, identity, members, ownership_class, parser, require,
    space_guard, target_ids, verify)


def publication_gate(args):
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication),
            "Exact prior publication commit required")
    require(args.freeze.resolve() == HERE / "SOURCE_FREEZE.json", "Use the complete published source freeze")
    repo, result = HERE.parents[3], {}
    paths = [HERE / name for name in (*SOURCES, "SOURCE_FREEZE.json")] + [HELPER, OWNER]
    for path in paths:
        name = str(path.relative_to(repo))
        shown = subprocess.run(["git", "cat-file", "blob", args.publication + ":" + name],
                               cwd=repo, capture_output=True, timeout=10, check=False)
        require(shown.returncode == 0, "Publication blob unavailable: " + name)
        value = dict(bytes=len(shown.stdout), sha256=hashlib.sha256(shown.stdout).hexdigest())
        require(value == identity(path), "Executed source differs from prepublication: " + name)
        result[name] = value
    require(len(result) == 21, "Complete 18-source, freeze and two-helper publication set")
    return result


def inspect_closed_driver(args, root, source_identity):
    manifest = identity(root / "MANIFEST.json")
    closed_bundle(root, manifest["sha256"])
    driver = json.loads((root / "RESULT.json").read_bytes())
    sequence = [[role, name] for name in target_ids() for role in ("build", "worker")]
    require(driver["schema"] == "hepta.raw-f64-actor-native.driver.v1" and driver["passed"] is True
            and driver["exit_code"] == 0 and driver["completed"] == driver["attempted"] == sequence
            and driver["not_started"] == [] and driver["source_freeze_sha256"] == args.freeze_sha256
            and driver["plan"] == PLAN and driver["identity_before"] == driver["identity_after"] == source_identity
            and set(driver["targets"]) == set(target_ids())
            and set(driver["caller_receipts"]) == {role + "_" + name for role, name in sequence},
            "Whole scientific driver did not close the prescribed targets")
    counts = dict(builds=0, build_api_calls=0, workers=0, calls_attempted=0, calls_returned=0, calls_verified=0,
        diagnostic_calls=0, actor_calls=0, successes=0, declared_refusals=0, trace_rows=0, actor_linear_macs=0)
    statuses, groups, ffi_ns = Counter(), Counter(), Counter()
    for role, name in sequence:
        stage, completion = root / "stages" / (role + "_" + name), root / "completions" / (role + "_" + name + ".json")
        require(identity(completion) == driver["caller_receipts"][role + "_" + name], "Caller receipt drift")
        caller = bound_json(completion, driver["caller_receipts"][role + "_" + name]["sha256"])
        require(caller["schema"] == "hepta.raw-f64-actor-native.stage-caller.v1" and caller["passed"] is True
                and caller["actual_exit_code"] == 0 and caller["timed_out"] is False and caller["role"] == role
                and caller["target_id"] == name and caller["source_freeze_sha256"] == args.freeze_sha256
                and caller["stage_directory"] == str(stage) and caller["child_directory"] == str(stage / "inner"),
                "Missing actual successful stage wait")
        for stream in ("stdout", "stderr"):
            require(identity(root / "logs" / (role + "_" + name + "." + stream + ".log")) == caller[stream],
                    "Closed caller log differs")
        closed_bundle(stage, caller["stage_manifest"]["sha256"])
        require(identity(stage / "MANIFEST.json") == caller["stage_manifest"]
                and identity(stage / "RESULT.json") == caller["stage_result"], "Stage full identity differs")
        terminal = json.loads((stage / "RESULT.json").read_bytes())
        cleanup = terminal["descendant_cleanup"]
        require(terminal["schema"] == "hepta.raw-f64-actor-native.owned-stage.v1"
                and terminal["role"] == role and terminal["target_id"] == name and terminal["passed"] is True
                and terminal["output_complete"] is True and terminal["exit_code"] == terminal["child_exit_code"] == 0
                and terminal["timed_out"] is False and cleanup["complete"] is True
                and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == []
                and terminal["source_freeze_sha256"] == args.freeze_sha256
                and terminal["identity_before"] == terminal["identity_after"] == source_identity,
                "One target owner did not close")
        inner = stage / "inner"
        closed_bundle(inner, caller["child_manifest"]["sha256"])
        require(identity(inner / "MANIFEST.json") == caller["child_manifest"] == terminal["child_manifest"]
                and identity(inner / "RESULT.json") == caller["child_result"] == terminal["child_result"],
                "Inner scientific binding differs")
        result = json.loads((inner / "RESULT.json").read_bytes())
        require(result["passed"] is True and result["exit_code"] == 0 and result["target_id"] == name
                and result["target"] == driver["targets"][name]
                and result["schema"] == "hepta.raw-f64-actor-native." + role + ".v1"
                and result["source_freeze_sha256"] == args.freeze_sha256
                and result["identity_before"] == result["identity_after"] == source_identity,
                "Inner scientific identity differs")
        if role == "build":
            require(result["build_api_calls"] == 2, "Missing object/shared build")
            counts["builds"] += 1
            counts["build_api_calls"] += result["build_api_calls"]
            continue
        number, success = result["calls_verified"], result["status_counts"]["0"]
        kind, arm = result["target"]["kind"], result["target"]["arm"]
        planned = (1319 if arm == "blind" else 1353) if kind == "diagnostic" else (1321 if arm == "blind" else 1355)
        require(result["calls_attempted"] == result["calls_returned"] == number == planned
                and result["trace_rows"] == 2 * number
                and sum(result["status_counts"].values()) == sum(result["group_counts"].values()) == number
                and result["status_counts"] == result["expected_status_counts"]
                and result["group_counts"] == result["expected_group_counts"]
                and result["verified_actor_linear_macs"] == 288 * success * int(kind == "actor"),
                "Closed target inventory differs")
        counts["workers"] += 1
        for key in ("calls_attempted", "calls_returned", "calls_verified", "trace_rows"):
            counts[key] += result[key]
        counts[kind + "_calls"] += number
        counts["successes"] += success
        counts["declared_refusals"] += number - success
        counts["actor_linear_macs"] += result["verified_actor_linear_macs"]
        statuses.update(result["status_counts"])
        groups.update(result["group_counts"])
        ffi_ns.update(result["ffi_wall_ns_by_status"])
    expected = dict(builds=24, build_api_calls=48, workers=24, calls_attempted=32236, calls_returned=32236,
        calls_verified=32236, diagnostic_calls=8050, actor_calls=24186, successes=8496,
        declared_refusals=23740, trace_rows=64472, actor_linear_macs=1835136)
    require(counts == driver["counts"] == expected and dict(statuses) == driver["status_counts"] == PLAN["status_counts"]
            and dict(groups) == driver["group_counts"] and dict(ffi_ns) == driver["ffi_wall_ns_by_status"],
            "Independent saved-stage rollup differs from driver/plan")
    return dict(manifest=manifest, result=identity(root / "RESULT.json"), counts=counts,
                status_counts=dict(statuses), group_counts=dict(groups), ffi_wall_ns_by_status=dict(ffi_ns))


def main():
    options = parser(__doc__)
    options.add_argument("--publication", required=True)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    output = args.output.resolve()
    protected = (HERE.parents[3], args.hepta_source, args.profiles, *(getattr(args, name) for name in SAVED))
    require(not any(output.is_relative_to(path.resolve()) for path in protected), "Fresh outer outside all inputs")
    output.mkdir(parents=True, exist_ok=False)
    start, failed, owner = time.monotonic(), False, None
    record = dict(schema="hepta.raw-f64-actor-native.overall.v1", command=sys.argv, publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, started_utc=datetime.now(timezone.utc).isoformat(),
        automatic_retry=False, timed_out=None, output_complete=False,
        all_timeout_descendants_termination_guaranteed=False, timeout_seconds=PLAN["driver_wait_seconds"],
        timeout_scope="owned driver wait; preflight, final hashing/I/O and bounded cleanup are separate",
        overall_acceptance_requires_real_outer_caller_exit_zero=True)
    dump(output / "START.json", record)
    with (output / "events.jsonl").open("x", encoding="utf-8") as journal:
        def emit(value):
            journal.write(json.dumps(dict(elapsed_seconds=time.monotonic() - start, **value), sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        try:
            record["runtime"] = environment()
            record["space_before"] = space_guard(output, initial=True)
            record["identity_before"] = verify(args)
            record["published_before"] = publication_gate(args)
            with (output / "SOURCE_FREEZE.json").open("xb") as stream:
                stream.write(args.freeze.read_bytes())
            record["driver_command"] = [sys.executable, "-B", str(HERE / "run_vectors.py"), *forwarded(args),
                                        "--output", str(output / "qualification")]
            owner = ownership_class()(emit)
            owner.prepare()
            with (output / "stdout.log").open("xb") as stdout, (output / "stderr.log").open("xb") as stderr:
                owner.launch(record["driver_command"], stdout, stderr)
                record["timed_out"] = owner.wait_leader(PLAN["driver_wait_seconds"])
        except BaseException:
            failed = True
            record["failure"] = traceback.format_exc()
            emit(dict(event="outer_failure", failure=record["failure"]))
        if owner is not None and owner.process is not None:
            for name, operation in (("group_termination", owner.terminate_group_once),
                                    ("driver_exit_code", owner.reap_leader), ("descendant_cleanup", owner.drain_adopted)):
                try:
                    record[name] = operation()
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
                    and record["published_before"] == record["published_after"], "Outer identity changed")
            if not failed:
                record["scientific"] = inspect_closed_driver(args, output / "qualification", record["identity_before"])
            record["space_after"] = space_guard(output)
        except BaseException:
            failed = True
            record["identity_or_driver_failure"] = traceback.format_exc()
            emit(dict(event="identity_or_driver_failure", failure=record["identity_or_driver_failure"]))
        record.update(passed=not failed, exit_code=int(failed), elapsed_seconds=time.monotonic() - start,
                      ended_utc=datetime.now(timezone.utc).isoformat())
        emit(dict(event="outer_final", passed=not failed, output_complete=record["output_complete"]))
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", dict(output_complete=record["output_complete"], files=members(output)))
    print(json.dumps(dict(passed=not failed, exit_code=int(failed), driver_exit_code=record.get("driver_exit_code"),
                         output_complete=record["output_complete"], counts=record.get("scientific", {}).get("counts"))), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
