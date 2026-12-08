"""Actual eight-process interleaving, preserving a deliberately lost commit reply."""

import argparse
import json
import os
from pathlib import Path
import resource
import secrets
import sqlite3
import subprocess
import sys
import time

from . import store
from .boundary_io import batches, gates, identity, load_plan, sha, write


BOOTSTRAP = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('experiments.stateful_tool_cas_v2.boundary',run_name='__main__')"


def worker(root, number, plan_sha):
    wall, cpu = time.perf_counter(), time.process_time()
    plan = load_plan(root, plan_sha)
    if type(number) is not int or not 1 <= number <= 8:
        raise ValueError("frozen worker required")
    folder = root / f"worker-{number:02}"
    start = sum(plan["worker_sizes"][:number-1])
    rows = []
    for offset, text in enumerate(plan["batches"][number-1], 1):
        index, raw = start+offset, text.encode()
        write(folder / f"ATTEMPT-{index:02}.json", dict(plan_sha256=plan_sha, worker=number, pid=os.getpid(),
            index=index, raw_request_utf8=text, raw_request_sha256=sha(raw)))
        begin, begin_cpu = time.perf_counter_ns(), time.process_time_ns()
        response = store.apply_request(root / "world.sqlite", raw)
        if index == plan["fault_call"]:
            # Real SQLite COMMIT has returned; no response, cost or success is fabricated for the caller.
            os._exit(0)
        row = dict(worker=number, pid=os.getpid(), index=index, response=response,
            handler_cpu_ns=time.process_time_ns()-begin_cpu, handler_wall_ns=time.perf_counter_ns()-begin)
        write(folder / f"RESPONSE-{index:02}.json", row)
        rows.append(row)
    if identity() != plan["identity"]:
        raise ValueError("worker implementation changed during actual tool calls")
    value = dict(status="COMPLETED", worker=number, pid=os.getpid(), returned_calls=len(rows),
        cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="plan/source checks, per-call preattempt/response fsync and actual tools; final serialization excluded")
    write(folder / "RESULT.json", value)
    return value


def save_raw(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def run(root):
    root.mkdir()
    wall, cpu = time.perf_counter(), time.process_time()
    processes, responses, historical, failed, check = [], [], None, None, {}
    pinned = identity()
    info = store.create_database(root / "world.sqlite", "public_cas_fixture", "stage_cas_v2",
        dict(zip((f"k{i}" for i in range(8)), store.FUNCTIONS, strict=True)), secrets.token_bytes(32), dict(a=13))
    plan = dict(schema="hepta.stage-cas-boundary-plan.v2", identity=pinned, public_info=info,
        batches=batches(info), worker_sizes=[3, 1, 2, 1, 5, 4, 1, 6], fault_worker=7, fault_call=17,
        original_goal=26, subsequent_goal=27, native_authority=False, independent_science_n=0)
    plan_sha = write(root / "PLAN.json", plan)
    try:
        for number in range(1, 9):
            folder = root / f"worker-{number:02}"
            folder.mkdir()
            argv = [sys.executable, "-I", "-S", "-B", "-c", BOOTSTRAP, str(Path(__file__).resolve().parents[2]), "--worker", str(number),
                "--root", str(root.resolve()), "--plan-sha256", plan_sha]
            environment = dict(LANG="C.UTF-8", LC_ALL="C.UTF-8")
            write(folder / "LAUNCH.json", dict(plan_sha256=plan_sha, argv=argv, worker=number, environment=environment,
                expected_calls=plan["worker_sizes"][number-1]))
            before = resource.getrusage(resource.RUSAGE_CHILDREN)
            began = time.perf_counter()
            record = dict(worker=number, pid=None, returncode=None, response_status="UNKNOWN", timed_out=False)
            processes.append(record)
            process = subprocess.Popen(argv, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            record["pid"] = process.pid
            try:
                stdout, stderr = process.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                record["timed_out"] = True
                process.kill()
                stdout, stderr = process.communicate()
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            record.update(returncode=process.returncode, wall_seconds=time.perf_counter()-began,
                cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                stdout_sha256=sha(stdout), stderr_sha256=sha(stderr))
            save_raw(folder / "STDOUT.bin", stdout)
            save_raw(folder / "STDERR.bin", stderr)
            for path in sorted(folder.glob("RESPONSE-*.json")):
                responses.append(json.loads(path.read_bytes()))
            if process.returncode or record["timed_out"]:
                write(folder / "PROCESS.json", record)
                raise RuntimeError("original worker failed; no automatic retry")
            if number == 7:
                if stdout or stderr or (folder / "RESPONSE-17.json").exists():
                    write(folder / "PROCESS.json", record)
                    raise ValueError("lost-reply injection did not preserve caller uncertainty")
                record["response_status"] = "NO_REPLY_UNKNOWN"
                write(folder / "PROCESS.json", record)
                original = plan["batches"][6][0].encode()
                write(root / "RECONCILE-ATTEMPT.json", dict(original_call=17, original_request_utf8=original.decode(),
                    original_request_sha256=sha(original), requires_readonly_original_receipt=True))
                start = time.perf_counter_ns()
                historical = store.lookup_original(root / "world.sqlite", original)
                write(root / "RECONCILE-RESULT.json", dict(original=historical, wall_ns=time.perf_counter_ns()-start))
                if historical["status"] != "RECORDED" or historical["receipt"]["outcome"] != dict(status="ACCEPTED", version=2, stage_revision=7):
                    raise ValueError("original lost operation remains unresolved; no subsequent dispatch")
            else:
                value = json.loads(stdout)
                if value != json.loads((folder / "RESULT.json").read_bytes()) or value["pid"] != process.pid or value["returned_calls"] != plan["worker_sizes"][number-1]:
                    write(folder / "PROCESS.json", record)
                    raise ValueError("actual worker response or process identity does not join")
                record["response_status"] = "COMPLETED"
                write(folder / "PROCESS.json", record)
        final = store.owner_snapshot(root / "world.sqlite")
        with store.connect(root / "world.sqlite", "ro") as db:
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("actual database failed integrity readback")
            database_rows = list(db.execute("SELECT sequence,raw_utf8,raw_sha256,response FROM exposures_v2 ORDER BY sequence"))
        expected = [raw for batch in plan["batches"] for raw in batch]
        if len(database_rows) != 23:
            raise ValueError("actual durable exposure denominator differs")
        for sequence, text, raw_sha, response in database_rows:
            if text != expected[sequence-1] or raw_sha != sha(text.encode()):
                raise ValueError("durable exposure does not bind the frozen original request")
            actual = json.loads(response)
            if sequence == 17:
                responses.append(dict(worker=7, pid=processes[6]["pid"], index=17, response=actual,
                    source="readonly_original_database_after_NO_REPLY_UNKNOWN", handler_cpu_ns=None, handler_wall_ns=None))
            elif next(r["response"] for r in responses if r["index"] == sequence) != actual:
                raise ValueError("original response differs from durable SQLite receipt")
        responses.sort(key=lambda row: row["index"])
        write(root / "ALL-ORIGINAL-OUTCOMES.json", responses)
        check = gates(responses, final, historical)
        check.update(eight_fresh_processes=len({p["pid"] for p in processes}) == 8,
            exactly_one_original_reply_unknown=[p["response_status"] for p in processes].count("NO_REPLY_UNKNOWN") == 1,
            unchanged_source_runtime=identity() == pinned)
        if not all(check.values()):
            raise ValueError("frozen stage-CAS gate failed: "+store.canonical(check))
    except Exception as error:
        failed = dict(type=type(error).__name__, message=str(error))
        final = store.owner_snapshot(root / "world.sqlite")
    attempts = [json.loads(p.read_bytes())["index"] for p in root.glob("worker-*/ATTEMPT-*.json")]
    known_cost = {r["index"] for r in responses if r["handler_cpu_ns"] is not None}
    result = dict(schema="hepta.stage-cas-boundary-result.v2", status="BOUNDARY_PASS" if failed is None else "FAILED",
        error=failed, gates=check, processes=processes, final_world=final,
        actual_pre_call_attempts=len(attempts), actual_durable_tool_exposures=final["exposures"],
        ordinary_reply_files=len(list(root.glob("worker-*/RESPONSE-*.json"))),
        original_no_reply_unknown=sum(p["response_status"] == "NO_REPLY_UNKNOWN" for p in processes),
        historical_reconcile_reads=1 if historical is not None else 0,
        incomplete_worker_results=sum(p["response_status"] == "UNKNOWN" for p in processes),
        actual_api_handler_cpu_ns_known_subtotal=sum(r["handler_cpu_ns"] or 0 for r in responses),
        actual_api_handler_cpu_unknown_calls=sorted(set(attempts)-known_cost),
        full_child_cpu_seconds=sum(p["cpu_seconds"] for p in processes) if all("cpu_seconds" in p for p in processes) else None,
        parent_cpu_seconds=time.process_time()-cpu, wall_seconds=time.perf_counter()-wall,
        cost_scope="parent creation/identity/PLAN/prelaunch/receipts/readback and actual children; terminal RESULT write excluded; handler cost is an included partial subtotal",
        automatic_retries=0, neural_forwards=0, independent_science_n=0, native_authority=False,
        qualified_risk=None, adoption_status="NO_ADOPTION")
    write(root / "RESULT.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--worker", type=int)
    parser.add_argument("--plan-sha256")
    args = parser.parse_args()
    result = worker(args.root, args.worker, args.plan_sha256) if args.worker else run(args.root)
    print(store.canonical(result))
    raise SystemExit(result["status"] not in ("COMPLETED", "BOUNDARY_PASS"))
