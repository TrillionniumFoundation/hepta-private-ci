"""Predeclared real-native deduplication, lost-ACK and unknown-outcome cases."""

import json
import struct
import time

from fixture_artifacts import require, seal_files, write
from fixture_evaluation import evaluate_hold, extra_trajectory, logical_sha, trajectory
from fixture_owner import ConnectionFault, Managed, backup, partition
from hepta_cells.component_types import Partition, PendingExecution
from hepta_cells.native_temporal_runtime import NativeTemporalRuntime


def counters(forward, estimator):
    return {
        "forward_calls": forward.calls,
        "estimator_calls": estimator.calls,
        "forward_native_ns": forward.native_ns,
        "estimator_native_ns": estimator.native_ns,
    }


def pending(operation, forward, estimator):
    before = counters(forward, estimator)
    try:
        operation()
    except PendingExecution as error:
        return {
            "exception": f"{type(error).__name__}: {error}",
            "cause": None
            if error.__cause__ is None
            else f"{type(error.__cause__).__name__}: {error.__cause__}",
            "before": before,
            "after": counters(forward, estimator),
        }
    raise ValueError("unknown original invocation unexpectedly settled")


def repeat_completed(env, key, original, trigger):
    records = []
    for target in (partition(env.case), trigger):
        before, calls = logical_sha(env.owner), counters(env.forward, env.port.native)
        replay = env.port.submit(target)
        record = {
            "target_partition": target.__dict__,
            "receipt": replay,
            "state_before": before,
            "state_after": logical_sha(env.owner),
            "calls_before": calls,
            "calls_after": counters(env.forward, env.port.native),
        }
        records.append(record)
        require(
            replay == original
            and replay["request_id"] == "fit:" + key
            and record["state_before"] == record["state_after"]
            and record["calls_before"] == record["calls_after"],
            "same batch trigger repeated a fit or changed the original receipt/state",
        )
    return records


def warm_case(root, protocol, case, data, forward, estimator, costs):
    directory = root / case
    directory.mkdir()
    env = Managed(directory, protocol, case, forward, estimator, True)
    result = {"case": case, "completed": [], "pending": [], "same_batch_replays": []}
    try:
        training = trajectory(data, protocol, case, "train", costs)
        observed = env.observe(data, training, "training-observations")
        write(directory / "OBSERVATIONS.json", observed)
        target = Partition(**observed["partition"])
        key = env.port.prepare(partition(case))
        result["initial_key"] = key
        if case == "no-update":
            env.port.cell.port = ConnectionFault(env.port, "lost-ack")
            failed = pending(lambda: env.port.submit(target), forward, estimator)
            require(
                failed["after"]["estimator_calls"] - failed["before"]["estimator_calls"]
                == 1,
                "lost-ACK must follow one actual native call",
            )
            result["pending"].append(failed)
            receipt = env.port.recover(key)
        elif case == "unknown":
            env.port.cell.port = ConnectionFault(env.port, "before")
            for trigger in (target, partition(case), target):
                failed = pending(
                    lambda trigger=trigger: env.port.submit(trigger), forward, estimator
                )
                require(
                    failed["before"] == failed["after"], "unknown retry invoked native"
                )
                result["pending"].append(failed)
            recovered = pending(lambda: env.port.recover(key), forward, estimator)
            require(
                recovered["before"] == recovered["after"],
                "unknown readback repeated native",
            )
            result["pending"].append(recovered)
            state = env.verify_no_adoption(64)
            require(
                len(state["jobs"]) == 1
                and state["jobs"][0]["operation"] is None
                and state["jobs"][0]["reply"] is None,
                "injected before-port failure became a known fit",
            )
            result["retained_state"] = state
            write(directory / "WARM.json", result)
            backup(env.owner, directory / "WARM_OWNER.sqlite")
            return result
        else:
            receipt = env.port.submit(target)
        require(
            receipt["output"]["outcome"] == protocol["cases"][case]["first_fit"]
            and receipt["output"]["qualification"] is None
            and receipt["status"] == "committed",
            "first native result differs from its fixed case",
        )
        result["completed"].append({"key": key, "receipt": receipt})
        if case == "hold":
            result["evaluation"], result["rejection"] = evaluate_hold(
                env, data, key, receipt, costs
            )
        result["same_batch_replays"].extend(repeat_completed(env, key, receipt, target))
        env.verify_no_adoption(64)
        extra = extra_trajectory(data, protocol, case, costs)
        new_observed = env.observe(data, extra, "new-observation")
        write(directory / "NEW_OBSERVATION.json", new_observed)
        before = estimator.calls
        next_receipt = env.port.submit(Partition(**new_observed["partition"]))
        next_key = next_receipt["output"]["fit_key"]
        require(
            next_key != key
            and estimator.calls - before == 1
            and next_receipt["work_units"] == 65
            and next_receipt["output"]["qualification"] is None
            and next_receipt["status"] == "committed",
            "new committed observation did not permit exactly one unqualified new fit",
        )
        result["completed"].append({"key": next_key, "receipt": next_receipt})
        result["same_batch_replays"].extend(
            repeat_completed(
                env, next_key, next_receipt, Partition(**new_observed["partition"])
            )
        )
        result["retained_state"] = env.verify_no_adoption(65)
        require(
            len(result["retained_state"]["jobs"]) == 2,
            "two exact frontiers must retain two jobs",
        )
        write(directory / "WARM.json", result)
        backup(env.owner, directory / "WARM_OWNER.sqlite")
        return result
    finally:
        write(
            directory / "FINALIZER.json",
            {"calls": counters(forward, estimator), "retained_state": env.state()},
        )
        env.owner.close()


def trace_cost(path, estimator):
    events = [json.loads(line) for line in path.read_text().splitlines()]
    before = {event["call"]: event for event in events if event["event"] == "before"}
    after = {event["call"]: event for event in events if event["event"] == "after"}
    require(
        len(before) == estimator.calls, "actual native calls and original trace differ"
    )
    counts = {
        call: struct.unpack("<QHhI", bytes.fromhex(event["buffers_hex"][2]))[0]
        for call, event in before.items()
    }
    return {
        "estimator_attempted_input_rows": sum(counts.values()),
        "estimator_completed_input_rows": sum(
            counts[call] for call, event in after.items() if event["status"] in (0, 80)
        ),
        "estimator_fold_rows": sum(
            counts[call] for call, event in after.items() if event["status"] == 80
        ),
        "estimator_unresolved_calls": sorted(set(before) - set(after)),
        "estimator_rejected_calls": [
            call for call, event in after.items() if event["status"] == 0xFFFFFFFF
        ],
    }


def warm(root, protocol, dependencies, process_identity):
    native, data, _ = dependencies
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    forward = NativeTemporalRuntime(
        root / "libraries/forward.so", protocol["forward_library_sha256"]
    )
    estimator = native.NativeWideLeastSquares(
        root / "libraries/estimator.so",
        protocol["estimator_library_sha256"],
        root / "NATIVE_TRACE.jsonl",
    )
    costs = {"state_target_computations": 0}
    cases = {}
    try:
        for case in protocol["cases"]:
            cases[case] = warm_case(
                root, protocol, case, data, forward, estimator, costs
            )
        costs.update(
            counters(forward, estimator),
            **trace_cost(root / "NATIVE_TRACE.jsonl", estimator),
        )
        costs["fit_request_rows"] = sum(
            len(case["retained_state"]["jobs"]) for case in cases.values()
        )
        require(
            all(
                costs[name] == value
                for name, value in protocol["expected_completed_warm"].items()
            ),
            "complete predeclared warm cost count differs",
        )
    finally:
        costs.update(
            counters(forward, estimator),
            **trace_cost(root / "NATIVE_TRACE.jsonl", estimator),
        )
        costs.update(
            wall_ns=time.monotonic_ns() - start, cpu_ns=time.process_time_ns() - cpu
        )
        estimator.close()
        write(root / "WARM_COST.json", costs)
    write(
        root / "WARM_INDEX.json",
        {
            "schema": "hepta.native-fit-fixture.warm.v1",
            "status": "PASS",
            "process_identity": process_identity,
            "cases": {
                case: {
                    "initial_key": result["initial_key"],
                    "completed_keys": [job["key"] for job in result["completed"]],
                }
                for case, result in cases.items()
            },
            "costs": costs,
            "files": seal_files(root),
        },
    )
    return {"status": "PASS", "costs": costs}
