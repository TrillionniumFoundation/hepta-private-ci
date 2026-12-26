"""Post-observation verifier for the fixed HIA resource diagnostic, not an experiment rerun."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORE = "ed82ef58cbcfbdb6871fc1c6001bdf1629e521efac22ebf9f4c43faca0e3490b"
NATIVE = "fecc31261fd320a33467ffbd5a094f30649efb389e3418fbcd183c6a0886cfdf"
WORKLOAD = "7f91924c4d4b069a7017c8aa0e0b85147e48b0f6d0532e9f1c3a2b9f6929ac91"
OLD_MEASUREMENTS = "e609fa3367c91f190e0722b718fd33b0bf098f544d6c07ed68486d7c3db2c51e"
NEW_MEASUREMENTS = "4baf71f8a87adeabd5d971216ee323268c5f59f0f68a88aec4b9e56f64a3a31e"
OLD_RECEIPTS = "4fb072d41ef6c106acc406de53c2785ca51dc0558a094ba42e9fce62dcc39f87"
DIAGNOSTIC_RECEIPTS = "b72968f9501e197545791589e2a3470f3b725f511560238eec97bc53e283c552"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read_json(path, expected_sha=None, allow_one_mirror_lf=False):
    raw = path.read_bytes()
    original_sha = hashlib.sha256(raw).hexdigest()
    normalized = False
    if expected_sha and original_sha != expected_sha:
        require(allow_one_mirror_lf and raw.endswith(b"\n"), "unexpected bytes: " + str(path))
        raw = raw[:-1]
        normalized = True
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha:
        require(digest == expected_sha, "artifact digest mismatch: " + str(path))
    return json.loads(raw), {"path": str(path.relative_to(ROOT)), "bytes": len(raw),
                            "artifact_sha256": digest, "mirror_sha256": original_sha,
                            "removed_exactly_one_mirror_lf": normalized}

def response(stage):
    if "worker_report" in stage:
        return stage["worker_report"]["response"]
    return stage["response"]["structuredContent"]

def native_verification():
    workload, wid = read_json(ROOT / "results/workload.json", WORKLOAD)
    old, oid = read_json(ROOT / "results/native_measurements.json", OLD_MEASUREMENTS, True)
    new, nid = read_json(ROOT / "results/native_measurements_memory256.json", NEW_MEASUREMENTS)
    old_receipts, erid = read_json(ROOT / "execution_receipts.json", OLD_RECEIPTS)
    diag_receipts, drid = read_json(ROOT / "resource_diagnostic_receipts.json", DIAGNOSTIC_RECEIPTS)
    old_stages, stages = old_receipts["stages"], diag_receipts["stages"]
    cases = workload["cases"]
    require(len(cases) == 128 and workload["repetitions"] == 1
            and workload["warmup_iterations"] == 0, "frozen workload shape")
    require(old_stages["context_v2"]["request"]["budget"]["max_memory_bytes"] == "67108864",
            "original resource allowance changed")
    require(stages["context_request"]["budget"]["max_memory_bytes"] == "268435456",
            "diagnostic resource allowance changed")
    for key in ("compiler_profile", "target_profile", "objective", "workload"):
        require(old_stages["context_v2"]["request"][key] == stages["context_request"][key],
                "changed diagnostic input: " + key)
    old_budget = dict(old_stages["context_v2"]["request"]["budget"])
    new_budget = dict(stages["context_request"]["budget"])
    old_budget.pop("max_memory_bytes"); new_budget.pop("max_memory_bytes")
    require(old_budget == new_budget, "non-memory budget difference")
    for run in (old, new):
        require(run["workload"]["sha256"] == WORKLOAD, "workload binding")
        require(run["baseline_artifact"]["sha256"] == run["candidate_artifact"]["sha256"]
                == NATIVE, "native binary changed")
    require(old["outcome"] == "incorrect" and old["observations"] == []
            and old["planned_workload_complete"] is False, "original failure not retained")
    old_ref = old["reference_runs"]["baseline"]
    require(old_ref["status"] == "faulted" and old_ref["returncode"] == 1
            and old_ref["report"] is None, "original failure scope changed")
    for side in ("baseline", "candidate"):
        require(old["native_runs"][side]["normal"] is None
                and old["native_runs"][side]["total_native_ns"] == "0",
                "unexpected native execution in original failed context")
    require(new["outcome"] == "unchanged" and new["planned_workload_complete"] is True
            and new["planned_cases"] == 128, "diagnostic incomplete")
    require(new["universal_equivalence_or_native_refinement_proved"] is False,
            "finite result promoted to universal proof")
    obs = new["observations"]
    require(len(obs) == len(cases), "case observations missing")
    accepted = 0
    for i, (case, actual) in enumerate(zip(cases, obs)):
        require(actual["index"] == i and actual["arguments"] == case["arguments"]
                and actual["function"] == case["function"] == "two_norm_gate", "case identity")
        m, h, ahi, alo, bhi, blo = case["arguments"]
        require(all(type(v) is int and 0 <= v < 2**64 for v in case["arguments"]),
                "non-u64 input")
        expected = (1 <= m <= 2**28 and 1 <= h <= 128
                    and 2*h*((ahi*2**64+alo)+(bhi*2**64+blo)) < 256*m*m)
        require(case["expected"] == {"status": "returned", "values": [expected]},
                "fixed expectation disagrees with direct arbitrary-precision inequality")
        accepted += expected
        for track in ("baseline_native", "candidate_native", "baseline_vm", "candidate_vm"):
            actual_track = actual[track]
            require(len(actual_track["values"]) == 1 and type(actual_track["values"][0]) is bool,
                    "observed value is not exactly a bool")
            require(actual_track["status"] == "returned"
                    and actual_track["values"] == [expected], "observed output mismatch")
            if track.endswith("_native"):
                require(actual_track["mismatch"] is False, "native mismatch flag")
            else:
                ledger = actual_track["ledger"]
                require(ledger["program_sha256"] == CORE and ledger["input_sha256"] == CORE,
                        "VM Core identity")
                require(ledger["result"] is expected and ledger["source_used"] is False,
                        "VM behavior/source identity")
                require(ledger["claims"]["backend_refinement_proved"] is False
                        and ledger["claims"]["whole_language_soundness_proved"] is False,
                        "unexpected stronger VM claim")
    totals = {}
    for side in ("baseline", "candidate"):
        native = new["native_runs"][side]
        normal, reference = native["normal"], new["reference_runs"][side]
        require(native["traps"] == [], "unexpected trap run")
        for child in (normal, reference):
            require(child["started"] is True and child["returncode"] == 0
                    and child["status"] == "returned" and child["termination_confirmed"] is True,
                    "child did not complete")
            report = child["report"]
            require(report["complete"] is True and report["completed_cases"] == 128
                    and report["planned_cases"] == 128 and report["repetitions"] == 1
                    and report["warmup"] == 0, "child report count")
        nreport, rreport = normal["report"], reference["report"]
        require(nreport["artifact_sha256"] == NATIVE and nreport["measured_calls"] == 128,
                "native identity/count")
        require(rreport["artifact_sha256"] == CORE and rreport["native_code_executed"] is False,
                "reference identity/scope")
        require(nreport["observations"] == [o[side+"_native"] for o in obs]
                and rreport["observations"] == [o[side+"_vm"] for o in obs],
                "child and aggregate observations differ")
        elapsed = sum(int(o["elapsed_ns"]) for o in nreport["observations"])
        require(elapsed == int(nreport["total_native_ns"]) == int(native["total_native_ns"]),
                "native call timing sum")
        totals[side] = {"measured_calls": 128, "ctypes_calls_ns": elapsed,
                        "native_child_wall_ns": int(normal["wall_ns"]),
                        "reference_child_wall_ns": int(reference["wall_ns"])}
    require(sum(v["reference_child_wall_ns"] for v in totals.values())
            <= int(new["reference_wall_ns"]), "reference wall accounting")
    core = stages["verify_core_report"]["response"]["result"]
    encoding = stages["encoding_response"]["structuredContent"]["result"]
    refinement = response(old_stages["refinement"])["result"]
    for result, claim, context in ((core, "core_admission", new["context"]),
                                   (encoding, "encoding_check", new["context"]),
                                   (refinement, "lowering_refinement", old["context"])):
        require(len(result["checks"]) == 1 and result["checks"][0]["claim"] == claim,
                "proof claim binding")
        subject = result["checks"][0]["subject"]
        require(subject["candidate_core_sha256"] == subject["candidate"]["sha256"] == CORE
                and subject["context"] == context, "proof Core/context binding")
        require(subject["kind"] == ("core" if claim == "core_admission" else "native_artifact"),
                "proof subject kind")
        if claim != "core_admission":
            require(subject["native_artifact"]["sha256"] == NATIVE
                    and subject["native_artifact"] == result["subject"]["native_artifact"],
                    "proof native binding")
    checks = {"core_admission": core["checks"][0]["status"],
              "encoding_check": encoding["checks"][0]["status"],
              "independent_lowering_refinement": refinement["checks"][0]["status"]}
    require(checks == {"core_admission": "proved", "encoding_check": "proved",
                        "independent_lowering_refinement": "unsupported"}, "proof statuses changed")
    evaluation = stages["evaluate_report"]["response"]["result"]
    require(evaluation["adopted"] is False and evaluation["planned_workload_complete"] is True
            and evaluation["report_complete"] is True and evaluation["termination_confirmed"] is True,
            "evaluation receipt")
    require(evaluation["measurements"]["sha256"] == NEW_MEASUREMENTS,
            "measurement receipt binding")
    return {
        "schema": "r17-hia-resource-diagnostic-independent-analysis-v1",
        "artifact_identities": [wid, oid, nid, erid, drid],
        "same_binary_and_workload": True,
        "context_memory_bytes": {"original": 67108864, "diagnostic": 268435456},
        "original": {"outcome": old["outcome"], "completed_cases": 0, "native_execution_observed": False,
                     "reference_status": old_ref["status"], "reference_returncode": old_ref["returncode"],
                     "stderr_sha256": old_ref["stderr_sha256"],
                     "stderr_bytes_available": False, "exact_failure_cause_proved": False},
        "diagnostic": {"outcome": new["outcome"], "distinct_cases": 128,
                       "accepted": accepted, "refused": len(cases)-accepted,
                       "tracks_checked": 4, "case_track_checks": 4*len(cases),
                       "observed_native_calls": 256, "output_mismatches": 0,
                       "child_aggregate_mismatches": 0, "totals": totals,
                       "reference_wall_ns": int(new["reference_wall_ns"]),
                       "adopted": False, "claimed_speedup": None},
        "proof_statuses": checks,
        "all_input_machine_refinement_established": False,
        "full_cost_ledger_refs": {
            "original": response(old_stages["evaluate"])["result"]["full_cost_ledger"],
            "diagnostic": evaluation["full_cost_ledger"]},
        "cost_scope": "Native call and child wall measurements are recorded, not a complete financial or optimization comparison; immutable full-ledger references are retained.",
        "scope": "Independent exact-integer comparison of all frozen finite observations; no new experiment, proof-profile expansion, hardware-safety theorem or cross-cell data authentication."
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT/"results/resource_diagnostic_analysis.json")
    args = parser.parse_args()
    result = native_verification()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"output": str(args.output), "diagnostic": result["diagnostic"],
                      "proof_statuses": result["proof_statuses"]}, sort_keys=True))

if __name__ == "__main__":
    main()
