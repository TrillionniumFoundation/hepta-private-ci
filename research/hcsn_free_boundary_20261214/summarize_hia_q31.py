"""Recheck retained HIA observations against frozen integer workload bytes.

No compilation, network calls, training or adoption. Private raw capture stays
outside the repository; published derivatives identify all omitted/redacted data.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
EXPECTED = {
    "measurements": "512f7aa045b4a2f49200288b247a79a221e4e5bc6d71fd63ae354258aae9523d",
    "evaluation_receipt": "3c7bf9b5108d68d029180fdc92bae83022bbe2cfe69fefbdd6610c2f5a2fef17",
    "cost_ledger": "c91e83c916cd874e697682126a208e5969bb40addd0ac2983c8ff6cf900157dc",
    "build_receipt": "152e8ac26469cfe876817a6faf1c67a8bfb86d26dfc7a84a32f39608edd72d74",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_horner(coefficients, value):
    accumulator = coefficients[-1]
    for coefficient in reversed(coefficients[:-1]):
        product = accumulator * value
        magnitude = (abs(product) + (1 << 30)) // (1 << 31)
        accumulator = coefficient + (-magnitude if product < 0 else magnitude)
    return accumulator


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True, help="Fresh destination")
    args = parser.parse_args()
    capture = json.loads(args.capture.read_text())
    artifacts, sources = {}, {}
    for name, expected in EXPECTED.items():
        row = capture["artifacts"][name]
        raw = row["content"].encode()
        assert row["complete"] and digest(raw) == row["artifact"]["sha256"] == expected
        artifacts[name] = json.loads(raw)
        sources[name] = {"artifact": row["artifact"], "raw_bytes": len(raw), "raw_sha256_verified": True}
    preparation = json.loads((HERE / "hia_q31_v1/preparation.json").read_text())
    for name, identity in preparation["files"].items():
        raw = (HERE / "hia_q31_v1" / name).read_bytes()
        assert len(raw) == identity["bytes"] and digest(raw) == identity["sha256"]
    workload = json.loads((HERE / "hia_q31_v1/workload.json").read_text())
    reference_raw = (HERE / "fixed_point_contact_v1.json").read_bytes()
    assert digest(reference_raw) == preparation["reference_sha256"]
    reference = json.loads(reference_raw)
    core = json.loads((HERE / "hia_q31_v1/contact_q31.core.json").read_text())
    canonical_sha = digest(json.dumps(core, sort_keys=True, separators=(",", ":")).encode())
    measured, evaluated = artifacts["measurements"], artifacts["evaluation_receipt"]
    build, ledger = artifacts["build_receipt"], artifacts["cost_ledger"]
    assert canonical_sha == build["core_sha256"] == evaluated["candidate_core_sha256"]
    assert evaluated["candidate_core_sha256"] == evaluated["baseline_core_sha256"]
    assert measured["context"] == evaluated["context"] == build["context"] == ledger["context"]
    native = build["native_artifact"]
    assert measured["candidate_artifact"] == measured["baseline_artifact"] == native
    assert evaluated["candidate_artifact"] == evaluated["baseline_artifact"] == native
    assert measured["workload"]["sha256"] == preparation["files"]["workload.json"]["sha256"]
    assert measured["outcome"] == evaluated["outcome"] == "unchanged"
    assert measured["planned_workload_complete"] and evaluated["termination_confirmed"]
    assert evaluated["report_complete"] and not evaluated["adopted"]
    assert not evaluated["net_optimization_benefit_proved"]
    assert not measured["universal_equivalence_or_native_refinement_proved"]
    assert measured["planned_cases"] == len(measured["observations"]) == len(workload["cases"]) == 136
    assert build["signatures"] == {name: {"params": ["i64"], "returns": ["i64"]}
                                    for name in ("call_q31", "risk_q31")}
    observations = []
    for index, (case, row) in enumerate(zip(workload["cases"], measured["observations"])):
        assert row["index"] == index and row["function"] == case["function"]
        assert row["arguments"] == case["arguments"]
        expected = case["expected"]
        if expected["status"] == "returned":
            tq = case["arguments"][0]
            if case["function"] == "call_q31":
                answer = exact_horner(reference["channels"]["call_positive"]["q31_coefficients"], tq) if tq > 0 else 0
            else:
                channel = "risk_positive" if tq > 0 else "risk_negative"
                answer = exact_horner(reference["channels"][channel]["q31_coefficients"], tq)
            assert expected["values"] == [answer]
        for field in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
            actual = row[field]
            assert actual["status"] == expected["status"]
            if expected["status"] == "returned":
                assert actual["values"] == expected["values"]
            assert not actual.get("mismatch", False)
        observations.append({"index": index, "function": row["function"], "arguments": row["arguments"],
                             "expected": expected, "baseline_native": row["baseline_native"],
                             "candidate_native": row["candidate_native"],
                             "both_vm_outcomes_match": True})
    summaries = {}
    for role, result in measured["native_runs"].items():
        normal = result["normal"]
        report = normal["report"]
        assert normal["returncode"] == 0 and normal["termination_confirmed"]
        assert report["complete"] and report["completed_cases"] == report["planned_cases"] == 128
        assert report["measured_calls"] == len(report["observations"]) == 128
        assert report["repetitions"] == 1 and report["warmup"] == 0
        assert report["artifact_sha256"] == native["sha256"]
        assert all(not row["mismatch"] for row in report["observations"])
        assert len(result["traps"]) == 8
        assert [row["index"] for row in result["traps"]] == list(range(128, 136))
        assert all(row["started"] and row["termination_confirmed"] and row["status"] == "trapped"
                   and row["returncode"] == -6 for row in result["traps"])
        summaries[role] = {"normal_completed_cases": 128, "normal_returncode": 0,
                           "normal_mismatches": 0, "guard_traps": result["traps"],
                           "total_native_ns": result["total_native_ns"]}
    redactions = []
    def sanitize(value, path=""):
        if isinstance(value, dict):
            return {key: sanitize(item, path + "/" + key) for key, item in value.items()}
        if isinstance(value, list):
            return [sanitize(item, path + "/" + str(index)) for index, item in enumerate(value)]
        if isinstance(value, str) and re.search(r"/(home|Users)/", value):
            redactions.append(path)
            return re.sub(r"/(?:home|Users)/[^\s\"']+", "<runtime-path>", value)
        return value
    sanitized_build = sanitize(build)
    context_entries = [row for row in ledger["entries"] if row["context_id"] == evaluated["context"]["id"]]
    cost_summary = {key: value for key, value in ledger.items() if key != "entries"}
    cost_summary.update(original_artifact=sources["cost_ledger"],
                        entry_selection="Only exact current-context entries retained; all unrelated/unscoped entries omitted.",
                        original_entry_count=len(ledger["entries"]), current_context_entries=context_entries,
                        omitted_entry_count=len(ledger["entries"]) - len(context_entries))
    validation = {"schema": "hepta.hcsn.hia-q31-native-validation.v1", "status": "pass_finite_workload",
                  "scope": "128 normal plus 8 guard cases, each evaluated as both baseline and candidate; same native bytes, no optimization comparison.",
                  "sources": sources, "local_preparation": preparation,
                  "summarizer_sha256": digest(Path(__file__).read_bytes()), "canonical_core_sha256": canonical_sha,
                  "native_artifact": native, "workload": measured["workload"], "context": measured["context"],
                  "normal_cases": 128, "guard_cases": 8, "native_runs": summaries,
                  "observations": observations, "adopted": False,
                  "universal_native_refinement_proved": False, "training_executed": False,
                  "speed_or_net_benefit_claim": False,
                  "raw_measurements_not_embedded": "Full original artifact was read to EOF and SHA-256 checked. VM trace ledgers are omitted from this derivative; each VM outcome was rechecked above.",
                  "public_build_redacted_keys": redactions}
    outputs = {"native_validation.json": json.dumps(validation, ensure_ascii=False, indent=2) + "\n",
               "build_sanitized.json": json.dumps({"original_artifact": sources["build_receipt"],
                                                    "redacted_keys": redactions, "receipt": sanitized_build}, indent=2) + "\n",
               "evaluation.json": capture["artifacts"]["evaluation_receipt"]["content"],
               "cost_summary.json": json.dumps(sanitize(cost_summary), indent=2) + "\n"}
    args.output_dir.mkdir(parents=False, exist_ok=False)
    for name, text in outputs.items():
        with (args.output_dir / name).open("x") as handle:
            handle.write(text)
    print(json.dumps({"status": validation["status"], "unique_cases": 136,
                      "normal_cases_per_role": 128, "guard_cases_per_role": 8,
                      "redacted_keys": redactions,
                      "files": {name: {"bytes": len(text.encode()), "sha256": digest(text.encode())}
                                for name, text in outputs.items()}}, indent=2))


if __name__ == "__main__":
    main()
