"""Associate executed HCSNC001 ledger records with actual HIA native returns.

No specification answer is substituted for candidate_native, and neither
native program is executed by this checker. This is a finite record join,
not a proof of Rust/HIA whole-program refinement or live dispatch integration.
"""
import argparse
import hashlib
import json
from pathlib import Path

MEASUREMENTS_SHA256 = "f87238946d8a0c23d2c2d63eab4f16ee6c248c4147e02119f7d03dc56446f91a"
DEPTHS = (0, 16, 32, 64)
REJECT = 2**32-1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(inputs_path, measurements_path):
    raw = measurements_path.read_bytes()
    assert sha(raw) == MEASUREMENTS_SHA256, "original HIA execution bytes differ"
    measurements = json.loads(raw)
    assert measurements["schema"] == "hepta.hia.agent.measurements.v1"
    assert measurements["planned_cases"] == 480 and measurements["planned_workload_complete"] is True
    observations = measurements["observations"]
    assert len(observations) == 480
    lookup = {tuple(item["arguments"]): item for item in observations}
    assert len(lookup) == 480, "ambiguous HIA tuple identity"

    def executed(arguments):
        item = lookup[arguments]
        result = item["candidate_native"]
        assert item["function"] == "qvi_budget_transition"
        assert result["status"] == "returned" and result["mismatch"] is False
        assert len(result["values"]) == 1 and type(result["values"][0]) is int
        return item["index"], result["values"][0]

    inputs = json.loads(inputs_path.read_bytes())
    assert inputs["native_requests"] == 40 and len(inputs["cases"]) == 10
    joined, output_files, used = [], [], set()
    for case in inputs["cases"]:
        directory = Path(case["export_dir"])
        manifest = json.loads((directory / "EXPORT_MANIFEST.json").read_bytes())
        assert len(manifest["synthetic_requests"]) == 4
        for request in manifest["synthetic_requests"]:
            path = directory / "native_outputs" / (Path(request["name"]).stem + ".json")
            native = json.loads(path.read_bytes())
            assert native["request_digest"] == request["sha256"]
            assert native["policy_digest"] == case["policy_sha256"]
            assert native["schema"] == "hepta.hcsn.qvi.control-native-probe.v1"
            output_files.append({"case": case["name"], "request": request["name"], "sha256": sha(path.read_bytes())})
            for stage, decision in enumerate(native["decisions"]):
                assert decision["depth"] == DEPTHS[stage]
                charge, after = decision["charged_units"], decision["remaining_after"]
                assert type(charge) is int and type(after) is int
                before = charge+after
                assert before == 71-(1+DEPTHS[stage]+stage)
                assert decision["visible_features"][414] == before/71
                action = {"Emit": 0, "Continue": 1}[decision["action"]]
                arguments = (71, stage, before, action)
                index, value = executed(arguments)
                assert value != REJECT
                assert value == after + (128 if action == 0 else 0)
                legal = []
                for candidate in range(len(decision["legal_actions"])):
                    _, candidate_value = executed((71, stage, before, candidate))
                    legal.append(candidate_value != REJECT)
                assert decision["legal_actions"] == legal
                if stage == 3:
                    assert executed((71, stage, before, 1))[1] == REJECT
                used.add(index)
                joined.append({"case": case["name"], "request": request["name"],
                    "stage": stage, "arguments": arguments, "hia_observation_index": index,
                    "actual_candidate_native_value": value, "controller_charged_units": charge,
                    "controller_remaining_after": after, "legal_menu_matches": True})
    assert len(output_files) == 40
    return {"schema": "hepta.hcsn.qvi.control-hia-execution-association.v1", "status": "pass",
        "hia_measurements_sha256": sha(raw), "hia_candidate_artifact": measurements["candidate_artifact"],
        "control_inputs_sha256": sha(inputs_path.read_bytes()), "source_sha256": sha(Path(__file__).read_bytes()),
        "control_outputs": output_files, "joined_decisions": joined,
        "decision_count": len(joined), "distinct_executed_hia_records": sorted(used),
        "native_execution_repeated": False, "specification_used_as_return_value": False,
        "whole_program_refinement_or_live_integration_claim": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--control-inputs", type=Path, required=True)
    parser.add_argument("--hia-measurements", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    if args.receipt.exists():
        raise FileExistsError("retain the original association receipt")
    try:
        result = verify(args.control_inputs, args.hia_measurements)
    except Exception as error:
        args.receipt.write_text(json.dumps({"status": "fail", "error": repr(error)}, indent=2)+"\n")
        raise
    args.receipt.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("status", "decision_count", "distinct_executed_hia_records")}))
