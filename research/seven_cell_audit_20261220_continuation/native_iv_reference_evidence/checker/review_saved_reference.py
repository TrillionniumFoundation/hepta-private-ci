"""Read saved reference transcripts; never import or call fixture producers."""

import argparse
import hashlib
import json
import sys
import time
from fractions import Fraction as F
from pathlib import Path

from review_math import (
    input_frame,
    nearest_box,
    output_bytes,
    physical_moments,
    require,
    search_schedule,
)

SOURCE_PIN = "74bf4592316b52f991762e171d849f64587375764ef3653dfea27c4213829a80"
RESULT_PIN = "10f21009ae73ff935e842aabf6205fd28c653e3c88af17bc765876c685f226e5"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    watches = {}

    def read(path):
        raw = path.read_bytes()
        watches[str(path)] = (sha(raw), len(raw))
        return raw

    root = args.root.resolve()
    result_dir = root / "reference-result-v1"
    manifest_raw = read(root / "source-v1/SOURCE_MANIFEST.json")
    require(sha(manifest_raw) == SOURCE_PIN, "external source pin")
    manifest = json.loads(manifest_raw)
    result_raw = read(result_dir / "RESULT.json")
    require(sha(result_raw) == RESULT_PIN, "external result pin")
    result = json.loads(result_raw)
    require(result["status"] == "PASS_REFERENCE_ONLY", "scope")
    require(
        result["source_pin"] == SOURCE_PIN
        and result["new_native_calls"] == result["new_study_samples"] == 0,
        "recorded execution scope",
    )
    for name, entry in manifest["files"].items():
        for directory in (root / "source-v1/source", result_dir / "SOURCE_SNAPSHOT"):
            raw = read(directory / name)
            require(
                (sha(raw), len(raw)) == (entry["sha256"], entry["bytes"]),
                "source bytes: " + name,
            )
        require(result["source_after"][name] == entry["sha256"], "post source record")
    protocol = json.loads(read(root / "source-v1/source/protocol.json"))
    artifact = json.loads(read(result_dir / "ARTIFACT_MANIFEST.json"))
    for entry in artifact["files"]:
        raw = read(result_dir / entry["path"])
        require(
            (sha(raw), len(raw)) == (entry["sha256"], entry["bytes"]),
            "artifact: " + entry["path"],
        )
    launch = json.loads(read(root / "reference-launch-v1/RESULT.json"))
    require(
        launch["exit_code"] == 0 and launch["source_pin"] == SOURCE_PIN,
        "actual outer launch",
    )
    trace = [
        json.loads(line) for line in read(result_dir / "ABI_TRACE.jsonl").splitlines()
    ]
    require(len(trace) == 116, "58 raw pairs")
    saved = json.loads(read(result_dir / "VALID_CASES.json"))
    counts = {
        "candidate": 0,
        "hold": 0,
        "reject": 0,
        "rows": 0,
        "candidate_rows": 0,
        "validation_rows": 0,
        "comparisons": 0,
    }
    observed_names, per_case = [], {}
    for index in range(0, len(trace), 2):
        before, after = trace[index : index + 2]
        require(
            before["event"] == "before"
            and after["event"] == "after"
            and before["name"] == after["name"],
            "ordered trace pair",
        )
        name = before["name"]
        observed_names.append(name)
        inputs = [bytes.fromhex(value) for value in before["buffers_hex"]]
        outputs = [bytes.fromhex(value) for value in after["buffers_hex"]]
        rows, prior, visits = input_frame(*inputs)
        counts["validation_rows"] += visits
        expected_output = inputs[1]
        status = 0xFFFFFFFF
        if rows is None:
            counts["reject"] += 1
        else:
            require(
                rows == [tuple(row) for row in before["observations"]]
                and list(prior) == before["prior"],
                "raw observation identity",
            )
            counts["rows"] += len(rows)
            values, solution = physical_moments(rows)
            if solution is None:
                status, coeff = 0, list(prior)
                counts["hold"] += 1
            else:
                status = 240
                counts["candidate"] += 1
                counts["candidate_rows"] += len(rows)
                expected_output, coeff = output_bytes(values, solution, len(rows))
                counts["comparisons"] += search_schedule(
                    values["N_lambda"], values["D"], 64, 512
                )
                counts["comparisons"] += search_schedule(
                    values["N_omega"], values["D"], -768, 768
                )
            details = {
                "statistics": {k: str(v) for k, v in values.items()},
                "magnitude_bits": {k: abs(v).bit_length() for k, v in values.items()},
                "coefficients": coeff,
                "return_status": status,
                "unprojected_q8": None
                if solution is None
                else [str(x) for x in solution],
            }
            require(
                details == saved[name] == after["oracle"],
                "physical Fraction result: " + name,
            )
            per_case[name] = details
        require(
            after["returned"] == status and after["passed"] is True,
            "return status: " + name,
        )
        require(
            outputs == [inputs[0], expected_output, inputs[2]],
            "all payload bytes: " + name,
        )
    require(
        observed_names == protocol["valid_cases"] + protocol["rejection_cases"],
        "fixed declared order",
    )
    ratios = json.loads(read(result_dir / "RATIO_CASES.json"))
    require(len(ratios) == 44, "ratio count")
    for item in ratios:
        numerator, denominator = int(item["numerator"]), int(item["denominator"])
        expected = nearest_box(F(numerator, denominator), *item["box"])
        require(expected == item["actual"] == item["expected"], "ratio rounding")
        counts["comparisons"] += search_schedule(numerator, denominator, *item["box"])
    require(
        counts
        == {
            "candidate": 18,
            "hold": 6,
            "reject": 34,
            "rows": 3091,
            "candidate_rows": 2575,
            "validation_rows": 3622,
            "comparisons": 774,
        },
        "actual transcript counts",
    )
    require(
        result["cost"]
        == {
            "fraction_oracle_rows": 3091,
            "integer_moment_rows": 3091,
            "integer_threshold_comparisons": 774,
            "reference_HOLD": 6,
            "reference_abi_calls": 58,
            "reference_candidates": 18,
            "reference_validation_row_visits": 3622,
        },
        "recorded work count",
    )
    maximum_bits = {
        key: max(item["magnitude_bits"][key] for item in per_case.values())
        for key in ("A", "B", "C", "E", "Q", "D", "N_lambda", "N_omega")
    }
    require(
        maximum_bits == result["maximum_magnitude_bits"], "attained bit-width maxima"
    )
    for path, entry in watches.items():
        raw = Path(path).read_bytes()
        require((sha(raw), len(raw)) == entry, "source/result changed: " + path)
    report = {
        "status": "PASS_SAVED_REFERENCE_OFFLINE_REVIEW",
        "source_pin": SOURCE_PIN,
        "result_pin": RESULT_PIN,
        "counts": counts,
        "per_case": per_case,
        "maximum_magnitude_bits": maximum_bits,
        "source_and_artifacts_unchanged": True,
        "watched_files": len(watches),
        "new_native_calls": 0,
        "new_reference_abi_calls": 0,
        "new_fixture_frames": 0,
        "new_study_samples": 0,
        "additional_fraction_rows": 3091,
        "review_wall_ns": time.perf_counter_ns() - started,
        "review_cpu_ns": time.process_time_ns() - cpu,
        "checker_sha256": sha(Path(__file__).read_bytes()),
        "argv": sys.argv,
    }
    save(args.output / "REVIEW.json", report)
    save(
        args.output / "EVIDENCE_INDEX.json",
        {path: {"sha256": x[0], "bytes": x[1]} for path, x in watches.items()},
    )
    print(
        json.dumps(
            {
                key: report[key]
                for key in ("status", "new_native_calls", "additional_fraction_rows")
            }
        )
    )


if __name__ == "__main__":
    main()
