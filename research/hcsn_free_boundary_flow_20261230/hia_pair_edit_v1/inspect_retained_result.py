"""Inspect frozen HIA reports with stdlib only; never load or execute the ELF.

The pre-execution protocol and exact-byte oracle define the checks. This
post-execution inspector was written after collecting the reports; it is not a
second native qualification or an independent implementation of the backend.
Native post-call observations contain full-span length/SHA256, not raw bytes.
"""

import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform


PINS = {
    "PROTOCOL.json": "25aca069ee2dc9ffa4672567082cb4340b0c18e968e1cada8ec9fb33481c29c6",
    "pair_edit.core.json": "0ed2d080470ac2d2d102ce110ad25a368dd94b799664b598f73df7c38a566284",
    "WORKLOAD.json": "debb3df5ecff04b6905a6445e5355b286272404f64a14c988f95dee96720ff4f",
    "EXPECTED_BYTES.json": "a411ae60d8142d027bd7a6f8115f7247055e6785c3976131f34668410f9fe264",
    "ADMITTED_CORE.json": "5938e1907aec881ef96d7086d0ebe5aab3d88196dab5b439b48ff2a5f113d967",
    "MEASUREMENTS.json": "618134986e1368535310569ee6b5c762838919441d20a94410ff9d4d7f8478cf",
    "EVALUATION_RECEIPT.json": "5243e2ed272e1cfbb474f70eda7f4e5d411471a2f8165bfeea9e59de8a24ae82",
    "BUILD_EVIDENCE.json": "f41b6af48a1317897ec80cf9395ac0cd7bc64ae61dfa5d4bdab16e75af26dadd",
    "TOOL_CHAIN.json": "3fe479d48a43ee35d62e63ab7651c30367925697474f079c9413e1e819030e60",
    "pair_edit.so.base64": "97007cbb2c20abeae5a815646d19ea37add10311ec85e863031dc80c68fac887",
}
ELF_SHA256 = "88336b8b505219feb498f0f7d08d9eefd6e9f7a19a922a0957571bc4ca0055cd"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def inspect(root):
    identities = {}
    for name, expected in PINS.items():
        data = (root / name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        require(actual == expected, "pinned input differs: " + name)
        identities[name] = {"bytes": len(data), "sha256": actual}
    load = lambda name: json.loads((root / name).read_text())
    protocol = load("PROTOCOL.json")
    require(protocol["frozen"] is True, "protocol is not frozen")
    for name, expected in protocol["source_identities"].items():
        data = (root / name).read_bytes()
        require(len(data) == expected["bytes"], "source size differs: " + name)
        require(hashlib.sha256(data).hexdigest() == expected["sha256"], "source hash differs: " + name)
    require(load("pair_edit.core.json") == load("ADMITTED_CORE.json"), "admission changed Core structure")
    binary = base64.b64decode((root / "pair_edit.so.base64").read_text().strip(), validate=True)
    require(len(binary) == 13720 and binary[:4] == b"\x7fELF", "retained image format/size differs")
    require(hashlib.sha256(binary).hexdigest() == ELF_SHA256, "retained ELF identity differs")

    work = load("WORKLOAD.json")
    expected_cases = load("EXPECTED_BYTES.json")["cases"]
    measurements = load("MEASUREMENTS.json")
    receipt = load("EVALUATION_RECEIPT.json")
    build = load("BUILD_EVIDENCE.json")
    require(work["warmup_iterations"] == 0 and work["repetitions"] == 1, "workload repetition changed")
    require(len(expected_cases) == len(work["cases"]) == len(measurements["observations"]) == 16,
            "case count differs")
    require(measurements["planned_cases"] == 16 and measurements["planned_workload_complete"] is True,
            "workload incomplete")
    require(receipt["outcome"] == measurements["outcome"] == "unchanged", "unexpected evaluation outcome")
    require(receipt["adopted"] is False, "unexpected adoption")
    for key in ("report_complete", "planned_workload_complete", "termination_confirmed"):
        require(receipt[key] is True, "evaluation flag not true: " + key)
    require(measurements["universal_equivalence_or_native_refinement_proved"] is False,
            "unexpected universal proof claim")
    require(receipt["net_optimization_benefit_proved"] is False, "unexpected optimization proof claim")
    for data in (measurements, receipt):
        require(data["baseline_artifact"] == data["candidate_artifact"], "the arms are not identical")
        require(data["candidate_artifact"]["sha256"] == ELF_SHA256, "evaluated artifact differs")
    require(build["native_artifact"]["sha256"] == ELF_SHA256, "build artifact differs")
    require(build["native_build"]["artifact_bytes"] == 13720, "build byte count differs")
    require(receipt["measurements"]["sha256"] == PINS["MEASUREMENTS.json"], "receipt/measurement binding differs")

    rows = []
    statuses = Counter()
    for index, (oracle, case, observation) in enumerate(zip(expected_cases, work["cases"], measurements["observations"])):
        initial = bytes.fromhex(oracle["initial_hex"])
        words = [int(value) for value in oracle["arguments_u64_decimal"]]
        require(len(words) == 4 and all(0 <= value < 2**64 for value in words), "invalid oracle word")
        if len(initial) != 16:
            result, final = 2, initial
        elif [int.from_bytes(initial[:8], "little"), int.from_bytes(initial[8:], "little")] != words[:2]:
            result, final = 1, initial
        else:
            result = 0
            final = words[2].to_bytes(8, "little") + words[3].to_bytes(8, "little")
        digest = hashlib.sha256(final).hexdigest()
        require(result == oracle["expected_return"] and final.hex() == oracle["expected_hex"], "frozen byte oracle differs")
        require(len(final) == oracle["byte_length"] and digest == oracle["expected_sha256"], "frozen byte digest differs")
        args = [{"bytes_hex": initial.hex()}, *words]
        require(case["arguments"] == observation["arguments"] == args, "case arguments differ")
        require(case["function"] == observation["function"] == "replace_pair", "case function differs")
        require(observation["index"] == index, "case ordering differs")
        buffers = [{"argument": 0, "byte_length": len(final), "kind": "mutbuf", "sha256": digest}]
        expected = {"status": "returned", "values": [result], "buffers": buffers}
        require(case["expected"] == expected, "workload expectation differs")
        for arm in ("baseline_native", "candidate_native", "baseline_vm", "candidate_vm"):
            actual = observation[arm]
            for key, value in expected.items():
                require(actual[key] == value, f"{oracle['name']} {arm} differs at {key}")
            if arm.endswith("native"):
                require(actual["mismatch"] is False, "native mismatch flag")
            else:
                require(actual["ledger"]["input_sha256"] == PINS["ADMITTED_CORE.json"], "VM input identity differs")
        statuses[result] += 1
        rows.append({"index": index, "name": oracle["name"], "expected_return": result,
                     "byte_length": len(final), "expected_sha256": digest,
                     "all_four_observations_match": True,
                     "rejection_unchanged": final == initial if result else None})
    require(dict(statuses) == {0: 5, 1: 3, 2: 8}, "return-class counts differ")

    timings = {}
    native_calls = 0
    vm_cases = 0
    for arm in ("baseline", "candidate"):
        entry = measurements["native_runs"][arm]
        run = entry["normal"]
        report = run["report"]
        require(entry["traps"] == [], "unexpected native trap run")
        require(run["started"] is True and run["returncode"] == 0 and run["status"] == "returned",
                "native process did not return normally")
        require(run["termination_confirmed"] is True and report["complete"] is True,
                "native completion not established")
        require(report["artifact_sha256"] == ELF_SHA256, "native subprocess image differs")
        require(report["completed_cases"] == report["planned_cases"] == report["measured_calls"] == 16,
                "native call counts differ")
        require(report["warmup"] == 0 and report["repetitions"] == 1, "native repetition differs")
        require(report["observations"] == [row[arm + "_native"] for row in measurements["observations"]],
                "native report/summary observations differ")
        require(run["buffer_snapshots"] == [{"case": i, "buffers": row[arm + "_native"]["buffers"]}
                                            for i, row in enumerate(measurements["observations"])],
                "native full-buffer snapshots differ")
        elapsed = sum(int(row["elapsed_ns"]) for row in report["observations"])
        require(elapsed == int(report["total_native_ns"]) == int(entry["total_native_ns"]), "native timing sum differs")
        require(all(int(row["elapsed_ns"]) >= 0 for row in report["observations"]), "negative duration")
        native_calls += report["measured_calls"]
        reference = measurements["reference_runs"][arm]
        rreport = reference["report"]
        require(reference["started"] is True and reference["returncode"] == 0 and reference["status"] == "returned",
                "reference process did not return normally")
        require(reference["termination_confirmed"] is True and rreport["complete"] is True,
                "reference completion not established")
        require(rreport["native_code_executed"] is False and rreport["artifact_sha256"] == PINS["ADMITTED_CORE.json"],
                "reference execution identity differs")
        require(rreport["completed_cases"] == rreport["planned_cases"] == 16, "reference case count differs")
        require(rreport["observations"] == [row[arm + "_vm"] for row in measurements["observations"]],
                "reference report/summary differs")
        vm_cases += rreport["completed_cases"]
        timings[arm] = {"native_call_ns_including_ctypes": elapsed,
                        "native_subprocess_wall_ns": int(run["wall_ns"]),
                        "vm_subprocess_wall_ns": int(reference["wall_ns"])}

    tool_chain = load("TOOL_CHAIN.json")
    require(len(tool_chain["steps"]) == 4, "tool-chain length differs")
    for step in tool_chain["steps"]:
        response = step["response"]
        require(response["status"] == "completed", "incomplete HIA step")
        require(response["result"]["adopted"] is False, "HIA step adopted candidate")
    for index, claim in ((0, "core_admission"), (2, "encoding_check")):
        checks = tool_chain["steps"][index]["response"]["result"]["checks"]
        require(len(checks) == 1 and checks[0]["claim"] == claim and checks[0]["status"] == "proved",
                "required narrow verification claim differs")

    return {"schema": "hepta.hcsn.hia-pair-retained-inspection.v1", "passed": True,
            "inspector_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "inspector_runtime": {"implementation": platform.python_implementation(), "python": platform.python_version()},
            "inspector_was_written_after_native_execution": True,
            "inputs": identities, "unique_cases": 16, "native_calls_observed": native_calls,
            "vm_cases_observed": vm_cases, "native_rejection_calls_with_unchanged_full_span_hash": 22,
            "per_arm_return_counts": {str(k): v for k, v in sorted(statuses.items())},
            "all_case_observations_match": True, "case_results": rows, "timings": timings,
            "observation_scope": "complete external buffer byte length and SHA256; post-call raw buffer bytes are not returned by the public measurements",
            "same_native_artifact_both_arms": True, "independent_backends_compared": False,
            "postprocessor_new_native_calls": 0, "postprocessor_model_forward_calls": 0,
            "actual_checkpoint_edits": 0, "adopted": False,
            "universal_machine_refinement_proved": False, "speedup_or_net_benefit_proved": False,
            "failures": []}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        result = inspect(root)
    except Exception as error:
        result = {"schema": "hepta.hcsn.hia-pair-retained-inspection.v1", "passed": False,
                  "inspector_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "exception_type": type(error).__name__, "message": str(error),
                  "postprocessor_new_native_calls": 0}
    with args.output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True, ensure_ascii=False)
        handle.write("\n")
    print(json.dumps({"passed": result["passed"], "output": args.output.name,
                      "new_native_calls": 0}, sort_keys=True))
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
