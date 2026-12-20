"""Independently audit sealed actual IV-W calls; no native library is loaded."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from provenance import Reader, check_all
from review_math import input_frame, output_bytes, physical_moments, require


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def read_jsonl(reader, path):
    return [json.loads(line) for line in reader.raw(path).splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in (
        "source-capsule",
        "reference-capsule",
        "build",
        "native-result",
        "output",
    ):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("source-pin", "reference-pin", "build-pin", "result-pin"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--authorized-saved-trace", action="store_true")
    args = parser.parse_args()
    require(
        args.authorized_saved_trace,
        "root release of existing actual transcript required",
    )
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    reader = Reader()
    (
        source,
        reference,
        build,
        actual,
        protocol,
        ref_protocol,
        compile_cost,
        link_cost,
    ) = check_all(args, reader)
    require(
        protocol["row_format"] == "<iiiiHhhhh" and protocol["output_bytes"] == 240,
        "IV-W ABI profile",
    )
    trace = read_jsonl(reader, args.native_result / "NATIVE_TRACE.jsonl")
    valid = read_jsonl(reader, args.native_result / "VALID_CASES.jsonl")
    rejected = read_jsonl(reader, args.native_result / "REJECTION_CASES.jsonl")
    require(
        len(trace) == 116 and len(valid) == 24 and len(rejected) == 34,
        "complete actual 58-call evidence",
    )
    expected_names = ref_protocol["valid_cases"] + ref_protocol["rejection_cases"]
    require(
        [x["name"] for x in valid] == ref_protocol["valid_cases"], "saved valid order"
    )
    require(
        [x["name"] for x in rejected] == ref_protocol["rejection_cases"],
        "saved reject order",
    )
    records = {x["name"]: x for x in valid + rejected}
    require(len(records) == 58, "unique actual cases")
    guards = [
        [(bytes([0x90 + i]) * 16).hex(), (bytes([0xD0 + i]) * 16).hex()]
        for i in range(3)
    ]
    decisions = {"candidate": 0, "hold": 0, "reject": 0}
    native_ns = input_rows = fold_rows = 0
    independent = {}
    for index, name in enumerate(expected_names, 1):
        before, after = trace[2 * (index - 1) : 2 * index]
        require(
            before["event"] == "before" and after["event"] == "after", "paired events"
        )
        require(
            before["call"] == after["call"] == index
            and before["label"] == after["label"] == name,
            "call identity",
        )
        require(
            before["guards_hex"] == after["guards_hex"] == guards,
            "six exact unchanged canaries",
        )
        require(
            after["returned"] is True and after["abi_checks_passed"] is True,
            "actual completion/ABI bookkeeping",
        )
        require(
            type(after["native_ns"]) is int and after["native_ns"] >= 0, "call interval"
        )
        native_ns += after["native_ns"]
        inputs = [bytes.fromhex(x) for x in before["buffers_hex"]]
        outputs = [bytes.fromhex(x) for x in after["buffers_hex"]]
        rows, prior, _visits = input_frame(*inputs)
        status, expected_output = 0xFFFFFFFF, inputs[1]
        record = records[name]
        require(
            record["call"] == index and record["passed"] is True, "per-case receipt"
        )
        if rows is None:
            require(
                name in ref_protocol["rejection_cases"],
                "invalid raw input belongs to rejection set",
            )
            decisions["reject"] += 1
        else:
            require(
                name in ref_protocol["valid_cases"],
                "valid raw input belongs to valid set",
            )
            require(
                rows == [tuple(row) for row in record["observations"]]
                and list(prior) == record["prior"],
                "saved observation/prior binding",
            )
            input_rows += len(rows)
            values, solution = physical_moments(rows)
            if solution is None:
                status, coeff = 0, list(prior)
                decisions["hold"] += 1
            else:
                status = 240
                decisions["candidate"] += 1
                fold_rows += len(rows)
                expected_output, coeff = output_bytes(values, solution, len(rows))
            details = {
                "statistics": {key: str(value) for key, value in values.items()},
                "magnitude_bits": {
                    key: abs(value).bit_length() for key, value in values.items()
                },
                "coefficients": coeff,
                "return_status": status,
                "unprojected_q8": None
                if solution is None
                else [str(x) for x in solution],
            }
            require(
                details == record["oracle"],
                "independent physical Fraction arithmetic: " + name,
            )
            require(
                record["expected_status"] == status
                and record["expected_output_hex"] == expected_output.hex(),
                "saved oracle bytes",
            )
            independent[name] = details
        require(after["status"] == status, "actual native decision: " + name)
        require(
            outputs == [inputs[0], expected_output, inputs[2]],
            "all source/output/workspace bytes: " + name,
        )
        if status != 240:
            require(inputs == outputs, "zero-write HOLD/reject")
    require(
        decisions == {"candidate": 18, "hold": 6, "reject": 34}
        and input_rows == 3091
        and fold_rows == 2575,
        "actual outcome and row totals",
    )
    transport = {
        "attempted_calls": 58,
        "returned_calls": 58,
        "returned_statuses": dict(decisions, other=0),
        "validated_abi_calls": 58,
        "validated_statuses": decisions,
        "completed_input_rows": input_rows,
        "candidate_fold_rows": fold_rows,
        "native_ns": native_ns,
    }
    require(
        actual["native_calls"] == 58 and actual["native_elapsed_ns"] == native_ns,
        "actual calls/time aggregate",
    )
    require(actual["native_cost"] == transport, "all native ledger fields")
    require(
        actual["completed"]
        == {
            "candidate_cases": 18,
            "hold_cases": 6,
            "rejected_cases": 34,
            "valid_completed_input_rows": 3091,
            "candidate_fold_rows": 2575,
        },
        "verifier completion ledger",
    )
    require(
        actual["fraction_oracle_cost"] == {"fraction_oracle_rows": 3091},
        "original host oracle cost",
    )
    max_bits = {
        key: max(x["magnitude_bits"][key] for x in independent.values())
        for key in ("A", "B", "C", "E", "Q", "D", "N_lambda", "N_omega")
    }
    require(actual["max_D_bits"] == max_bits["D"] == 134, "attained denominator width")
    require(
        actual["max_numerator_bits"]
        == max(max_bits["N_lambda"], max_bits["N_omega"])
        == 142,
        "attained numerator width",
    )
    require(
        actual["formal_training_or_confirmation_samples"] == actual["adoptions"] == 0,
        "qualification is not learning/adoption",
    )
    require(
        independent["mixed_exact_512"] == independent["mixed_exact_reversed_512"],
        "summation order invariance",
    )
    require(
        independent["exact_single_x"] == independent["alternate_prior"],
        "prior does not alter estimator",
    )
    require(
        independent["unchanged_candidate"]["coefficients"] == [64, 0]
        and independent["unchanged_candidate"]["return_status"] == 240,
        "unchanged candidate is not progress",
    )
    reader.unchanged()
    report = {
        "status": "PASS_OFFLINE_ACTUAL_NATIVE_IV_REVIEW",
        "argv": sys.argv,
        "source_pin": args.source_pin,
        "reference_pin": args.reference_pin,
        "build_pin": args.build_pin,
        "result_pin": args.result_pin,
        "source_publication": source["publication_commit"],
        "reference_publication": reference["publication_commit"],
        "library_sha256": build["library_sha256"],
        "native_cost": transport,
        "maximum_magnitude_bits": max_bits,
        "independent_cases": independent,
        "original_build_cost": {
            key: build[key]
            for key in (
                "wall_elapsed_ns",
                "host_process_cpu_ns",
                "child_user_seconds",
                "child_system_seconds",
            )
        },
        "compile_subphase_cost": {
            key: compile_cost[key]
            for key in (
                "wall_ns",
                "parent_cpu_ns",
                "child_user_seconds",
                "child_system_seconds",
            )
        },
        "link_subphase_cost": {
            key: link_cost[key]
            for key in (
                "wall_ns",
                "parent_cpu_ns",
                "child_user_seconds",
                "child_system_seconds",
            )
        },
        "original_qualification_cost": {
            key: actual[key]
            for key in ("wall_elapsed_ns", "process_cpu_ns", "max_rss_kib")
        },
        "cost_scope": "Subphase intervals are contained in parent totals, not additional. Rejected prefix row work is not exposed by native ABI.",
        "evidence_files_unchanged": len(reader.watches),
        "new_native_calls": 0,
        "new_fixture_frames": 0,
        "new_study_samples": 0,
        "additional_offline_fraction_rows": 3091,
        "review_cpu_ns": time.process_time_ns() - cpu,
        "review_wall_ns": time.perf_counter_ns() - started,
        "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "limits": [
            "Numerical qualification only; not instrument exogeneity, learning quality, owner adoption, or RSI.",
            "This reads original raw calls; it is not an additional native execution or additional statistical sample.",
        ],
    }
    save(args.output / "REVIEW.json", report)
    save(args.output / "EVIDENCE_INDEX.json", reader.watches)
    print(
        json.dumps(
            {
                key: report[key]
                for key in ("status", "library_sha256", "new_native_calls")
            }
        )
    )


if __name__ == "__main__":
    main()
