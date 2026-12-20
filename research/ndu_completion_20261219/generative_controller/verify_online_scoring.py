"""Synthetic scheduling/receipt/score checks; no model or real target is opened."""
import ast
import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

from critic_inference import decide, features
from freeze_decisions import HERE, observe, sha, write
from online_admission import BUNDLE_NAMES, ORIGINAL_NAMES, POLICIES, PRIMARY, admit_execution, load_evidence
from online_v1.online_contract import choose, order, prompt
from score_online import evaluate


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def ids(values):
    return {name: {"bytes": len(encoded(value)), "sha256": sha(encoded(value))} for name, value in values.items()}


def refreeze(values):
    marker = values["PREDICTIONS_FIXED_BEFORE_SCORING.json"]
    for name, field in (("OUTPUTS.json", "outputs_sha256"), ("DECISIONS.json", "decisions_sha256"),
                        ("POLICY_RUNS.json", "policy_runs_sha256"), ("ONLINE_GATE.json", "online_gate_sha256")):
        marker[field] = sha(encoded(values[name]))
    marker["model_calls"] = len(values["OUTPUTS.json"]["records"])
    return ids(values)


def fixture(ties=False):
    inputs = json.loads((HERE / "new_cohort/generation_v1/INPUTS.json").read_text())
    inputs["packets"] = [p for p in inputs["packets"] if p["experimental_split"] == "sealed_test"]
    gate = json.loads((HERE / "actual_fit_v1/ONLINE_GATE.json").read_text())
    gate["critic_sha256"] = "a" * 64
    gate["heads"] = {"stop": {"weights": [-0.4, 0, 0, 0, 0, 0, 0]},
                     "refine": {"weights": [-0.4 if ties else -0.45, 0, 0, 0, 0, 0, 0 if ties else 0.1]}}
    weights = json.loads((HERE / "actual_fit_v1/CRITICS_FIXED_BEFORE_TEST_SCORING.json").read_text())
    weights.update(critic_sha256=gate["critic_sha256"], online_gate_sha256=sha(encoded(gate)))
    plan = json.loads((HERE / "online_v1/PLAN_TEMPLATE.json").read_text())
    values = {"INPUTS.json": inputs, "ONLINE_GATE.json": gate, "CRITICS_FIXED_BEFORE_TEST_SCORING.json": weights}
    plan["frozen_artifacts"] = ids(values)
    sources = {"run_cloud.py": sha((HERE / "online_v1/run_cloud.py").read_bytes()),
               "online_contract.py": sha((HERE / "online_v1/online_contract.py").read_bytes()),
               "critic_inference.py": sha((HERE / "critic_inference.py").read_bytes())}
    records, attempts, decisions, runs, events = [], [], [], [], []
    class Clock:
        now = 0.0
        def perf_counter(self):
            self.now += 0.000001
            return self.now
    clock = Clock()
    def simulated_write(name, value):
        clock.now += 0.01
        if name == "DECISIONS.json":
            row = value["decisions"][-1]
            events.append((row["packet_index"], row["policy"], row["action"]))
    def generate_action(packet, policy, action, previous=None):
        index, damaged = packet["packet_index"], packet["damaged_text"]
        if action == "refine":
            assert (index, policy, "refine") in events
            assert previous == damaged.replace("_", "b")
        else:
            assert previous is None
        text = damaged.replace("_", "a" if action == "refine" else "b")
        cleaned, projected, observable, _ = observe(text, damaged)
        count = 8 + index % 60 if action == "initial" else 7 + index % 3
        tokens = [100 + POLICIES.index(policy)] * (count - 1) + [151645]
        seed = plan["generation"]["initial_seed_base" if action == "initial" else "refinement_seed_base"] + index
        clock.now += 0.2
        row = {"packet_index": index, "experimental_split": "sealed_test", "policy": policy, "action": action,
               "seed": seed, "prompt": prompt(damaged, previous), "raw_text": text, "raw_text_sha256": sha(text.encode()),
               "output_token_ids": tokens, "output_token_count": count, "input_token_count": 17,
               "generation_call_wall_seconds": 0.125, "cuda_event_span_milliseconds": 100,
               "eos_observed": True, "effective_eos_token_ids": [151643, 151645], "cleaned": cleaned,
               "known_projected": projected, "observable": observable}
        records.append(row)
        attempts.append({"packet_index": index, "policy": policy, "action": action, "seed": seed,
                         "dispatch_intent_recorded": True, "synchronized_completed": True, "output_retained": True,
                         "wall_to_synchronization_seconds": 0.1, "cuda_event_span_milliseconds": 100})
        return row
    actor = ast.parse((HERE / "online_v1/run_cloud.py").read_text())
    actor_try = next(n for n in actor.body if isinstance(n, ast.Try))
    loop = next(n for n in actor_try.body if isinstance(n, ast.For) and isinstance(n.target, ast.Name) and n.target.id == "packet")
    exec(compile(ast.Module(body=[loop], type_ignores=[]), "actual_online_loop", "exec"),
         {"INPUTS": inputs, "GATE": gate, "time": clock, "order": order, "choose": choose, "features": features,
          "decide": decide, "generate_action": generate_action, "write": simulated_write, "decisions": decisions,
          "policy_runs": runs, "sha": sha})
    values.update({"PLAN.json": plan, "OUTPUTS.json": {"records": records, "complete": True, "target_content_received": False},
                   "DECISIONS.json": {"decisions": decisions, "complete": True}, "POLICY_RUNS.json": {"policy_runs": runs, "complete": True},
                   "MODEL_MANIFEST.json": {"complete": True, "model": plan["model"], "files": [plan["transport"]["weight"]]}})
    values["RUN_MANIFEST.json"] = {"plan": plan, "source_sha256": sources["run_cloud.py"], "passed": True, "input_count": 32,
          "target_bytes_received": 0, "model_training_calls": 0, "wall_seconds": clock.now + 3, "load_seconds": 1,
          "download_seconds": 1, "generation_attempts": attempts, "dispatch_intents": len(records),
          "synchronized_completed_calls": len(records), "output_retained_calls": len(records), "uncertain_physical_call_count": 0,
          "effective_generation_config": {key: plan["generation"][key] for key in ("do_sample", "temperature", "top_p", "top_k", "max_new_tokens")}}
    values["PREDICTIONS_FIXED_BEFORE_SCORING.json"] = {"outputs_fixed": True, "target_content_received": False, "source_sha256": sources["run_cloud.py"]}
    return values, refreeze(values), sources


def main():
    checks, scenarios = [], []
    selection_path = HERE / "new_cohort/runtime_v2/selection/SELECTION_MANIFEST.json"
    selection = json.loads(selection_path.read_text())
    for ties in (False, True):
        values, identities, sources = fixture(ties)
        admitted = admit_execution(values, identities, sources)
        expected_refines = 0 if ties else 20
        assert sum(r["selected_action"] == "refine" for r in admitted["policies"][PRIMARY]) == expected_refines
        assert admitted["actual_batch"]["all_recorded_call_cost"]["call_count"] == 128 + expected_refines
        targets = {"experimental_split": "sealed_test", "packets": [
            {"packet_index": p["packet_index"], "target_text": p["damaged_text"].replace("_", "a"),
             "participant_id": selection["participants"]["sealed_test"][(p["packet_index"] - 64) // 8]}
            for p in values["INPUTS.json"]["packets"]]}
        result = evaluate(admitted, targets, selection["participants"]["sealed_test"])
        initial = result["policies"][POLICIES[1]]["groups"]["all_sealed_test"]
        refined = result["policies"][POLICIES[2]]["groups"]["all_sealed_test"]
        assert initial["exact_captions"] == 0 and refined["exact_captions"] == 32
        assert initial["mean_quality"]["missing_character_accuracy"] == "0" and refined["mean_quality"]["legacy_byte_edit_quality"] == "1"
        assert initial["mean_quality"]["known_character_accuracy"] == "1"
        assert refined["actual_call_cost_total"]["call_count"] == 64
        for rate in (0, 1/256, 1/64):
            costs = [r["actual_cost"]["output_token_count"] for r in admitted["policies"][POLICIES[2]]]
            independent = -math.log(sum(math.exp(-(1 - rate * cost)) for cost in costs) / 32)
            key = "0" if rate == 0 else ("1/256" if rate == 1/256 else "1/64")
            assert abs(float(refined["empirical_net_ce_rho_1"][key]) - independent) < 1e-12
        assert all(row["identical_initial_raw_texts"] == 32 and row["identical_initial_token_sequences"] == 0
                   for row in result["between_policy_same_seed_output_comparison"])
        scenarios.append({"exact_ties": ties, "synthetic_calls": 128 + expected_refines, "primary_refinements": expected_refines})
    checks.append("actual actor loop admitted for mixed and exact-tie gates, all 96 fresh policy slots")
    checks.append("three policies, three CE rates and four participant groups match independent synthetic expectations")
    values, identities, sources = fixture()
    def add_unexecuted_branch(changed):
        row = copy.deepcopy(changed["OUTPUTS.json"]["records"][-1])
        prior = next(r for r in changed["OUTPUTS.json"]["records"] if (r["packet_index"], r["policy"], r["action"]) == (95, PRIMARY, "initial"))
        damaged = changed["INPUTS.json"]["packets"][-1]["damaged_text"]
        row.update(policy=PRIMARY, action="refine", seed=2026123900 + 95, prompt=prompt(damaged, prior["cleaned"]))
        changed["OUTPUTS.json"]["records"].append(row)
    mutations = [
        ("unknown physical call", lambda v: v["RUN_MANIFEST.json"]["generation_attempts"][0].update(synchronized_completed=False)),
        ("decision arithmetic", lambda v: v["DECISIONS.json"]["decisions"][2].update(action="initial")),
        ("rotation", lambda v: v["DECISIONS.json"]["decisions"][0].update(order_position=2)),
        ("cost reconciliation", lambda v: v["POLICY_RUNS.json"]["policy_runs"][0].update(output_tokens=0)),
        ("durable count", lambda v: v["RUN_MANIFEST.json"].update(dispatch_intents=0)),
        ("seed", lambda v: v["OUTPUTS.json"]["records"][0].update(seed=0)),
        ("raw response", lambda v: v["OUTPUTS.json"]["records"][0].update(raw_text_sha256="b" * 64)),
        ("effective controls", lambda v: v["RUN_MANIFEST.json"]["effective_generation_config"].update(max_new_tokens=65)),
        ("missing fresh initial", lambda v: v["OUTPUTS.json"]["records"].pop()),
        ("unexecuted branch", add_unexecuted_branch),
        ("future-conditioned prompt", lambda v: next(r for r in v["OUTPUTS.json"]["records"] if r["action"] == "refine").update(prompt="future response")),
        ("negative cost", lambda v: v["OUTPUTS.json"]["records"][0].update(generation_call_wall_seconds=-1)),
        ("selected payload", lambda v: v["POLICY_RUNS.json"]["policy_runs"][0].update(selected_output_sha256="c" * 64)),
    ]
    for name, mutate in mutations:
        changed = copy.deepcopy(values)
        mutate(changed)
        try:
            admit_execution(changed, refreeze(changed), sources)
        except (ValueError, KeyError):
            checks.append("reject " + name + " even when output hashes are refreshed")
        else:
            raise AssertionError("accepted " + name)
    with tempfile.TemporaryDirectory(prefix="hepta-online-score-synthetic-") as tmp:
        root = Path(tmp)
        artifacts, bundle = root / "artifacts", root / "bundle"
        artifacts.mkdir(); bundle.mkdir()
        for name in ORIGINAL_NAMES:
            (artifacts / name).write_bytes(b"synthetic dependency log\n" if name == "dependencies.log" else encoded(values[name]))
        write(artifacts / "ORIGINAL_ARTIFACT_MANIFEST.json", {"files": [{"name": name, "bytes": (artifacts / name).stat().st_size,
              "sha256": sha((artifacts / name).read_bytes())} for name in ORIGINAL_NAMES]})
        for name in BUNDLE_NAMES:
            (bundle / name).write_bytes(b"# synthetic source receipt; not executed\n" if name == "cloud_task.py" else encoded(values[name]))
        write(bundle / "SOURCE_MANIFEST.json", {"sealed_targets_read": False, "files": [{"path": name, "bytes": (bundle / name).stat().st_size,
              "sha256": sha((bundle / name).read_bytes())} for name in BUNDLE_NAMES], "source_files": [{"path": name, "sha256": digest} for name, digest in sources.items()]})
        admitted, _, _ = load_evidence(artifacts, bundle, selection_path)
        assert admitted["target_free_admission_passed"] is True
        checks.append("serialized original/source manifests bind every admitted file before labels")
        with (artifacts / "OUTPUTS.json").open("a") as handle:
            handle.write(" ")
        command = [sys.executable, str(HERE / "score_online.py"), "--artifacts", str(artifacts), "--bundle", str(bundle),
                   "--selection-manifest", str(selection_path), "--targets", str(root / "unmounted/TARGETS_sealed_test.json"), "--out", str(root / "rejected")]
        process = subprocess.run(command, capture_output=True, text=True)
        failure = json.loads((root / "rejected/SCORING_FAILURE.json").read_text())
        assert process.returncode != 0 and failure["sealed_target_read_attempted"] is False
        assert "OUTPUTS.json identity" in failure["error"] and not (root / "rejected/ONLINE_SCORES.json").exists()
        checks.append("CLI rejects changed evidence before attempting absent target file; preserves failure receipt")
    report = {"schema": "hepta.ndu.online-scoring-synthetic-verification.v1", "passed": True, "check_count": len(checks),
              "checks": checks, "scenarios": scenarios, "actual_model_calls": 0, "real_scoring_targets_read": False,
              "source_sha256": {name: sha((HERE / name).read_bytes()) for name in ("online_admission.py", "score_online.py", "verify_online_scoring.py")}}
    write(HERE / "online_scoring_verification_results.json", report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
