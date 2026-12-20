"""Read-only future evidence check; no native/forward/fit/target invocation."""

import argparse
import json
import struct
import time
import traceback
from pathlib import Path
from uuid import UUID

from verify_fit_jobs import (
    check_files,
    check_job,
    check_process,
    check_replays,
    read,
    require,
    sha,
    tables,
)


def check_case(root, case, traces, source_pins, protocol):
    directory = root / case
    warm, cold = (
        tables(directory / "WARM_OWNER.sqlite"),
        tables(directory / "COLD_OWNER.sqlite"),
    )
    require(set(warm) == set(cold), "cold owner tables differ")
    for name in warm:
        if case == "unknown" and name == "attempts":
            require(
                cold[name][:-1] == warm[name]
                and cold[name][-1]["outcome"] == "outcome_unknown"
                and cold[name][-1]["elapsed_ns"] is None,
                "cold readback did not retain unknown outcome/cost",
            )
        else:
            require(warm[name] == cold[name], "cold replay changed table: " + name)
    require(
        not warm["population_consumed"]
        and all(row["epoch"] == 0 for row in warm["population_current"])
        and all(row["generation"] == 0 for row in warm["cells"]),
        "fitting/rejected admission consumed observations or changed epoch",
    )
    receipts = {}
    for job in warm["native_fit_requests"]:
        receipt = check_job(case, job, warm, traces, source_pins, protocol)
        if receipt is not None:
            receipts[job["fit_key"]] = receipt
    saved_warm, saved_cold = (
        read(directory / "WARM.json"),
        read(directory / "COLD.json"),
    )
    without_rowid = [
        {key: value for key, value in row.items() if key != "retained_rowid"}
        for row in warm["native_fit_requests"]
    ]
    require(
        saved_warm["retained_state"]["jobs"] == without_rowid,
        "JSON job history differs from actual database",
    )
    for replay in saved_warm["same_batch_replays"]:
        key = replay["receipt"]["output"]["fit_key"]
        require(
            replay["receipt"] == receipts[key]
            and replay["state_before"] == replay["state_after"]
            and replay["calls_before"] == replay["calls_after"],
            "warm replay differed or added model calls",
        )
    for replay in saved_cold["replays"]:
        require(
            replay["receipt"] == receipts[replay["key"]], "cold full receipt differs"
        )
    learn = saved_warm["retained_state"]["learn"]
    check_replays(case, warm, cold, saved_warm, saved_cold, receipts)
    require(
        json.loads(learn["state"])["completed"] == len(receipts)
        and learn["sequence"] == len(receipts)
        and learn["remaining"] == (99488 if case == "unknown" else 99871),
        "original LEARN completion/reservation accounting differs",
    )
    source_intents = [
        row
        for row in warm["intents"]
        if row["receipt"] is not None
        and json.loads(row["receipt"]).get("population", {}).get("lineage") == "PRED"
    ]
    require(
        len(source_intents) == (64 if case == "unknown" else 65),
        "owner observation count differs",
    )
    forward_calls = sum(
        json.loads(row["receipt"])["output"]["cost"]["native_calls"]
        for row in source_intents
    )
    targets = sum(
        len(json.loads(row["record"])["payload"]["external_observations"]["rows"])
        for row in warm["population_sessions"]
    )
    if case == "hold":
        evaluation, rejection = (
            read(directory / "EVALUATION.json"),
            read(directory / "HOLD.json"),
        )
        truth = [row["Z"] for row in evaluation["targets"]["rows"]]
        targets += len(truth)
        totals = {}
        for name, model in evaluation["models"].items():
            values = [output["state_q24"][0] for output in model["outputs"]]
            totals[name] = sum(
                (a - b) ** 2
                for predicted, actual in zip(values, truth, strict=True)
                for a, b in zip(predicted, actual, strict=True)
            )
            require(
                str(totals[name]) == evaluation["scores"][name]["sse_q48"],
                "retained evaluation SSE differs",
            )
            forward_calls += sum(
                value["cost"]["native_calls"] for value in model["outputs"]
            )
        require(
            totals["source"] == 0
            and not evaluation["decision"]["accepted"]
            and rejection["qualification"]["evaluation_digest"]
            == sha(directory / "EVALUATION.json")
            and rejection["state_before"] == rejection["state_after"],
            "actual failed admission evidence differs",
        )
    require(
        len(receipts) == (0 if case == "unknown" else 2)
        and len(saved_warm["same_batch_replays"]) == 2 * len(receipts)
        and len(saved_cold["replays"]) == len(receipts),
        "complete fixed replay count differs",
    )
    if case == "no-update":
        first = next(value for value in receipts.values() if value["work_units"] == 64)
        original = [
            row
            for row in warm["attempts"]
            if row["request"] == first["request_id"] and row["phase"] == "invocation"
        ]
        require(
            len(original) == 1
            and original[0]["outcome"] == "ConnectionError"
            and original[0]["elapsed_ns"] == first["elapsed_ns"],
            "lost ACK did not settle the actual original invocation cost",
        )
    return {
        "jobs": len(warm["native_fit_requests"]),
        "completed": len(receipts),
        "warm_replays": len(saved_warm["same_batch_replays"]),
        "cold_replays": len(saved_cold["replays"]),
        "consumed": 0,
        "epoch": 0,
        "source_forward_calls": forward_calls,
        "retained_targets": targets,
    }


def inspect(args):
    root = args.root.resolve()
    manifest = read(args.manifest, args.source_pin)
    check_files(args.source_root.resolve(), manifest["files"])
    warm = read(root / "WARM_INDEX.json", args.warm_pin)
    cold = read(root / "COLD.json", args.cold_pin)
    protocol = read(root / "PROTOCOL.json")
    check_files(root, warm["files"])
    check_files(root, cold["files"])
    before = {row["path"]: sha(root / row["path"]) for row in cold["files"]}
    fields = {
        "schema",
        "boot_id",
        "pid_namespace_device",
        "pid_namespace_inode",
        "starttime_ticks",
        "pid",
    }
    for identity in (warm["process_identity"], cold["cold_process_identity"]):
        require(
            set(identity) == fields
            and identity["schema"] == "hepta.linux-process-identity.v1"
            and str(UUID(identity["boot_id"])) == identity["boot_id"],
            "complete kernel lifetime identity missing",
        )
        require(
            all(
                type(identity[name]) is int and identity[name] >= 0
                for name in fields - {"schema", "boot_id"}
            ),
            "kernel identity integer fields differ",
        )
    require(
        warm["process_identity"] == cold["warm_process_identity"]
        and warm["process_identity"] != cold["cold_process_identity"],
        "cold process lifetime is not distinct",
    )
    require(cold["warm_pin"] == args.warm_pin, "cold stage used another warm seal")
    processes = {
        "warm": check_process(
            root,
            "WARM_PROCESS.json",
            args.warm_process_pin,
            warm,
            "warm",
            args.source_pin,
            warm["process_identity"],
            None,
        ),
        "cold": check_process(
            root,
            "COLD_PROCESS.json",
            args.cold_process_pin,
            cold,
            "cold",
            args.source_pin,
            cold["cold_process_identity"],
            args.warm_pin,
        ),
    }
    events = [
        json.loads(line)
        for line in (root / "NATIVE_TRACE.jsonl").read_text().splitlines()
    ]
    traces = {}
    for event in events:
        traces.setdefault(event["label"], []).append(event)
    require(
        len(traces) == 4
        and all(
            [e["event"] for e in values] == ["before", "after"]
            for values in traces.values()
        ),
        "native invocation count differs",
    )
    source_pins = {row["path"]: row["sha256"] for row in manifest["files"]}
    cases = {
        case: check_case(root, case, traces, source_pins, protocol)
        for case in ("no-update", "hold", "unknown")
    }
    counts = [
        struct.unpack("<QHhI", bytes.fromhex(value[0]["buffers_hex"][2]))[0]
        for value in traces.values()
    ]
    folds = sum(
        count
        for count, value in zip(counts, traces.values(), strict=True)
        if value[1]["status"] == 80
    )
    require(
        sum(counts) == 258
        and folds == 194
        and warm["costs"]["estimator_completed_input_rows"] == 258
        and warm["costs"]["estimator_fold_rows"] == 194,
        "input-validation/wide-fold accounting differs",
    )
    require(
        sum(value[1]["native_ns"] for value in traces.values())
        == warm["costs"]["estimator_native_ns"],
        "native LS time total differs",
    )
    require(
        sum(value["source_forward_calls"] for value in cases.values())
        == warm["costs"]["forward_calls"]
        == 226
        and sum(value["retained_targets"] for value in cases.values())
        == warm["costs"]["state_target_computations"]
        == 210,
        "forward/retained-target count differs",
    )
    require(
        (root / "COLD_NATIVE_TRACE.jsonl").read_bytes() == b""
        and cold["costs"]["forward_calls"]
        == cold["costs"]["estimator_calls"]
        == cold["costs"]["state_target_computations"]
        == 0,
        "cold added scientific calls",
    )
    require(
        before == {name: sha(root / name) for name in before},
        "read-only check altered scientific evidence",
    )
    check_files(args.source_root.resolve(), manifest["files"])
    require(
        all(
            sha(path) == pin
            for path, pin in (
                (args.manifest, args.source_pin),
                (root / "WARM_INDEX.json", args.warm_pin),
                (root / "WARM_PROCESS.json", args.warm_process_pin),
                (root / "COLD.json", args.cold_pin),
                (root / "COLD_PROCESS.json", args.cold_process_pin),
            )
        ),
        "externally pinned input changed during review",
    )
    return {
        "external_inputs_unchanged": True,
        "cases": cases,
        "wide_fold_rows": folds,
        "validated_input_rows": sum(counts),
        "scientific_files_unchanged": len(before),
        "producer_processes": {
            name: {
                key: value[key]
                for key in (
                    "status",
                    "wall_ns",
                    "cpu_ns",
                    "process_identity_before",
                    "process_identity_after",
                    "source_and_inputs_unchanged",
                )
            }
            for name, value in processes.items()
        },
    }


def main():
    parser = argparse.ArgumentParser()
    for name in ("root", "source-root", "manifest", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in (
        "source-pin",
        "warm-pin",
        "cold-pin",
        "warm-process-pin",
        "cold-process-pin",
    ):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    for protected in (args.root.resolve(), args.source_root.resolve()):
        require(
            protected not in output.parents and output != protected,
            "review output cannot alter science",
        )
    output.mkdir(parents=True, exist_ok=False)
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    result = {
        "status": "STARTED",
        "scope": "read-only stdlib audit; no producer imports, native/model calls or generated targets",
        "source_pin": args.source_pin,
        "warm_pin": args.warm_pin,
        "cold_pin": args.cold_pin,
        "warm_process_pin": args.warm_process_pin,
        "cold_process_pin": args.cold_process_pin,
    }
    (output / "ATTEMPT.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    try:
        result.update(inspect(args), status="PASS")
    except BaseException as error:
        result.update(
            status="FAIL",
            error=f"{type(error).__name__}: {error}",
            traceback=traceback.format_exc(),
        )
        raise
    finally:
        result.update(
            wall_ns=time.monotonic_ns() - start, cpu_ns=time.process_time_ns() - cpu
        )
        (output / "RESULT.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n"
        )


if __name__ == "__main__":
    main()
