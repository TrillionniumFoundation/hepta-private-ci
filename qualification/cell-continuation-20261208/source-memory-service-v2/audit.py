"""Read-only, independently joined audit of the new cold-service originals."""
import hashlib
import json
from pathlib import Path
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def audit(root):
    root = Path(root)
    source = read(root/"SOURCE.json")
    checkpoint = read(root/"CHECKPOINT.json")
    final = read(root/"RESULT.json")
    assert sha(root/"CHECKPOINT.json") == final["checkpoint_sha256"]
    assert sha(root/"SOURCE.json") == final["source_sha256"]
    for name, expected in source.items():
        assert not Path(name).is_absolute() and ".." not in Path(name).parts
        assert sha(root/"source/experiments/verification_cell_verify1"/name) == expected
    requests = read(root/"PLAN.json")["public_requests"]
    pids, artifact_pairs, states = set(), [], []
    queries = 0
    for index, row in enumerate(final["records"]):
        directory = root/f"service-{index}"
        plan = read(directory/"PLAN.json")
        request_folder = directory/"requests/0001"
        request = read(request_folder/"REQUEST.json")
        observation = read(request_folder/"OBSERVATION.json")
        call = read(root/f"PROCESS-{index}.json")
        assert request == requests[index//2]
        assert read(root/f"PROCESS-{index}-ATTEMPT.json")["request_sha256"] == digest(request)
        assert call["returncode"] == 0 and json.loads(call["stdout"]) == observation
        assert observation["observation_sha256"] == digest(
            {key: value for key, value in observation.items() if key != "observation_sha256"})
        assert observation["plan_sha256"] == sha(directory/"PLAN.json") == row["plan_sha256"]
        assert plan["source_sha256"] == source
        assert plan["pid"] == row["pid"] and plan["pid"] not in pids
        pids.add(plan["pid"])
        assert plan["mode_order"] == ["identity", "alpha"]
        for mode in plan["mode_order"]:
            artifact = read(directory/f"POLICY-{mode}.json")
            sidecar = read(directory/f"DOMAIN-{mode}.json")
            assert sha(directory/f"POLICY-{mode}.json") == plan["artifact_sha256"][mode]
            assert sha(directory/f"DOMAIN-{mode}.json") == plan["domain_sidecar_sha256"][mode]
            assert artifact["domain_sidecar_sha256"] == plan["domain_sidecar_sha256"][mode]
            assert artifact["memory"] == checkpoint["memories"][mode]
            assert artifact["calibration"] == checkpoint["calibration"]
            assert artifact["source_sha256"] == source and artifact["runtime"] == plan["runtime"]
            descriptor = sidecar["descriptor"]
            assert digest(descriptor) == sidecar["descriptor_sha256"] == artifact["risk_estimator_sha256"]
            assert descriptor["memory_snapshot_canonical_sha256"] == digest(artifact["memory"])
            assert descriptor["calibration_mapping_canonical_sha256"] == digest(artifact["calibration"])
            assert descriptor["recursive_source_manifest_canonical_sha256"] == digest(source)
            assert descriptor["runtime_semantics_canonical_sha256"] == digest(plan["runtime"])
            binding, assessment = sidecar["binding"], sidecar["assessment"]
            assert binding["risk_estimator_sha256"] == digest(descriptor)
            assert binding["calibration_dataset_sha256"] == checkpoint["calibration"]["data_sha256"]
            assert binding["training_dataset_sha256"] == checkpoint["original_training_sha256"]
            assert assessment["binding_sha256"] == digest(binding)
            assert assessment["public_target_sha256"] == digest(sidecar["public_target"])
            assert assessment == artifact["domain_assessment"]
            assert assessment["status"] == "UNBOUND" and assessment["qualified_risk"] is None
            assert artifact["native_qualification"] is False and artifact["effect_authority"] is False
            assert artifact["learning_provenance"] == "DatasetDerived"
            assert len(artifact["memory"]["training_records"]) == 60
        for serial in range(1, 5):
            attempt = read(request_folder/f"EVAL-{serial:04d}-ATTEMPT.json")
            returned = read(request_folder/f"EVAL-{serial:04d}-RESULT.json")
            mode, slot = ("identity" if serial <= 2 else "alpha"), (serial-1) % 2
            assert attempt["public_sha256"] == digest(request["candidates"][slot]["view"])
            assert attempt["mode"] == mode
            assert attempt["policy_artifact_sha256"] == plan["artifact_sha256"][mode]
            assert attempt["domain_sidecar_sha256"] == plan["domain_sidecar_sha256"][mode]
            assert all(returned[key] == value for key, value in attempt.items())
            assert returned["status"] == "RETURNED"
            assert returned == observation["evaluation_records"][serial-1]
            queries += 1
        assert observation["status"] == "COMPLETED"
        assert observation["inference_cost"]["count_memory_attempts"] == 4
        assert observation["inference_cost"]["count_memory_returns"] == 4
        assert observation["inference_cost"]["actual_model_forwards"] == 0
        assert observation["inference_cost"]["actual_program_executions"] == 0
        assert observation["native_qualification"] is False and observation["effect_authority"] is False
        for mode, policy in observation["evaluation_policies"].items():
            assert policy["artifact_sha256"] == plan["artifact_sha256"][mode]
            assert policy["source_sha256"] == digest(source)
            assert policy["public_request_sha256"] == digest(request)
            assert policy["candidate_ids"] == [c["candidate_id"] for c in request["candidates"]]
            index_ = observation["predictions"][mode]["actual_policy_selected_index"]
            assert policy["action_probabilities"] == [float(index_ == i) for i in range(2)]
        artifact_pairs.append(plan["artifact_sha256"])
        states.append(plan["parameter_state_sha256"])
    assert all(pair == artifact_pairs[0] for pair in artifact_pairs)
    assert all(state == states[0] for state in states)
    assert queries == final["actual_count_memory_queries"] == 32
    assert len(pids) == final["cold_entry_processes"] == 8
    return dict(schema="hepta.independent-source-memory-service-audit.recovery-v2",
                source_files=len(source), processes=len(pids), query_receipts=queries,
                original_training_programs=60, complete_artifact_pairs_equal=True,
                all_domain_assessments="UNBOUND", qualified_risk=None,
                actual_new_model_forwards=0, actual_new_candidate_executions=0,
                actual_new_training=0, new_scientific_samples=0,
                final_original_sha256=sha(root/"RESULT.json"),
                native_qualification=False, effect_authority=False)


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1]), sort_keys=True, indent=2))
