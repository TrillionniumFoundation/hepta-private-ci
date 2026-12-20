"""Fresh-process replay of retained fits, with no fitting or target generation."""

import time

from fixture_artifacts import check_files, pinned, read, require, seal_files, write
from fixture_owner import Managed, backup, image
from fixture_warm import counters, pending
from hepta_cells.native_temporal_runtime import NativeTemporalRuntime


def cold(root, protocol, dependencies, process_identity, warm_pin):
    native, _, process = dependencies
    index = pinned(root / "WARM_INDEX.json", warm_pin)
    require(
        index["schema"] == "hepta.native-fit-fixture.warm.v1"
        and index["status"] == "PASS"
        and set(index["cases"]) == set(protocol["cases"]),
        "complete passing warm fixture required",
    )
    require(
        process.require_distinct_process(index["process_identity"]) == process_identity,
        "actual cold lifetime identity changed",
    )
    check_files(root, index["files"])
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    forward = NativeTemporalRuntime(
        root / "libraries/forward.so", protocol["forward_library_sha256"]
    )
    estimator = native.NativeWideLeastSquares(
        root / "libraries/estimator.so",
        protocol["estimator_library_sha256"],
        root / "COLD_NATIVE_TRACE.jsonl",
    )
    cases = {}
    try:
        for case in protocol["cases"]:
            env = Managed(root / case, protocol, case, forward, estimator, False)
            try:
                original = read(root / case / "WARM.json")
                require(
                    env.state() == original["retained_state"],
                    "real reopened owner differs from retained warm state",
                )
                before = image(env.owner)
                result = {
                    "replays": [],
                    "pending": [],
                    "calls_before": counters(forward, estimator),
                }
                for job in original["completed"]:
                    replay = env.port.replay(job["key"])
                    require(
                        replay == job["receipt"],
                        "cold replay lost the complete original receipt",
                    )
                    result["replays"].append({"key": job["key"], "receipt": replay})
                if case == "unknown":
                    key = index["cases"][case]["initial_key"]
                    result["pending"].append(
                        pending(
                            lambda env=env, key=key: env.port.replay(key),
                            forward,
                            estimator,
                        )
                    )
                    result["pending"].append(
                        pending(
                            lambda env=env, key=key: env.port.recover(key),
                            forward,
                            estimator,
                        )
                    )
                after = image(env.owner)
                for table in before:
                    if table == "attempts" and case == "unknown":
                        require(
                            after[table][:-1] == before[table]
                            and after[table][-1]["phase"] == "readback"
                            and after[table][-1]["outcome"] == "outcome_unknown"
                            and after[table][-1]["elapsed_ns"] is None,
                            "unknown readback changed original attempt evidence",
                        )
                    else:
                        require(
                            before[table] == after[table],
                            "cold replay changed retained state: " + table,
                        )
                result["retained_state"] = env.verify_no_adoption(
                    64 if case == "unknown" else 65
                )
                result["calls_after"] = counters(forward, estimator)
                require(
                    result["calls_before"] == result["calls_after"],
                    "cold original reply replay invoked a model",
                )
                write(root / case / "COLD.json", result)
                backup(env.owner, root / case / "COLD_OWNER.sqlite")
                cases[case] = result
            finally:
                env.owner.close()
        require(
            forward.calls == estimator.calls == 0
            and sum(len(value["replays"]) for value in cases.values()) == 4,
            "cold native replay count differs",
        )
    finally:
        costs = dict(
            counters(forward, estimator),
            state_target_computations=0,
            wall_ns=time.monotonic_ns() - start,
            cpu_ns=time.process_time_ns() - cpu,
        )
        estimator.close()
        write(root / "COLD_COST.json", costs)
    check_files(root, index["files"])
    require(
        all(costs[name] == value for name, value in protocol["expected_cold"].items()),
        "cold added scientific calls",
    )
    result = {
        "schema": "hepta.native-fit-fixture.cold.v1",
        "status": "PASS",
        "warm_pin": warm_pin,
        "warm_process_identity": index["process_identity"],
        "cold_process_identity": process_identity,
        "costs": costs,
        "cases": cases,
        "files": seal_files(root),
    }
    write(root / "COLD.json", result)
    return {"status": "PASS", "costs": costs}
