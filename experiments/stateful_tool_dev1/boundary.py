"""One create-only, three-process public SQLite fixture; never a science cohort."""

import argparse
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from . import boundary_io as io
from . import store


def worker(raw, expected_sha):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    if len(raw) > 65536 or io.sha(raw) != expected_sha:
        raise ValueError("original worker request bytes differ")
    request = json.loads(raw)
    store.fields(request, ("schema", "index", "plan_sha256", "source_identity", "database", "output", "commands"))
    if (request["schema"] != "hepta.sqlite-tool-worker-request.v1" or type(request["index"]) is not int
            or request["index"] not in (1, 2, 3) or request["source_identity"] != io.identity()):
        raise ValueError("worker source epoch or identity mismatch")
    output, database = Path(request["output"]), Path(request["database"])
    if output.name != f"worker-{request['index']}" or output.parent.resolve() != database.parent.resolve() or database.name != "world.sqlite":
        raise ValueError("owned fixture paths required")
    plan_raw = (output.parent / "PLAN.json").read_bytes()
    plan = json.loads(plan_raw)
    if (io.sha(plan_raw) != request["plan_sha256"] or plan["source_identity"] != request["source_identity"]
            or request["commands"] != plan["batches"][request["index"]-1]
            or request["commands"] != io.batches(store.public_info(database))[request["index"]-1]):
        raise ValueError("predeclared command sequence differs")
    output.mkdir()
    entry = store.owner_snapshot(database)
    io.write(output / "ENTRY.json", dict(pid=os.getpid(), source_identity=request["source_identity"], snapshot=entry,
        original_request_sha256=expected_sha, plan_sha256=request["plan_sha256"]))
    results, completed = [], True
    for index, command in enumerate(request["commands"]):
        attempt_sha = io.write(output / f"CALL-{index}-ATTEMPT.json", dict(pid=os.getpid(), index=index,
            plan_sha256=request["plan_sha256"], request_utf8=command, request_sha256=io.sha(command.encode())))
        start, begin_cpu = time.perf_counter_ns(), time.process_time_ns()
        record = dict(pid=os.getpid(), index=index, attempt_sha256=attempt_sha)
        try:
            record["tool_response"] = store.apply_request(database, command.encode())
            record["policy_observation"] = store.policy_view(record["tool_response"])
            record["status"] = "RETURNED"
        except Exception as error:
            record.update(status="ERROR", error=dict(type=type(error).__name__, message=str(error)))
            completed = False
        record.update(handler_cpu_ns=time.process_time_ns()-begin_cpu, handler_wall_ns=time.perf_counter_ns()-start)
        results.append(io.write(output / f"CALL-{index}-RESPONSE.json", record))
        if not completed:
            break
    final = store.owner_snapshot(database)
    if io.identity() != request["source_identity"]:
        raise ValueError("worker source epoch drifted")
    return dict(schema="hepta.sqlite-tool-worker-result.v1", status="COMPLETED" if completed else "FAILED",
        index=request["index"], pid=os.getpid(), original_request_sha256=expected_sha,
        plan_sha256=request["plan_sha256"], response_sha256=results, actual_api_attempts=len(results),
        entry_snapshot=entry, final_snapshot=final, self_cpu_ns_before_summary=time.process_time_ns()-cpu,
        wall_ns_before_summary=time.perf_counter_ns()-wall, native_authority=False, independent_science_n=0)


def collect(root, plan_sha, batches):
    responses, records, declared, errors = [], [], 0, []
    for index, commands in enumerate(batches, 1):
        directory = root / f"worker-{index}"
        for offset, command in enumerate(commands):
            attempt_path = directory / f"CALL-{offset}-ATTEMPT.json"
            if not attempt_path.exists():
                continue
            declared += 1
            response_path = directory / f"CALL-{offset}-RESPONSE.json"
            if not response_path.exists():
                continue
            try:
                raw = attempt_path.read_bytes()
                response_raw = response_path.read_bytes()
                attempt, record = json.loads(raw), json.loads(response_raw)
                started = json.loads((root / f"WORKER-{index}-STARTED.json").read_bytes())
                execution = json.loads((root / f"WORKER-{index}-EXECUTION.json").read_bytes())
                reported = execution.get("reported_result")
                if (attempt["plan_sha256"] != plan_sha or attempt["request_utf8"] != command
                        or attempt["request_sha256"] != io.sha(command.encode())
                        or record["attempt_sha256"] != io.sha(raw)
                        or record["pid"] != attempt["pid"] or record["pid"] != started["pid"]):
                    raise ValueError("original command/process/response join differs")
                if reported is not None and reported["response_sha256"][offset] != io.sha(response_raw):
                    raise ValueError("returned worker original response hash differs")
                records.append(record)
                if record["status"] == "RETURNED":
                    response = record["tool_response"]
                    if (response["receipt"]["raw_request_sha256"] != attempt["request_sha256"]
                            or record["policy_observation"] != store.policy_view(response)):
                        raise ValueError("backend receipt or public projection differs")
                    responses.append(response)
            except Exception as error:
                errors.append(dict(worker=index, call=offset, type=type(error).__name__, message=str(error)))
    return responses, records, declared, errors


def run(output):
    root = Path(output).resolve()
    root.mkdir()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    identity = io.identity()
    create = dict(source_identity=identity, deployment_id="public_fixture", revision="rev_a",
        mapping=dict(zip((f"k{i}" for i in range(8)), store.FUNCTIONS, strict=True)), salt_hex=bytes(32).hex(), initial={"a": 13, "b": 17})
    io.write(root / "CREATE-ATTEMPT.json", create)
    info = store.create_database(root / "world.sqlite", create["deployment_id"], create["revision"],
        create["mapping"], bytes.fromhex(create["salt_hex"]), create["initial"])
    initial = store.owner_snapshot(root / "world.sqlite")
    io.write(root / "INITIAL-SNAPSHOT.json", initial)
    plan = dict(schema="hepta.sqlite-tool-public-plan.v1", source_identity=identity, public_info=info, batches=io.batches(info),
        protocol_sha256=io.sha((io.QUALIFICATION / "EQUIVALENCE-AND-FIXTURE.zh-CN.md").read_bytes()),
        policy_boundary_sha256=io.sha((io.QUALIFICATION / "POLICY-OBSERVATION-BOUNDARY.zh-CN.md").read_bytes()),
        planned_workers=3, planned_api_calls=20, hidden_cohort_generated=False)
    plan_sha = io.write(root / "PLAN.json", plan)
    executions, error = [], None
    for index, commands in enumerate(plan["batches"], 1):
        request = dict(schema="hepta.sqlite-tool-worker-request.v1", index=index, plan_sha256=plan_sha,
            source_identity=identity, database=str(root / "world.sqlite"), output=str(root / f"worker-{index}"), commands=commands)
        request_sha = io.write(root / f"WORKER-{index}-REQUEST.json", request)
        raw = (root / f"WORKER-{index}-REQUEST.json").read_bytes()
        io.write(root / f"WORKER-{index}-PROCESS-ATTEMPT.json", dict(request_sha256=request_sha, plan_sha256=plan_sha))
        before, started = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter_ns()
        process = None
        record = dict(index=index, request_sha256=request_sha, reported_result=None)
        try:
            process = subprocess.Popen([sys.executable, "-m", "experiments.stateful_tool_dev1.boundary", "--worker-sha", request_sha],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=io.PACKAGE.parents[1])
            io.write(root / f"WORKER-{index}-STARTED.json", dict(pid=process.pid, parent_pid=os.getpid(), request_sha256=request_sha))
            stdout, stderr = process.communicate(raw, timeout=30)
            record.update(pid=process.pid, returncode=process.returncode, stdout_hex=stdout.hex(), stderr_hex=stderr.hex())
            if process.returncode:
                raise ValueError("worker returned failure; original output retained")
            result = json.loads(stdout)
            if (result["schema"] != "hepta.sqlite-tool-worker-result.v1" or result["status"] != "COMPLETED"
                    or result["pid"] != process.pid or result["original_request_sha256"] != request_sha
                    or result["index"] != index or result["plan_sha256"] != plan_sha
                    or result["actual_api_attempts"] != len(commands) or len(result["response_sha256"]) != len(commands)):
                raise ValueError("worker result and actual process identity differ")
            record["reported_result"] = result
        except Exception as failure:
            if process is not None and process.poll() is None:
                process.kill()
                stdout, stderr = process.communicate()
                record.update(pid=process.pid, returncode=process.returncode, stdout_hex=stdout.hex(), stderr_hex=stderr.hex())
            error = dict(type=type(failure).__name__, message=str(failure), retries=0)
            record["error"] = error
        finally:
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            record.update(dispatch_wall_ns=time.perf_counter_ns()-started,
                waited_child_cpu_ns=round((after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)*1e9))
            io.write(root / f"WORKER-{index}-EXECUTION.json", record)
            executions.append(record)
        if error:
            break
    responses, records, declared, read_errors = collect(root, plan_sha, plan["batches"])
    final = store.owner_snapshot(root / "world.sqlite")
    io.write(root / "FINAL-SNAPSHOT.json", final)
    gates = io.expected_gates(responses, initial, final)
    gates.update(three_complete_fresh_workers=len(executions) == 3 and all(e["reported_result"] is not None for e in executions)
        and len({e["pid"] for e in executions}) == 3, all_originals_bound=not read_errors,
        all_declared_calls_resolved=len(responses) == declared == 20, frozen_source_epoch=io.identity() == identity)
    complete = all(gates.values()) and error is None
    result = dict(schema="hepta.sqlite-tool-public-boundary-result.v1", status="BOUNDARY_PASS" if complete else "UNRESOLVED",
        gates=gates, error=error, read_errors=read_errors, plan_sha256=plan_sha, planned_api_calls=20,
        declared_api_calls=declared, returned_api_calls=len(responses), unresolved_declared_calls=declared-len(responses),
        not_declared_calls=20-declared,
        actual_api_attempts=len(records) if gates["three_complete_fresh_workers"] and len(records) == declared and not read_errors else None,
        known_response_records=len(records),
        workers=executions, parent_cpu_ns_before_summary=time.process_time_ns()-cpu,
        wall_ns_before_summary=time.perf_counter_ns()-wall, waited_children_cpu_ns=sum(e["waited_child_cpu_ns"] for e in executions),
        handler_cpu_ns_nonadditive=sum(r["handler_cpu_ns"] for r in records),
        sqlite_final_file_sha256=io.sha((root / "world.sqlite").read_bytes()),
        cost_scope="imports/root mkdir excluded; child CPU includes handler subtotal; final summary serialization excluded",
        candidate_executions=0, model_forwards=0, independent_science_n=0, native_authority=False,
        qualified_risk=None, adoption_status="NO_ADOPTION", scientific_cohort_started=False)
    io.write(root / "RESULT.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--worker-sha")
    group.add_argument("--output")
    args = parser.parse_args()
    if args.worker_sha:
        try:
            result = worker(sys.stdin.buffer.read(65537), args.worker_sha)
        except Exception as failure:
            result = dict(status="FAILED", error=dict(type=type(failure).__name__, message=str(failure)), pid=os.getpid())
        print(store.canonical(result))
        sys.exit(0 if result["status"] == "COMPLETED" else 1)
    else:
        preexisted = Path(args.output).exists()
        try:
            result = run(args.output)
        except Exception as failure:
            result = dict(status="FAILED", error=dict(type=type(failure).__name__, message=str(failure)),
                actual_api_attempts=None, retries=0, scientific_cohort_started=False)
            if not preexisted and Path(args.output).is_dir():
                io.write(Path(args.output) / "RUN-ERROR.json", result)
        print(store.canonical({k: result[k] for k in ("status", "actual_api_attempts", "declared_api_calls", "wall_ns_before_summary", "error") if k in result}))
        sys.exit(0 if result["status"] == "BOUNDARY_PASS" else 1)
