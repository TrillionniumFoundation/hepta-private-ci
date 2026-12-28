"""Execute the original frozen plan once, in independent warm/cold processes.

Any exception leaves its original logs and database intact. There is no retry,
replacement owner, regeneration, fitting, oracle policy, or result selection.
"""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import traceback

import driver as d


def inspect(fixture, database):
    started = time.perf_counter_ns()
    value = fixture.inspect_state(database, fixture.partition())
    return value, time.perf_counter_ns() - started


def replay(fixture, owner, model, database, directory, head, runtime):
    tail = [json.loads(line) for line in (directory / "macro-0016.jsonl").read_text().splitlines()][-1]
    d.require(tail["event_index"] == 31, "exact committed warm tail")
    before, _ = inspect(fixture, database)
    d.require(before == tail["retained"], "cold owner opens exact retained pair")
    h0, m0 = head.calls, runtime.calls
    started = time.perf_counter_ns()
    receipt = owner.step(fixture.partition(), model, tail["request_id"], tail["payload"])
    elapsed = time.perf_counter_ns() - started
    after, _ = inspect(fixture, database)
    record = dict(request_id=tail["request_id"], payload=tail["payload"], receipt=receipt,
                  before_retained=before, retained=after, head_calls_before=h0, head_calls_after=head.calls,
                  mem_calls_before=m0, mem_calls_after=runtime.calls, owner_roundtrip_ns=elapsed)
    d.write(directory / "COLD_REPLAY.json", record)
    d.require(receipt == tail["receipt"] and before == after and h0 == head.calls and m0 == runtime.calls,
              "committed receipt replay changes neither state nor native call counts")


def macro(fixture, owner, model, database, directory, family, policy, index, phase, head_result, value, observer, runtime):
    before, inspection_ns = inspect(fixture, database)
    action = head_result["actions"][policy]
    payload = fixture.payload(before["state"], before["owner_epoch"], global_reset=action == 2,
                              write_cue=action == 1, value_q24=value, read_first=True, read_latest=True)
    request = f"gate-pair:event:{index}"
    prelude = dict(phase=phase, family=family, policy=policy, event_index=index, head_id=head_result["id"],
                   action=action, request_id=request, payload=payload, before_retained=before)
    d.append(directory / f"owner-{d.chunk(index)}.jsonl", prelude)
    trace = []
    observer.current = (directory, index, phase, trace)
    calls = runtime.calls
    started = time.perf_counter_ns()
    receipt = owner.step(fixture.partition(), model, request, payload)
    elapsed = time.perf_counter_ns() - started
    observer.current = None
    retained, ns = inspect(fixture, database)
    record = dict(prelude, retained=retained, receipt=receipt, native_trace=trace,
                  native_calls=runtime.calls - calls, runtime_calls_before=calls, runtime_calls_after=runtime.calls,
                  owner_roundtrip_ns=elapsed, inspection_ns=inspection_ns + ns)
    d.append(directory / f"macro-{d.chunk(index)}.jsonl", record)
    d.require(receipt["status"] == "committed" and receipt["state_applied"]
              and not receipt["requires_recovery"] and receipt["output"]["accepted"], "original macro must settle")
    return record


def phase(root, output, name):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    d.check_freeze(root, output)
    fixture, common, owner_type, pair, runtime, admission, head_input = d.load_components(root)
    head = d.NativeHead(admission["library_path"], head_input["native_source_hex"])
    observer = d.PairObservation(pair)
    begin, end = (0, 32) if name == "warm" else (32, 512)
    count, owner_ns, inspection_ns, work = 0, 0, 0, 0
    for family in d.FAMILIES:
        directory = output / "evidence" / family
        directory.mkdir(parents=True, exist_ok=True)
        observations, payloads = d.original_observations(root, common, family)
        owners, models, databases = {}, {}, {}
        try:
            for policy in d.POLICIES:
                dest = directory / policy
                dest.mkdir(exist_ok=True)
                databases[policy] = dest / "owner.sqlite"
                models[policy] = fixture.component(runtime)
                if name == "warm":
                    d.require(not databases[policy].exists(), "create-only new original owner")
                    owners[policy] = fixture.create_population(owner_type, databases[policy], runtime)
                else:
                    d.require(databases[policy].is_file(), "cold process must retain original database")
                    owners[policy] = owner_type(databases[policy])
                    replay(fixture, owners[policy], models[policy], databases[policy], dest, head, runtime)
            for index in range(begin, end):
                actual = head.evaluate([int(x) for x in observations[index]], directory, family, index, name)
                for policy in d.POLICIES:
                    record = macro(fixture, owners[policy], models[policy], databases[policy], directory / policy,
                                   family, policy, index, name, actual, int(payloads[index]) * 8192, observer, runtime)
                    count += 1
                    owner_ns += record["owner_roundtrip_ns"]
                    inspection_ns += record["inspection_ns"]
                    work += record["receipt"]["work_units"]
            print(json.dumps(dict(phase=name, family=family, head_calls=head.calls, macros=count,
                                  mem_calls=runtime.calls)), flush=True)
        finally:
            for owner in owners.values():
                owner.close()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    value = dict(status="COMPLETED", phase=name, pid=os.getpid(), first_event=begin, end_event_exclusive=end,
                 head_calls=head.calls, mem_calls=runtime.calls, owner_macros=count, owner_work_units=work,
                 head_native_ns=head.native_ns, mem_native_ns=runtime.native_ns, owner_roundtrip_ns=owner_ns,
                 sql_inspection_ns=inspection_ns, wall_ns=time.perf_counter_ns() - started,
                 log_ns=d.LOG_NS, log_time_nested_in_owner_and_component=True,
                 cpu_ns=time.process_time_ns() - cpu, maxrss_kib=usage.ru_maxrss,
                 cold_replays=12 if name == "cold" else 0, new_fits=0, new_hia_builds=0,
                 python=sys.version, machine=platform.machine(), system=platform.system(),
                 numpy=d.np.__version__, completed_utc=datetime.now(timezone.utc).isoformat())
    d.write(output / f"PHASE_{name}.json", value)


def execute(root, output):
    output.mkdir(parents=True, exist_ok=False)
    d.freeze(root, output)
    start = time.perf_counter_ns()
    records = []
    for name in ("warm", "cold"):
        command = [sys.executable, str(Path(__file__).resolve()), "--source-root", str(root),
                   "--output", str(output), "--phase", name]
        with (output / f"{name}.stdout.txt").open("x") as stdout, (output / f"{name}.stderr.txt").open("x") as stderr:
            child = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=900, check=False)
        records.append(dict(phase=name, command=command, exit_code=child.returncode))
        d.require(child.returncode == 0, "original child failed; retained unknown outcomes must not be retried")
    values = [d.read(output / f"PHASE_{name}.json") for name in ("warm", "cold")]
    d.require(values[0]["pid"] != values[1]["pid"], "independent warm and cold processes")
    summary = {key: sum(value[key] for value in values) for key in
               ("head_calls", "mem_calls", "owner_macros", "owner_work_units", "head_native_ns", "mem_native_ns",
                "owner_roundtrip_ns", "sql_inspection_ns", "cpu_ns", "cold_replays", "log_ns")}
    d.require(summary["head_calls"] == 3072 and summary["owner_macros"] == 6144
              and summary["cold_replays"] == 12, "complete fixed protocol coverage")
    d.check_freeze(root, output)
    summary.update(status="COMPLETED_PENDING_INDEPENDENT_VERIFICATION", source_commit=d.SOURCE_COMMIT,
                   source_freeze_sha256=d.sha(output / "SOURCE_FREEZE.json"), children=records,
                   wall_ns=time.perf_counter_ns() - start, maxrss_kib=max(v["maxrss_kib"] for v in values),
                   new_fits=0, new_hia_builds=0, new_scientific_seeds=0, total_native_calls=summary["head_calls"] + summary["mem_calls"])
    d.write(output / "RUN.json", summary)
    print(json.dumps(summary, sort_keys=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--phase", choices=("warm", "cold"))
    args = parser.parse_args()
    root, output = args.source_root.resolve(), args.output.resolve()
    if not args.phase and output.exists():
        raise ValueError("create-only run directory already exists; retained evidence is not resumed or changed")
    try:
        if args.phase:
            phase(root, output, args.phase)
        else:
            execute(root, output)
    except BaseException:
        failure = dict(status="FAILED_RETAINED_NO_RETRY", phase=args.phase, traceback=traceback.format_exc(), pid=os.getpid())
        if output.is_dir():
            path = output / (f"FAILURE_{args.phase}.json" if args.phase else "FAILURE.json")
            if not path.exists():
                d.write(path, failure)
        raise


if __name__ == "__main__":
    main()
