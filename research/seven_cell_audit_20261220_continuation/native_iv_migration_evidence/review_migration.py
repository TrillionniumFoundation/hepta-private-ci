"""Independent offline Fraction audit of actual, externally released migration."""

import argparse
import json
import struct
import sys
import time
from pathlib import Path

from review_inputs import Reader, bind_sources, original_cases, sha
from review_math import input_frame, output_bytes, physical_moments, require


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def native_cost(number, ledger):
    outcomes = {"candidate": ledger["candidate"], "hold": ledger["hold"], "reject": 0}
    return {
        "attempted_calls": number,
        "returned_calls": number,
        "validated_abi_calls": number,
        "returned_statuses": dict(outcomes, other=0),
        "validated_statuses": outcomes,
        "completed_input_rows": number * 128,
        "candidate_fold_rows": ledger["candidate"] * 128,
        "native_ns": ledger["native_ns"],
    }


def raw_case(case, before, after, receipt, intent, restored, number):
    label = f"seed={case['seed']}/A={case['amplitude']}"
    require(before["event"] == "before" and after["event"] == "after", "paired trace")
    require(before["call"] == after["call"] == number, "call number")
    require(
        before["label"]
        == after["label"]
        == label
        == receipt["label"]
        == intent["label"],
        "case identity",
    )
    guards = [
        [(bytes([0x90 + i]) * 16).hex(), (bytes([0xD0 + i]) * 16).hex()]
        for i in range(3)
    ]
    require(before["guards_hex"] == after["guards_hex"] == guards, "six raw canaries")
    require(
        after["returned"] is True and after["abi_checks_passed"] is True,
        "actual completed ABI",
    )
    require(
        type(after["native_ns"]) is int and after["native_ns"] >= 0, "native interval"
    )
    raw = [bytes.fromhex(x) for x in before["buffers_hex"]]
    actual = [bytes.fromhex(x) for x in after["buffers_hex"]]
    rows, prior, visits = input_frame(*raw)
    expected_rows = [
        tuple(x["H"] + x["Z"] + [x["T"]] + x["U"] + x["U"]) for x in case["rows"]
    ]
    require(
        [x["index"] for x in case["rows"]] == list(range(128)), "original row indices"
    )
    require(
        rows == expected_rows and len(rows) == visits == 128 and prior == (64, 0),
        "exact original observations, W=U",
    )
    require(raw[1] == b"\xa5" * 240, "clean output buffer")
    for record in (receipt, intent, restored):
        require(
            record["source_sha256"] == sha(raw[0])
            and record["workspace_sha256"] == sha(raw[2]),
            "input bindings",
        )
    require(
        receipt["original_index_pin"]
        == intent["original_index_pin"]
        == restored["index_pin"]
        == case["index_pin"],
        "old case pin",
    )
    require(
        restored["seed"] == case["seed"]
        and restored["amplitude_q24"] == case["amplitude"],
        "restored order",
    )
    return label, raw, actual, rows, prior


def old_expected(case, rows, prior, initial_output):
    values, solution = physical_moments(rows)
    old = case["model"]
    old_moments = {key: int(old["moments"][key]) for key in ("A", "B", "C", "E")}
    old_moments.update(
        Q=int(old["moments"]["instrument_energy"]), D=int(old["moments"]["determinant"])
    )
    require(
        all(values[key] == value for key, value in old_moments.items()),
        "old moment physical recomputation",
    )
    if solution is None:
        require(old["disposition"] == "HOLD", "old noninformative result")
        status, expected, coefficients = 0, initial_output, list(prior)
        details = {
            "statistics": {k: str(v) for k, v in old_moments.items()},
            "coefficients": coefficients,
            "return_status": status,
        }
    else:
        require(
            old["disposition"] in ("candidate", "unchanged"), "old informative result"
        )
        require(int(old["denominator"]) == values["D"], "old denominator")
        require(
            [int(x) for x in old["numerators"]]
            == [values["N_lambda"], values["N_omega"]],
            "old numerators",
        )
        expected, coefficients = output_bytes(values, solution, 128)
        status = 240
        details = {
            "statistics": {k: str(v) for k, v in values.items()},
            "coefficients": coefficients,
            "return_status": status,
        }
    require(
        old["coefficients_q8"] == coefficients
        and struct.unpack("<Hh", case["coefficients"]) == tuple(coefficients),
        "old coefficients JSON and binary",
    )
    return values, expected, coefficients, status, details


def audit_case(case, before, after, receipt, intent, restored, number, ledger):
    label, raw, actual, rows, prior = raw_case(
        case, before, after, receipt, intent, restored, number
    )
    values, expected, coefficients, status, details = old_expected(
        case, rows, prior, raw[1]
    )
    require(
        receipt["old_host_detail"] == intent["old_host_detail"] == details,
        "retained old fields",
    )
    require(
        after["status"] == status and actual == [raw[0], expected, raw[2]],
        "full raw source/output/workspace",
    )
    require(
        receipt["status"] == "PASS" and intent["status"] == "STARTED",
        "actual case receipts",
    )
    require(
        receipt["actual_output_hex"]
        == receipt["expected_output_hex"]
        == expected.hex(),
        "all 240 compared bytes",
    )
    require(
        receipt["actual_return_status"]
        == receipt["expected_return_status"]
        == restored["original_return_status"]
        == status,
        "return status bindings",
    )
    require(receipt["native_call"] == number, "native return identity")
    ledger["native_ns"] += after["native_ns"]
    ledger["hold" if status == 0 else "candidate"] += 1
    require(
        receipt["native_cost_after"] == native_cost(number, ledger),
        "per-case accumulated native cost",
    )
    return {
        "label": label,
        "index_pin": case["index_pin"],
        "statistics": {k: str(v) for k, v in values.items()},
        "coefficients_q8": coefficients,
        "return_status": status,
        "native_ns": after["native_ns"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("result-root", "source-capsule", "study-root", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("result-pin", "source-pin"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--authorized-saved-trace", action="store_true")
    args = parser.parse_args()
    require(
        args.authorized_saved_trace and not sys.flags.optimize,
        "external release and unoptimized checker required",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    reader = Reader()
    actual, protocol, captured = bind_sources(args, reader)
    cases = original_cases(args, reader, protocol)
    trace = reader.jsonl(args.result_root / "NATIVE_TRACE.jsonl")
    receipts = reader.jsonl(args.result_root / "CASE_RESULTS.jsonl")
    intents = reader.jsonl(args.result_root / "CASE_INTENTS.jsonl")
    restored = reader.json(args.result_root / "ALL_CASES_RESTORED.json")
    require(
        len(trace) == 64
        and len(cases) == len(receipts) == len(intents) == len(restored["cases"]) == 32,
        "complete actual migration evidence",
    )
    require(
        restored["native_calls_before"] == 0 and restored["case_count"] == 32,
        "all cases before calls",
    )
    require(
        restored["original_fit_pin"]
        == protocol["original_study"]["root_files"]["FIT_SEAL.json"],
        "pre-call original fit binding",
    )
    ledger = {"candidate": 0, "hold": 0, "native_ns": 0}
    independent = []
    for index, case in enumerate(cases):
        independent.append(
            audit_case(
                case,
                trace[2 * index],
                trace[2 * index + 1],
                receipts[index],
                intents[index],
                restored["cases"][index],
                index + 1,
                ledger,
            )
        )
    require(
        actual["native_cost"] == native_cost(32, ledger), "complete actual native costs"
    )
    require(
        actual["decisions"]
        == actual["completed_decisions"]
        == {k: ledger[k] for k in ("candidate", "hold")},
        "decision totals",
    )
    expected_cost = {
        "original_run_receipts_restored": 8,
        "case_capsules_restored": 32,
        "observation_rows_packed": 4096,
        "stored_candidate_encodings": 32,
        "cases_started": 32,
        "cases_matched": 32,
        "compared_output_bytes": 7680,
    }
    require(actual["cost"] == expected_cost, "host case/row/byte counts")
    require(
        restored["cost_before_native"]
        == dict(
            expected_cost, cases_started=0, cases_matched=0, compared_output_bytes=0
        ),
        "before-native cost",
    )
    for key in (
        "new_study_samples",
        "new_teacher_steps",
        "new_forward_rollouts",
        "new_host_fits",
        "adoptions",
        "new_statistical_units",
    ):
        require(actual[key] == 0, "no new scientific action: " + key)
    require(actual["original_statistical_units"] == 8, "original statistical units")
    require(
        actual["wall_ns"] >= ledger["native_ns"] >= 0 and actual["process_cpu_ns"] >= 0,
        "timing scope",
    )
    reader.unchanged()
    result = {
        "status": "PASS_OFFLINE_ACTUAL_MIGRATION_REVIEW",
        "source_pin": args.source_pin,
        "result_pin": args.result_pin,
        "argv": sys.argv,
        "native_cost": actual["native_cost"],
        "host_migration_cost": actual["cost"],
        "input_cost": captured["cost"],
        "original_statistical_units": 8,
        "new_statistical_units": 0,
        "original_cpu_ns": actual["process_cpu_ns"],
        "original_wall_ns": actual["wall_ns"],
        "new_native_calls": 0,
        "new_fixture_frames": 0,
        "new_study_samples": 0,
        "additional_offline_fraction_rows": 4096,
        "cases": independent,
        "evidence_files_unchanged": len(reader.files),
        "review_cpu_ns": time.process_time_ns() - cpu,
        "review_wall_ns": time.perf_counter_ns() - started,
        "limits": [
            "Existing cases only; no additional quality evidence or adoption.",
            "Independent recomputation reads existing bytes and imports no producer or native library.",
        ],
    }
    save(args.output / "REVIEW.json", result)
    save(args.output / "EVIDENCE_INDEX.json", reader.files)
    print(
        json.dumps(
            {k: result[k] for k in ("status", "native_cost", "new_native_calls")}
        )
    )


if __name__ == "__main__":
    main()
