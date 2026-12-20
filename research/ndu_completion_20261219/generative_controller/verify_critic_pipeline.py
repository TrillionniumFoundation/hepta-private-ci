"""Run fit -> freeze -> decide -> score using synthetic responses and labels."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import critic_data
from freeze_decisions import HERE, observe, prompt, sha, write
from predict_critic import make_decisions


def fixture():
    frozen = critic_data.frozen_inputs()
    inputs = {"target_content_included": False, "packets": []}
    plan = json.loads((HERE/"new_cohort"/"generation_v1"/"PLAN.json").read_text())
    records, attempts = [], []
    targets = {split: {"experimental_split": split, "packets": []} for split in critic_data.SPLITS}
    for index, packet in sorted(frozen.items()):
        split = next(name for name, ids in critic_data.SPLITS.items() if index in ids)
        inputs["packets"].append(dict(packet, experimental_split=split))
        damaged = packet["damaged_text"]
        reference = damaged.replace("_", "x")
        targets[split]["packets"].append({"packet_index": index, "participant_id": "synthetic_"+split+"_"+str((index % 32)//8),
                                         "target_text": reference})
        initial = (damaged, reference, "y"+damaged[1:], "a different synthetic response")[index % 4]
        refined = reference if index % 3 else damaged
        previous = None
        for action, raw in (("initial", initial), ("refine", refined)):
            cleaned, projected, observed, _ = observe(raw, damaged)
            token_count = 8+index % 5 if action == "initial" else 8+index % 3
            seed_base = plan["generation"]["initial_seed_base" if action == "initial" else "refinement_seed_base"]
            row = {"packet_index": index, "experimental_split": split, "action": action, "seed": seed_base+index,
                   "raw_text": raw, "raw_text_sha256": sha(raw.encode()), "cleaned": cleaned, "known_projected": projected,
                   "observable": observed, "prompt": prompt(damaged, previous), "output_token_count": token_count,
                   "output_token_ids": [7]*(token_count-1)+[151645], "input_token_count": 100+index,
                   "generation_call_wall_seconds": .1+index/10000, "cuda_event_span_milliseconds": 50+index,
                   "effective_eos_token_ids": [151643, 151645], "eos_observed": True}
            records.append(row)
            attempts.append({"packet_index": index, "experimental_split": split, "action": action, "seed": row["seed"],
                             "dispatch_intent_recorded": True, "synchronized_completed": True, "output_retained": True})
            previous = cleaned
    outputs = {"complete": True, "target_content_received": False, "records": records, "synthetic_fixture": True}
    runtime = {"passed": True, "target_bytes_received": 0, "model_training_calls": 0, "source_sha256": "0"*64,
               "plan": plan, "generation_attempts": attempts, "dispatch_intents": 192, "synchronized_completed_calls": 192,
               "output_retained_calls": 192, "uncertain_physical_call_count": 0, "wall_seconds": 60, "synthetic_fixture": True}
    return inputs, outputs, runtime, targets


def main():
    inputs, outputs, runtime, targets = fixture()
    checks = []
    with tempfile.TemporaryDirectory(prefix="ndu-synthetic-critic-pipeline-") as directory:
        base = Path(directory)
        for name, value in (("inputs", inputs), ("outputs", outputs), ("runtime", runtime)):
            write(base/(name+".json"), value)
        fixed = {"outputs_fixed": True, "model_calls": 192, "outputs_sha256": sha((base/"outputs.json").read_bytes()),
                 "source_sha256": "0"*64, "target_content_received": False}
        write(base/"fixed.json", fixed)
        artifacts = []
        for split, value in targets.items():
            path = base/("TARGETS_"+split+".json")
            write(path, value)
            artifacts.append({"name": "scoring_only/"+path.name, "bytes": path.stat().st_size, "sha256": sha(path.read_bytes())})
        write(base/"selection.json", {"artifacts": artifacts, "synthetic_fixture": True})
        common = []
        for name in ("inputs", "outputs", "runtime", "fixed"):
            common += ["--"+name, str(base/(name+".json"))]
        subprocess.run([sys.executable, str(HERE/"fit_critic.py"), *common, "--selection-manifest", str(base/"selection.json"),
                        "--train-targets", str(base/"TARGETS_train.json"), "--calibration-targets", str(base/"TARGETS_calibration.json"),
                        "--out", str(base/"fitted")], check=True, capture_output=True, text=True)
        weights = base/"fitted"/"CRITICS.json"
        weights_fixed = base/"fitted"/"CRITICS_FIXED_BEFORE_TEST_SCORING.json"
        suite = json.loads(weights.read_text())
        assert len(suite["candidates"]) == 36 and len(suite["selected"]) == 12
        assert suite["sealed_targets_read"] is False
        checks.append("serialized fitting retains 36 candidates and excludes sealed labels")
        gate = json.loads((base/"fitted"/"ONLINE_GATE.json").read_text())
        weight_marker = json.loads(weights_fixed.read_text())
        assert gate["family"] == "ndu/known_projected/eta_1_256" and gate["sealed_targets_read"] is False
        assert all(len(head["weights"]) == 7 for head in gate["heads"].values())
        assert weight_marker["online_gate_sha256"] == sha((base/"fitted"/"ONLINE_GATE.json").read_bytes())
        checks.append("primary online gate is exported and bound to frozen critic identity")
        subprocess.run([sys.executable, str(HERE/"predict_critic.py"), *common, "--critics", str(weights),
                        "--critics-fixed", str(weights_fixed), "--out", str(base/"decided")], check=True, capture_output=True, text=True)
        decisions = base/"decided"/"TEST_DECISIONS.json"
        decisions_fixed = base/"decided"/"TEST_DECISIONS_FIXED_BEFORE_SCORING.json"
        value = json.loads(decisions.read_text())
        assert len(value["policies"]) == 23 and value["sealed_targets_read"] is False
        assert all(len(p["rows"]) == 32 for p in value["policies"].values())
        checks.append("serialized prediction retains 12 fitted policies and 11 fixed baselines")
        weight_sha, decision_sha = sha(weights.read_bytes()), sha(decisions.read_bytes())
        subprocess.run([sys.executable, str(HERE/"score_critic.py"), "--critics", str(weights), "--critics-fixed", str(weights_fixed),
                        "--decisions", str(decisions), "--decisions-fixed", str(decisions_fixed),
                        "--selection-manifest", str(base/"selection.json"), "--targets", str(base/"TARGETS_sealed_test.json"),
                        "--out", str(base/"scores.json")], check=True, capture_output=True, text=True)
        assert weight_sha == sha(weights.read_bytes()) and decision_sha == sha(decisions.read_bytes())
        scores = json.loads((base/"scores.json").read_text())
        assert scores["sealed_targets_read_after_frozen_artifact_checks"] is True
        checks.append("scoring checks frozen weights and decisions and cannot mutate them")
        packets, indexed = critic_data.admit(inputs, outputs, runtime, fixed, fixed["outputs_sha256"])
        alternative = copy.deepcopy(indexed)
        for index in range(64, 96):
            alternative[index, "refine"]["known_projected"] = "changed future payload"
            alternative[index, "refine"]["cleaned"] = "changed future payload"
            alternative[index, "refine"]["generation_call_wall_seconds"] += 999
        changed = make_decisions(suite, packets, alternative)
        choice_map = lambda d: {k: [r["selected_action"] for r in p["rows"]] for k, p in d["policies"].items()}
        assert choice_map(changed) == choice_map(value)
        checks.append("all fitted and fixed actions are unchanged by future payload and latency changes")
        bad = copy.deepcopy(runtime)
        bad["uncertain_physical_call_count"] = 1
        try:
            critic_data.admit(inputs, outputs, bad, fixed, fixed["outputs_sha256"])
        except ValueError:
            checks.append("uncertain generation rejected before label fitting")
        else:
            raise AssertionError("unknown generation admitted")
        altered = copy.deepcopy(inputs)
        altered["packets"][0]["damaged_text"] = "different cohort"
        try:
            critic_data.admit(altered, outputs, runtime, fixed, fixed["outputs_sha256"])
        except ValueError:
            checks.append("changed cohort input rejected")
        else:
            raise AssertionError("changed cohort admitted")
    result = {"schema": "hepta.ndu.critic-serialization-verification.v1", "passed": True, "checks": checks,
              "synthetic_generation_records": 192, "fit_candidates": 36, "selected_families": 12, "test_policies": 23,
              "real_frozen_damaged_inputs_used": True, "all_generated_responses_and_labels_synthetic": True,
              "real_model_calls": 0, "real_train_calibration_or_sealed_targets_read": False,
              "source_sha256": {name: sha((HERE/name).read_bytes()) for name in
                                ("critic.py", "critic_inference.py", "critic_data.py", "fit_critic.py", "predict_critic.py", "score_critic.py", "verify_critic_pipeline.py")}}
    write(HERE/"critic_pipeline_verification_results.json", result)
    print(json.dumps({"passed": True, "checks": len(checks), "fit_candidates": 36, "test_policies": 23, "real_model_calls": 0}))


if __name__ == "__main__":
    main()
