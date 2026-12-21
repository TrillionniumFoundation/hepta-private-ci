"""Serial fixed plan; consume a stage only after its separate wrapper has exited."""
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from qualification_common import (ABI_MANIFEST_SHA, ABI_RESULT_SHA, HERE, IDS, NATIVE, PLAN,
    PREPARED_SHA, QUANTIZED, THREAD_ENV, dump, forwarded, identity, parser, require, verify)
from stage_receipts import verify_stage


def main():
    options = parser(__doc__)
    options.add_argument("--output", type=Path, required=True)
    options.add_argument("--publication", required=True)
    args = options.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    start, code = time.monotonic(), 1
    sequence = [(phase, name) for phase in ("build", "integer") for name in IDS]
    sequence += [("fixtures", "all")] + [("paths", name) for name in IDS]
    record = dict(schema="hepta.quantized-native.all-stages.v1", publication=args.publication,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), plan=PLAN,
        attempted=[], completed=[], automatic_retry=False, counts_scope="closed successful stages; partial failures remain in originals",
        path_summaries={}, counts=dict(builds=0, integer_profiles=0,
        integer_calls=0, fixture_checks=0, path_profiles=0, requests=0, admission_refusals=0, actual_paths=0))
    entries = {name: {} for name in IDS}
    catalog = None
    with (output / "events.jsonl").open("x", encoding="utf-8") as journal:
        def emit(row):
            journal.write(json.dumps(dict(elapsed_seconds=time.monotonic() - start, **row), sort_keys=True) + "\n")
            journal.flush()
            os.fsync(journal.fileno())

        def stage(phase, name, command):
            dispatch = output / "dispatch" / phase / name
            dispatch.mkdir(parents=True, exist_ok=False)
            artifact, owned = output / "artifacts" / phase / name, output / "owned" / phase / name
            spec = dict(phase=phase, actor_id=name, command=command,
                        artifact_directory=str(artifact), source_freeze_sha256=args.freeze_sha256)
            dump(dispatch / "SPEC.json", spec)
            wrapper = [sys.executable, "-B", str(HERE / "stage_receipts.py"), *forwarded(args),
                       "--spec", str(dispatch / "SPEC.json"), "--spec-sha256", identity(dispatch / "SPEC.json")["sha256"],
                       "--output", str(owned)]
            record["attempted"].append([phase, name])
            emit(dict(event="wrapper_started", phase=phase, actor_id=name, command=wrapper))
            completion = dict(command=wrapper, automatic_retry=False, wrapper_exit_code=None)
            started = time.monotonic()
            try:
                with (dispatch / "stdout.log").open("xb") as out, (dispatch / "stderr.log").open("xb") as err:
                    actual = subprocess.run(wrapper, stdin=subprocess.DEVNULL, stdout=out, stderr=err, check=False)
                completion["wrapper_exit_code"] = actual.returncode
            except BaseException:
                completion["failure"] = traceback.format_exc()
            completion.update(elapsed_seconds=time.monotonic() - started,
                dispatch_files={p.name: identity(p) for p in sorted(dispatch.iterdir()) if p.is_file()},
                stage_manifest_sha256=identity(owned / "MANIFEST.json")["sha256"] if (owned / "MANIFEST.json").is_file() else None)
            dump(dispatch / "COMPLETION.json", completion)
            emit(dict(event="wrapper_exited", phase=phase, actor_id=name, wrapper_exit_code=completion["wrapper_exit_code"]))
            require(completion["wrapper_exit_code"] == 0, "Owned wrapper failed; no subsequent consumer or retry")
            entry = dict(phase=phase, actor_id=name, completion=str((dispatch / "COMPLETION.json").relative_to(output)),
                completion_sha256=identity(dispatch / "COMPLETION.json")["sha256"],
                stage_manifest=str((owned / "MANIFEST.json").relative_to(output)),
                stage_manifest_sha256=completion["stage_manifest_sha256"],
                artifact_manifest=str((artifact / "MANIFEST.json").relative_to(output)),
                artifact_manifest_sha256=identity(artifact / "MANIFEST.json")["sha256"])
            terminal, inner, _ = verify_stage(output, entry)
            require(terminal["spec"] == spec and terminal["identity_before"]["source_freeze_sha256"] == args.freeze_sha256,
                    "Completed wrapper is not this requested stage")
            if phase != "fixtures":
                require(inner["actor_id"] == name, "Stage used another retained actor")
            record["completed"].append([phase, name])
            return entry, inner

        try:
            require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Published commit required")
            require(all(os.environ.get(k) == v for k, v in THREAD_ENV.items()), "Use the fixed outer environment")
            record["identity_before"] = verify(args)
            dump(output / "START.json", record)
            for phase, name in sequence:
                artifact = output / "artifacts" / phase / name
                command = [sys.executable, "-B"]
                if phase == "build":
                    command += [str(NATIVE / "build_native.py"), "--profile", str(args.profiles / (name + ".json")),
                        "--prepared-manifest", str(args.profiles / "MANIFEST.json"), "--prepared-manifest-sha256", PREPARED_SHA,
                        "--quantized-freeze", str(QUANTIZED / "SOURCE_FREEZE.json"), "--native-freeze", str(args.native_freeze),
                        "--native-freeze-sha256", identity(args.native_freeze)["sha256"], "--abi-outer", str(args.abi_output / "RESULT.json"),
                        "--abi-outer-sha256", ABI_RESULT_SHA, "--abi-manifest-sha256", ABI_MANIFEST_SHA,
                        "--hepta-source", str(args.hepta_source), "--linker", str(args.linker)]
                elif phase == "integer":
                    build = entries[name]["build"]
                    command += [str(NATIVE / "qualify_native.py"), "--build", str(output / "artifacts/build" / name),
                                "--build-manifest-sha256", build["artifact_manifest_sha256"]]
                elif phase == "fixtures":
                    require(record["counts"]["integer_profiles"] == 18 and record["counts"]["integer_calls"] == 4104,
                            "All actual integer stages must close before later qualification")
                    command += [str(HERE / "input_fixtures.py"), *forwarded(args)]
                else:
                    require(catalog is not None, "No complete preceding qualification catalog")
                    command += [str(HERE / "path_worker.py"), *forwarded(args), "--actor-id", name,
                                "--catalog", str(catalog), "--catalog-sha256", identity(catalog)["sha256"]]
                command += ["--output", str(artifact)]
                entry, inner = stage(phase, name, command)
                if phase in ("build", "integer", "paths"):
                    require(inner["profile_sha256"] == identity(args.profiles / (name + ".json"))["sha256"], "Stage profile identity differs")
                if phase == "build":
                    entries[name][phase] = entry
                    record["counts"]["builds"] += 1
                elif phase == "integer":
                    require(inner["calls_attempted"] == inner["calls_completed"] == inner["calls_verified"] == 228
                            and inner["normal_calls"] == 198 and inner["refused_calls"] == 30, "Integer inventory differs")
                    entries[name][phase] = entry
                    record["counts"]["integer_profiles"] += 1
                    record["counts"]["integer_calls"] += inner["calls_verified"]
                elif phase == "fixtures":
                    total = inner["liability_menu_cases"] + sum(sum(v.values()) for v in inner["profile_counts"].values())
                    require(total == 1447 and inner["native_calls"] == 0, "Fixture inventory differs")
                    record["counts"]["fixture_checks"] = total
                    catalog = output / "PATH_CATALOG.json"
                    dump(catalog, dict(schema="hepta.quantized-native.path-catalog.v1",
                        source_freeze_sha256=args.freeze_sha256, actors=entries, fixtures=entry,
                        actual_integer_calls=4104, plan=PLAN))
                    record["path_catalog"] = identity(catalog)
                else:
                    counts = inner["counts"]
                    require(counts["requests"] == 60 and counts["admission_refusals"] == 16
                            and counts["actual_paths"] == 44, "Path request inventory differs")
                    record["path_summaries"][name] = counts
                    record["counts"]["path_profiles"] += 1
                    for key in ("requests", "admission_refusals", "actual_paths"):
                        record["counts"][key] += counts[key]
                emit(dict(event="stage_accepted", phase=phase, actor_id=name, completed_stages=len(record["completed"])))
            require(record["completed"] == [list(v) for v in sequence]
                    and record["counts"] == dict(builds=18, integer_profiles=18, integer_calls=4104,
                        fixture_checks=1447, path_profiles=18, requests=1080, admission_refusals=288, actual_paths=792),
                    "Complete planned inventory did not finish")
            code = 0
        except BaseException:
            record["failure"] = traceback.format_exc()
            print(record["failure"], file=sys.stderr, flush=True)
            emit(dict(event="driver_failed", failure=record["failure"]))
        try:
            record["identity_after"] = verify(args)
            require(record["identity_after"] == record["identity_before"], "Driver identity changed")
        except BaseException:
            code = 1
            record["identity_failure"] = traceback.format_exc()
        record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - start,
            not_started=[list(v) for v in sequence if list(v) not in record["attempted"]],
            ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        emit(dict(event="driver_final", passed=code == 0, counts=record["counts"]))
    dump(output / "RESULT.json", record)
    dump(output / "MANIFEST.json", {str(p.relative_to(output)): identity(p)
         for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(dict(passed=code == 0, exit_code=code, counts=record["counts"])), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
