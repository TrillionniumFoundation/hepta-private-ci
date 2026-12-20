"""Check actual SQLite/admission/replay bytes; execute no scientific module."""

import argparse
import hashlib
import json
import struct
import time
import traceback
from pathlib import Path

from owner_evidence import (
    database,
    digest,
    intents,
    parameter_identity,
    partition_digest,
    pinned,
    read,
    require,
    session_record,
    sha,
    verify_files,
)
from owner_process_evidence import check_processes
from owner_replay import check_serving


def training_check(root, protocol, case, sealed, source, source_identity, prepared):
    target = root / case
    training = session_record(prepared, "training-observations")
    dataset = read(target / "TRAINING_DATASET.json")
    manifest = read(target / "OBSERVATION_MANIFEST.json")
    require(
        training["payload"]["protocol_digest"] == digest(protocol)
        and training["payload"]["case"] == case,
        "training protocol/case",
    )
    require(
        training["payload"]["external_observations"] == dataset["external_observations"]
        and training["session_digest"] == dataset["session_digest"],
        "targets actually retained in owner request",
    )
    require(
        digest(dataset) == sealed["dataset_digest"] == manifest["dataset"]
        and digest(manifest) == sealed["observation_manifest_digest"],
        "owner dataset and observation manifest digests",
    )
    original = intents(prepared)
    require(len(original) == 64, "exactly 64 original observations")
    binding = training["bindings"]["pred"]
    part = partition_digest(binding["partition"])
    require(binding["identity"] == source_identity, "training source identity")
    clock = binding["execution_binding"]
    available, tick, previous = clock["start_us"], 0, [0, 0]
    actual_rows, references = dataset["external_observations"]["rows"], []
    for i, row in enumerate(actual_rows):
        require(
            row["index"] == i and row["H"] == previous, "external observation order"
        )
        previous = row["Z"]
        available += row["T"] * 1000
        tick += row["T"]
        key = (part, f"observation:{i:03d}")
        raw, payload, receipt = original[key]
        expected_event = {
            "cursor": i,
            "available_us": available,
            "clock_identity": [
                clock["contract"][k] for k in ("owner_id", "clock_domain", "boot_id")
            ],
            "values": [v / 4096 for v in row["U"]],
        }
        require(
            payload == {"operation": "observe", "event": expected_event},
            "committed source event differs from external observation input",
        )
        require(
            receipt["identity_digest"] == digest(source_identity)
            and receipt["session"]
            == {
                "request_id": "training-observations",
                "session_digest": training["session_digest"],
            },
            "training step model and parent binding",
        )
        require(
            receipt["population"]["logical_epoch"] == 0
            and receipt["output"]["step_ticks_q8"] == row["T"]
            and receipt["output"]["elapsed_ticks_q8"] == tick,
            "training clock and epoch",
        )
        references.append(
            {
                "partition": part,
                "request": key[1],
                "payload_sha256": hashlib.sha256(raw["payload"].encode()).hexdigest(),
                "receipt_sha256": hashlib.sha256(raw["receipt"].encode()).hexdigest(),
            }
        )
    require(
        len(actual_rows) == 64
        and references == manifest["rows"] == dataset["committed_references"],
        "all original bytes match exact manifest",
    )
    fit = read(target / "NATIVE_FIT.json")
    packed = b"".join(
        struct.pack("<iiiiHhh", *r["H"], *r["Z"], r["T"], *r["U"]) for r in actual_rows
    )
    require(
        fit["before"]["buffers_hex"][0] == packed.hex(),
        "native fit input is the owner dataset",
    )
    require(
        fit["before"]["buffers_hex"][2]
        == struct.pack("<QHhI", 64, source["lambda_q8"], source["omega_q8"], 1).hex(),
        "native prior/workspace",
    )
    require(
        fit["before"]["guards_hex"] == fit["after"]["guards_hex"]
        and all(
            fit["before"]["buffers_hex"][i] == fit["after"]["buffers_hex"][i]
            for i in (0, 2)
        ),
        "native inputs and adjacent bytes preserved",
    )
    return training, dataset, manifest, fit, set(original)


def check_case(root, protocol, index, admission, cold, case):
    target, sealed = root / case, index["cases"][case]
    source, source_identity = parameter_identity(
        target / "source.parameters.json", sealed["source"]
    )
    candidate, candidate_identity = None, None
    if sealed["candidate"] is not None:
        candidate, candidate_identity = parameter_identity(
            target / "candidate.parameters.json", sealed["candidate"]
        )
    else:
        require(
            not (target / "candidate.parameters.json").exists(),
            "NoUpdate must not create an artifact",
        )
    snapshots = {
        name: database(path)
        for name, path in {
            "prepared": target / "PREPARED_OWNER.sqlite",
            "admitted": target / "admission/ADMITTED_OWNER.sqlite",
            "cold": target / "cold/COLD_OWNER.sqlite",
            "live": target / "owner.sqlite",
        }.items()
    }
    require(
        snapshots["live"] == snapshots["cold"],
        "final owner equals retained cold snapshot",
    )
    prepared, final = snapshots["prepared"], snapshots["cold"]
    require(
        digest(prepared) == sealed["prepared_state_sha256"],
        "sealed initial owner image",
    )
    require(
        digest(snapshots["admitted"])
        == admission["cases"][case]["state_after_warm_sha256"],
        "sealed admitted owner image",
    )
    require(
        digest(final) == cold["cases"][case]["final_owner_state_sha256"],
        "sealed final owner image",
    )
    training, dataset, manifest, fit, training_set = training_check(
        root, protocol, case, sealed, source, source_identity, prepared
    )
    if candidate is not None:
        raw_candidate = bytes.fromhex(fit["after"]["buffers_hex"][1])
        header = struct.unpack_from("<IIHhI", raw_candidate)
        require(
            fit["status"] == 80
            and header == (1, 1, candidate["lambda_q8"], candidate["omega_q8"], 64),
            "native output bytes became actual parameters",
        )
        require(
            fit["candidate"]["coefficients"]
            == [candidate["lambda_q8"], candidate["omega_q8"]]
            and candidate["generation"] == source["generation"] + 1,
            "native candidate generation",
        )
        require(
            candidate["lineage"]["source_artifact"] == sealed["source"]["sha256"]
            and candidate["lineage"]["source_identity"] == digest(source_identity)
            and candidate["lineage"]["dataset"] == digest(dataset)
            and candidate["lineage"]["observations"] == digest(manifest),
            "candidate complete lineage",
        )
    else:
        require(
            fit["status"] == 0
            and fit["before"]["buffers_hex"] == fit["after"]["buffers_hex"],
            "fixed zero-information NoUpdate",
        )
    branch = admission["cases"][case]["branch"]
    require(
        branch
        == cold["cases"][case]["branch"]
        == protocol["cases"][case]["intended_branch"],
        "all three predeclared branches actually occurred",
    )
    accepted = branch == "ADOPT"
    current = {row["cell_id"]: row for row in final["population_current"]}
    require(
        set(current) == {"perc", "mem", "pred", "ctrl", "verify", "act", "learn"},
        "exactly seven declared responsibilities",
    )
    active_identity = candidate_identity if accepted else source_identity
    require(
        json.loads(current["pred"]["identity"]) == active_identity
        and current["pred"]["epoch"] == int(accepted),
        "actual current parameter version",
    )
    for name, original in (
        (row["cell_id"], row) for row in prepared["population_current"]
    ):
        if name != "pred":
            require(current[name] == original, "unrelated responsibility changed")
    consumed = {
        (row["partition"], row["request"]) for row in final["population_consumed"]
    }
    require(
        consumed == (training_set if accepted else set()),
        "exact 64 training observations consumed only on adoption",
    )
    for stage in ("admitted", "cold"):
        require(
            session_record(snapshots[stage], "training-observations") == training,
            "historical training request version changed",
        )
        require(
            len(intents(snapshots[stage])) == (66 if stage == "admitted" else 68),
            "only the prescribed serving calls were added",
        )
    training_parts = {
        partition_digest(value["partition"]) for value in training["bindings"].values()
    }
    require(
        [row for row in prepared["cells"] if row["partition"] in training_parts]
        == [row for row in final["cells"] if row["partition"] in training_parts],
        "all historical training states survive adoption and cold restart",
    )
    serving = check_serving(
        root,
        case,
        snapshots,
        source_identity,
        candidate_identity,
        admission,
        cold,
        training_set,
    )
    return {
        "branch": branch,
        "source_identity": digest(source_identity),
        "candidate_identity": digest(candidate_identity)
        if candidate_identity is not None
        else None,
        "owner_training_observations": 64,
        "fit_status": fit["status"],
        "actual_parameters": fit.get("candidate", {}).get("coefficients"),
        **serving,
    }


def costs(root, protocol, process_pins, source_pin, admission, cold):
    records = {
        stage: pinned(root / (stage.upper() + "_PROCESS.json"), process_pins[stage])
        for stage in ("prepare", "evaluate", "admit", "cold")
    }
    require(
        all(
            row["status"] == "PASS"
            and row["source_and_external_inputs_unchanged"] is True
            for row in records.values()
        ),
        "all actual stage processes and source postchecks passed",
    )
    expected = {
        "prepare": (192, 3, 192),
        "evaluate": (640, 0, 384),
        "admit": (6, 0, 0),
        "cold": (6, 0, 0),
    }
    for stage, wanted in expected.items():
        row = records[stage]["costs"]
        require(
            set(row["case_finalizers"]) == set(protocol["cases"]),
            "every case included in actual cost ledger",
        )
        require(
            (
                row["actual_forward_native_calls"],
                row["actual_estimator_native_calls"],
                row["generated_state_targets"],
            )
            == wanted,
            "actual stage calls and labels match retained ledger",
        )
        require(
            row["actual_forward_native_calls"]
            == sum(
                value.get("forward_native_calls", value.get("actual_native_calls", 0))
                for value in row["case_finalizers"].values()
            ),
            "cost ledger sums all actual cases",
        )
    trace = [
        json.loads(line)
        for line in (root / "NATIVE_FIT_TRACE.jsonl").read_text().splitlines()
    ]
    expected_trace = []
    for case in protocol["cases"]:
        result = read(root / case / "NATIVE_FIT.json")
        expected_trace.extend([result["before"], result["after"]])
    require(
        trace == expected_trace
        and [row["call"] for row in trace if row["event"] == "after"] == [1, 2, 3],
        "every native estimator raw trace retained exactly once",
    )
    return {
        "stages": records,
        "process_pins": process_pins,
        "process_evidence": check_processes(root, records, source_pin, admission, cold),
        "actual_forward_native_calls": 844,
        "actual_estimator_native_calls": 3,
        "state_targets": 576,
        "full_replays": 12,
        "native_estimator_trace_events": len(trace),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "source-root", "source-manifest", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    for name in (
        "index-pin",
        "evaluation-pin",
        "admission-pin",
        "cold-pin",
        "source-pin",
    ):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--process-pin", action="append", required=True)
    args = parser.parse_args()
    process_pins = {}
    for entry in args.process_pin:
        stage, separator, pin = entry.partition("=")
        require(
            separator == "=" and stage not in process_pins and len(pin) == 64,
            "unique stage=sha256 process pin",
        )
        process_pins[stage] = pin
    require(
        set(process_pins) == {"prepare", "evaluate", "admit", "cold"},
        "four external process pins required",
    )
    root, output = args.root.resolve(), args.output.resolve()
    require(
        not output.is_relative_to(root)
        and not output.is_relative_to(args.source_root.resolve()),
        "checker output must be outside scientific artifacts/source",
    )
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    report, watched = (
        {
            "status": "FAIL",
            "new_model_calls": 0,
            "new_state_targets": 0,
            "implementation_imports": 0,
        },
        {},
    )
    try:
        source = pinned(args.source_manifest, args.source_pin)
        verify_files(args.source_root.resolve(), source["files"])
        index = pinned(root / "INDEX.json", args.index_pin)
        evaluation = pinned(root / "EVALUATION.json", args.evaluation_pin)
        admission = pinned(root / "ADMISSION.json", args.admission_pin)
        cold = pinned(root / "COLD.json", args.cold_pin)
        require(
            evaluation["index_sha256"] == args.index_pin
            and admission["index_sha256"] == args.index_pin
            and admission["evaluation_sha256"] == args.evaluation_pin
            and cold["admission_sha256"] == args.admission_pin,
            "external stage chain",
        )
        for record in (index, evaluation, admission, cold):
            verify_files(root, record["files"])
        protocol = pinned(root / "PROTOCOL.json", index["protocol_sha256"])
        require(
            set(protocol["cases"])
            == set(index["cases"])
            == set(evaluation["cases"])
            == set(admission["cases"])
            == set(cold["cases"])
            == {"adopt", "hold-shift", "no-information"},
            "complete fixed three-case cohort",
        )
        watched = {str(path): sha(path) for path in root.rglob("*") if path.is_file()}
        results = {
            case: check_case(root, protocol, index, admission, cold, case)
            for case in protocol["cases"]
        }
        require(
            sum(row["full_replays"] for row in results.values()) == 12
            and sum(row["consumed_training"] for row in results.values()) == 64,
            "all twelve retries and exact sole consumption",
        )
        report.update(
            status="PASS",
            cases=results,
            cost_evidence=costs(
                root, protocol, process_pins, args.source_pin, admission, cold
            ),
            source_manifest_sha256=args.source_pin,
            index_sha256=args.index_pin,
            evaluation_sha256=args.evaluation_pin,
            admission_sha256=args.admission_pin,
            cold_sha256=args.cold_pin,
        )
    except BaseException:  # noqa: BLE001
        report["error"] = traceback.format_exc()
    finally:
        unchanged = all(
            Path(path).exists() and sha(Path(path)) == expected
            for path, expected in watched.items()
        )
        if not unchanged:
            report.update(
                status="FAIL", error="scientific evidence bytes changed while reading"
            )
        report.update(
            scientific_files_unchanged=unchanged,
            watched_file_count=len(watched),
            wall_seconds=time.perf_counter() - started,
            checker_sources={
                path.name: sha(path) for path in Path(__file__).parent.glob("*.py")
            },
            scope="standalone retained-owner consistency check; numerical oracle is a separate review; no original implementation imports, no new native/model/data execution",
        )
        with (output / "RESULT.json").open("x") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    print(
        json.dumps(
            {
                key: report[key]
                for key in ("status", "scientific_files_unchanged", "wall_seconds")
            }
        )
    )
    if report["status"] != "PASS":
        raise RuntimeError("retained owner review failed; see immutable RESULT.json")


if __name__ == "__main__":
    main()
