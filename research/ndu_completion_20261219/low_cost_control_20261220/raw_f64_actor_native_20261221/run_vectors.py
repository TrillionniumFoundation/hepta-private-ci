"""Fixed 24-target build/worker pairs; actual wrapper wait before any consumer."""
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace

from stage_vector import child_command
from vector_identity import (HERE, PLAN, closed_bundle, dump, environment, forwarded,
    identity, members, parser, require, space_guard, target_ids, target_spec, verify)


def main():
    options = parser(__doc__)
    options.add_argument("--output", type=Path, required=True)
    args = options.parse_args()
    output = args.output.resolve()
    require(not output.is_relative_to(args.hepta_source.resolve()), "Scientific run outside compiler")
    output.mkdir(parents=True, exist_ok=False)
    for name in ("logs", "completions", "stages"):
        (output / name).mkdir(exist_ok=False)
    start, code = time.monotonic(), 1
    sequence = [[role, name] for name in target_ids() for role in ("build", "worker")]
    record = dict(schema="hepta.raw-f64-actor-native.driver.v1", command=sys.argv,
        started_utc=datetime.now(timezone.utc).isoformat(), source_freeze_sha256=args.freeze_sha256,
        plan=PLAN, attempted=[], completed=[], automatic_retry=False,
        counts_scope="closed successful stages only; partial failures remain in originals",
        counts=dict(builds=0, build_api_calls=0, workers=0, calls_attempted=0, calls_returned=0, calls_verified=0,
            diagnostic_calls=0, actor_calls=0, successes=0, declared_refusals=0, trace_rows=0, actor_linear_macs=0),
        targets={}, caller_receipts={})
    statuses, groups, ffi_ns = Counter(), Counter(), Counter()
    with (output / "events.jsonl").open("x", encoding="utf-8") as journal:
        def emit(value):
            journal.write(json.dumps(dict(elapsed_seconds=time.monotonic() - start, **value), sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())

        def stage(role, target):
            name, stage_dir = target["id"], output / "stages" / (role + "_" + target["id"])
            completion = output / "completions" / (role + "_" + name + ".json")
            request = SimpleNamespace(**{**vars(args), "role": role, "target": name, "output": stage_dir,
                "run_root": output, "build": None, "build_completion": None, "build_completion_sha256": None})
            command = [sys.executable, "-B", str(HERE / "stage_vector.py"), *forwarded(args),
                "--role", role, "--target", name, "--output", str(stage_dir), "--run-root", str(output)]
            if role == "worker":
                request.build = output / "stages" / ("build_" + name) / "inner"
                request.build_completion = output / "completions" / ("build_" + name + ".json")
                request.build_completion_sha256 = record["caller_receipts"]["build_" + name]["sha256"]
                command += ["--build", str(request.build), "--build-completion", str(request.build_completion),
                            "--build-completion-sha256", request.build_completion_sha256]
            child = child_command(request)
            logs = {k: output / "logs" / (role + "_" + name + "." + k + ".log") for k in ("stdout", "stderr")}
            caller = dict(schema="hepta.raw-f64-actor-native.stage-caller.v1", role=role, target_id=name,
                command=command, source_freeze_sha256=args.freeze_sha256, stage_directory=str(stage_dir),
                child_directory=str(stage_dir / "inner"), automatic_retry=False, actual_exit_code=None,
                timed_out=None, passed=False, wait_timeout_seconds=None,
                timeout_scope="owned child wait in stage; dispatch Popen.wait has no separate timeout")
            record["attempted"].append([role, name])
            emit(dict(event="stage_started", role=role, target_id=name, command=command))
            started = time.monotonic()
            result = None
            try:
                with logs["stdout"].open("xb") as stdout, logs["stderr"].open("xb") as stderr:
                    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
                    caller["pid_from_popen"] = process.pid
                    caller["actual_exit_code"] = process.wait()
                caller.update({k: identity(p) for k, p in logs.items()})
                for key, filename in (("stage_manifest", stage_dir / "MANIFEST.json"), ("stage_result", stage_dir / "RESULT.json"),
                    ("child_manifest", stage_dir / "inner/MANIFEST.json"), ("child_result", stage_dir / "inner/RESULT.json")):
                    if filename.is_file():
                        caller[key] = identity(filename)
                require(caller["actual_exit_code"] == 0, "Owned wrapper actual exit is nonzero")
                closed_bundle(stage_dir, caller["stage_manifest"]["sha256"])
                terminal = json.loads((stage_dir / "RESULT.json").read_bytes())
                caller["timed_out"] = terminal["timed_out"]
                cleanup = terminal["descendant_cleanup"]
                require(terminal["schema"] == "hepta.raw-f64-actor-native.owned-stage.v1"
                        and terminal["role"] == role and terminal["target_id"] == name
                        and terminal["source_freeze_sha256"] == args.freeze_sha256
                        and terminal["command"] == command[2:] and terminal["child_command"] == child
                        and terminal["passed"] is True and terminal["output_complete"] is True
                        and terminal["exit_code"] == terminal["child_exit_code"] == 0 and terminal["timed_out"] is False
                        and cleanup["complete"] is True and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == []
                        and terminal["identity_before"] == terminal["identity_after"] == record["identity_before"],
                        "Owned wrapper lifecycle, command or identity differs")
                require(caller["child_manifest"] == terminal["child_manifest"]
                        and caller["child_result"] == terminal["child_result"], "Stage child identity binding")
                closed_bundle(stage_dir / "inner", caller["child_manifest"]["sha256"])
                result = json.loads((stage_dir / "inner/RESULT.json").read_bytes())
                require(result["schema"] == "hepta.raw-f64-actor-native." + role + ".v1"
                        and result["passed"] is True and result["exit_code"] == 0 and result["target"] == target
                        and result["target_id"] == name and result["command"] == child[2:]
                        and result["source_freeze_sha256"] == args.freeze_sha256
                        and result["identity_before"] == result["identity_after"] == record["identity_before"],
                        "Wrong closed scientific target")
                caller["passed"] = True
            except BaseException:
                caller["failure"] = traceback.format_exc()
            caller["elapsed_seconds"] = time.monotonic() - started
            for key, path in logs.items():
                if path.is_file():
                    caller[key] = identity(path)
            dump(completion, caller)
            emit(dict(event="stage_waited", role=role, target_id=name, actual_exit_code=caller["actual_exit_code"],
                      passed=caller["passed"]))
            require(caller["passed"] is True, "First stage failure; no retry or later target")
            record["caller_receipts"][role + "_" + name] = identity(completion)
            record["completed"].append([role, name])
            return result

        try:
            record["runtime"] = environment()
            record["space_before"] = space_guard(output, initial=True)
            record["identity_before"] = verify(args)
            dump(output / "START.json", record)
            for name in target_ids():
                target = target_spec(args, name)
                record["targets"][name] = target
                built = stage("build", target)
                require(built["build_api_calls"] == 2, "Object/shared pair missing")
                record["counts"]["builds"] += 1
                record["counts"]["build_api_calls"] += built["build_api_calls"]
                checked = stage("worker", target)
                count = checked["calls_verified"]
                require(checked["calls_attempted"] == checked["calls_returned"] == count
                        and checked["trace_rows"] == 2 * count
                        and checked["status_counts"] == checked["expected_status_counts"]
                        and checked["group_counts"] == checked["expected_group_counts"]
                        and sum(checked["status_counts"].values()) == sum(checked["group_counts"].values()) == count,
                        "Incomplete per-target call inventory")
                record["counts"]["workers"] += 1
                for key in ("calls_attempted", "calls_returned", "calls_verified", "trace_rows"):
                    record["counts"][key] += checked[key]
                record["counts"][target["kind"] + "_calls"] += count
                record["counts"]["successes"] += checked["status_counts"]["0"]
                record["counts"]["declared_refusals"] += count - checked["status_counts"]["0"]
                record["counts"]["actor_linear_macs"] += checked["verified_actor_linear_macs"]
                statuses.update(checked["status_counts"])
                groups.update(checked["group_counts"])
                ffi_ns.update(checked["ffi_wall_ns_by_status"])
                emit(dict(event="target_accepted", target_id=name, counts=record["counts"]))
            expected = dict(builds=24, build_api_calls=48, workers=24, calls_attempted=32236, calls_returned=32236,
                calls_verified=32236, diagnostic_calls=8050, actor_calls=24186, successes=8496,
                declared_refusals=23740, trace_rows=64472, actor_linear_macs=1835136)
            require(record["completed"] == sequence and record["counts"] == expected
                    and dict(statuses) == PLAN["status_counts"], "Whole fixed plan did not close")
            code = 0
        except BaseException:
            record["failure"] = traceback.format_exc()
            print(record["failure"], file=sys.stderr, flush=True)
            emit(dict(event="driver_failed", failure=record["failure"]))
        try:
            record["identity_after"] = verify(args)
            require(record["identity_after"] == record["identity_before"], "Driver source identity changed")
            record["space_after"] = space_guard(output)
        except BaseException:
            code = 1
            record["identity_or_space_failure"] = traceback.format_exc()
        record.update(passed=code == 0, exit_code=code, status_counts=dict(statuses), group_counts=dict(groups),
            ffi_wall_ns_by_status=dict(ffi_ns), elapsed_seconds=time.monotonic() - start,
            not_started=[entry for entry in sequence if entry not in record["attempted"]],
            ended_utc=datetime.now(timezone.utc).isoformat())
        emit(dict(event="driver_final", passed=code == 0, counts=record["counts"]))
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", members(output))
    print(json.dumps(dict(passed=code == 0, exit_code=code, counts=record["counts"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
