"""Join original online payloads to source, physical calls and confirmed release."""
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parents[1]/"generative_controller"
sys.path.insert(0, str(CONTROL))
EXPECTED_SOURCE = "02ab09e45fd80a384a30e456102179c78d181aa90378668fa5e3618a224d4902"
EXPECTED_ACTOR = "c26f37b00a423a82d83bca821d01e151f02e547e923b9473cff9f82cf8137a19"
EXPECTED_ADMISSION = "1992728ddbe824efa2bba4bb68c871d3cf47ebf368a13f8c2dee1936439c16ec"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    assert sha((CONTROL/"online_admission.py").read_bytes()) == EXPECTED_ADMISSION
    from online_admission import load_evidence
    from freeze_decisions import COSTS, ledger
    bundle = CONTROL/"online_v1/frozen_bundle_v2"
    assert sha((bundle/"cloud_task.py").read_bytes()) == EXPECTED_SOURCE
    assert sha((CONTROL/"online_v1/run_cloud.py").read_bytes()) == EXPECTED_ACTOR
    admitted, _, identities = load_evidence(HERE, bundle, CONTROL/"new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json")
    receipt = json.loads((HERE/"COLLECTION_RECEIPT.json").read_text())
    assert receipt["ok"] is True
    router = receipt["result"]
    assert router["request_id"] == "ndu-online-control-ec2b-20261219-v1"
    assert router["state"] == "COLLECTED" and router["provider"] == "colab" and router["account"] == "sunfo"
    assert router["intent"]["source_sha256"] == EXPECTED_SOURCE
    assert router["effects"]["release"]["status"] == "confirmed"
    release = router["receipts"]["release"]
    assert release["phase"] == "released" and release["release_submit_attempts"] == 1
    assert release["runtime_submit_attempts"] == release["kernel_submit_attempts"] == 1
    assert router["receipts"]["run"]["submit_attempts"] == 1
    assert router["outcome"]["compute_succeeded"] is True
    assert router["outputs"]["missing_expected_artifacts"] == []
    original_names = {"ndu_online_control/"+p["name"] for p in json.loads((HERE/"ORIGINAL_ARTIFACT_MANIFEST.json").read_text())["files"]}
    original_names.update({"ndu_online_control/ORIGINAL_ARTIFACT_MANIFEST.json", "ndu_online_control/ORIGINAL_ARTIFACTS.tar.gz"})
    assert set(router["intent"]["artifacts"]) == original_names and len(original_names) == 13
    for row in router["outputs"]["files"]:
        if row["name"].endswith("ORIGINAL_ARTIFACTS.tar.gz"):
            continue
        raw = (HERE/Path(row["name"]).name).read_bytes()
        assert len(raw) == row["bytes"] and sha(raw) == row["sha256"]
    for name, item in router["outputs"]["logs"].items():
        raw = (HERE/(name+".log")).read_bytes()
        assert item["complete"] is True and len(raw) == item["bytes"] and sha(raw) == item["sha256"]
    runtime = json.loads((HERE/"RUN_MANIFEST.json").read_text())
    assert runtime["actual_parameter_count"] == 596049920
    assert runtime["actual_parameter_dtypes"] == ["torch.float16"]
    assert "T4" in runtime["device"]["name"]
    assert all(not runtime["model_loading_info"].get(key) for key in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs"))
    assert runtime["downloaded_weight_bytes"] == 1503300328
    outputs = json.loads((HERE/"OUTPUTS.json").read_text())["records"]
    policies = {}
    for policy, rows in admitted["policies"].items():
        policies[policy] = {"runs": len(rows), "refines": sum(r["selected_action"] == "refine" for r in rows),
                            "cost": {key: sum(r["actual_cost"][key] for r in rows) for key in ("call_count",)+COSTS},
                            "control_compute_wall_seconds": sum(r["control_compute_wall_seconds"] for r in rows),
                            "policy_wall_seconds_including_evidence_writes": sum(r["policy_wall_seconds_including_evidence_writes"] for r in rows)}
    assert sum(p["cost"]["call_count"] for p in policies.values()) == len(outputs)
    result = {"schema": "hepta.ndu.online-original-call-verification.v1", "passed": True,
              "request_id": router["request_id"], "adapter_job_id": router["adapter_job_id"],
              "source_sha256": EXPECTED_SOURCE, "actor_sha256": EXPECTED_ACTOR,
              "admission_source_sha256": EXPECTED_ADMISSION, "input_artifacts": identities,
              "packets": 32, "policy_runs": sum(p["runs"] for p in policies.values()),
              "actual_calls": len(outputs), "cost": ledger(outputs), "policies": policies,
              "runtime": admitted["actual_batch"], "device": runtime["device"],
              "actual_parameter_count": runtime["actual_parameter_count"],
              "unknown_physical_calls": runtime["uncertain_physical_call_count"],
              "target_bytes_received": runtime["target_bytes_received"], "reference_labels_read": False,
              "quality_scoring_performed": False, "runtime_released": True,
              "provider_allocate_attempts": release["runtime_submit_attempts"], "provider_run_attempts": 1,
              "provider_release_attempts": release["release_submit_attempts"],
              "earlier_management_launch_history_remains_unknown": True}
    (HERE/"CALL_LEDGER_VERIFICATION.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps({key: result[key] for key in ("passed", "actual_calls", "policies", "runtime_released", "reference_labels_read")}))


if __name__ == "__main__":
    main()
