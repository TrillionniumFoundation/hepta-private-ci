"""Admit complete online evidence without any scoring-target interface."""
import json
import math
from pathlib import Path

from critic_inference import ARITHMETIC, FEATURES, decide, features
from freeze_decisions import COSTS, HERE, MODEL_REVISION, ledger, need, observe, read, sha
from online_v1.online_contract import POLICIES, PRIMARY, admit as admit_contract, choose, order, prompt

SELECTION_SHA256 = "0cbbb6d1f40975173b6f6e0c4ecfff1fd8f46df2075e33a483d1e9e710eaf549"
CRITIC_PLAN_SHA256 = "522f1c246f57149b8f28da6e713218c727ed193cc7fc4d8856b59a91983164da"
ORIGINAL_NAMES = ("INPUTS.json", "PLAN.json", "dependencies.log", "MODEL_MANIFEST.json", "OUTPUTS.json",
                  "RUN_MANIFEST.json", "PREDICTIONS_FIXED_BEFORE_SCORING.json", "ONLINE_GATE.json",
                  "CRITICS_FIXED_BEFORE_TEST_SCORING.json", "DECISIONS.json", "POLICY_RUNS.json")
BUNDLE_NAMES = ("INPUTS.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json", "PLAN.json", "cloud_task.py")


def nonnegative(value, label):
    need(type(value) in (int, float) and math.isfinite(value) and value >= 0, "invalid " + label)


def identity(path):
    raw = Path(path).read_bytes()
    return raw, {"path": str(Path(path).resolve()), "bytes": len(raw), "sha256": sha(raw)}


def check_identity(observed, expected, label):
    need(all(observed[key] == expected[key] for key in ("bytes", "sha256")), label + " identity")


def load_evidence(artifacts, bundle, selection_path):
    """Every file read here is actor evidence, a source bundle, or a label-free manifest."""
    original, original_id = read(artifacts / "ORIGINAL_ARTIFACT_MANIFEST.json")
    expected = {row["name"]: row for row in original["files"]}
    need(len(original["files"]) == len(expected) and set(expected) == set(ORIGINAL_NAMES), "original artifact coverage")
    values, identities = {}, {"original_manifest": original_id}
    for name in ORIGINAL_NAMES:
        raw, identities[name] = identity(artifacts / name)
        check_identity(identities[name], expected[name], name)
        if name.endswith(".json"):
            values[name] = json.loads(raw)
    source, identities["source_manifest"] = read(bundle / "SOURCE_MANIFEST.json")
    need(source["sealed_targets_read"] is False, "source bundle target isolation")
    frozen = {row["path"]: row for row in source["files"]}
    need(len(source["files"]) == len(frozen) and set(frozen) == set(BUNDLE_NAMES), "source artifact coverage")
    for name in BUNDLE_NAMES:
        _, item = identity(bundle / name)
        check_identity(item, frozen[name], "bundle " + name)
        if name != "cloud_task.py":
            check_identity(identities[name], frozen[name], "runtime versus source " + name)
    sources = {row["path"]: row["sha256"] for row in source["source_files"]}
    source_paths = {"run_cloud.py": HERE / "online_v1/run_cloud.py", "online_contract.py": HERE / "online_v1/online_contract.py",
                    "critic_inference.py": HERE / "critic_inference.py"}
    need(len(source["source_files"]) == 3 and set(sources) == set(source_paths), "source module coverage")
    need(all(sha(path.read_bytes()) == sources[name] for name, path in source_paths.items()), "frozen source modules changed")
    selection, identities["selection_manifest"] = read(selection_path)
    need(identities["selection_manifest"]["sha256"] == SELECTION_SHA256, "frozen cohort selection identity")
    reference, reference_id = read(HERE / "new_cohort/runtime_v2/selection/actor_inputs/INPUTS_sealed_test.json")
    reference_entry = next(row for row in selection["artifacts"] if row["name"] == "actor_inputs/INPUTS_sealed_test.json")
    check_identity(reference_id, reference_entry, "frozen sealed actor inputs")
    expected_packets = [{**packet, "experimental_split": reference["experimental_split"]} for packet in reference["packets"]]
    need(values["INPUTS.json"]["packets"] == expected_packets, "online versus selected inputs")
    admitted = admit_execution(values, identities, sources)
    return admitted, selection, identities


def admit_execution(values, identities, sources):
    plan, gate, weights = (values[name] for name in ("PLAN.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json"))
    runtime, fixed = values["RUN_MANIFEST.json"], values["PREDICTIONS_FIXED_BEFORE_SCORING.json"]
    outputs, decisions, runs = (values[name] for name in ("OUTPUTS.json", "DECISIONS.json", "POLICY_RUNS.json"))
    contract_ids = {name: {key: identities[name][key] for key in ("bytes", "sha256")} for name in BUNDLE_NAMES[:3]}
    packets = admit_contract(plan, values["INPUTS.json"], gate, weights, contract_ids, sources["critic_inference.py"], ARITHMETIC)
    need(gate["features"] == list(FEATURES) and gate["critic_plan_sha256"] == CRITIC_PLAN_SHA256, "frozen critic feature/menu")
    need(runtime["plan"] == plan and runtime["source_sha256"] == sources["run_cloud.py"] == fixed["source_sha256"], "runtime source/plan")
    need(runtime["passed"] is True and runtime["input_count"] == 32 and all(v["complete"] is True for v in (outputs, decisions, runs)), "complete online runtime")
    need(runtime["target_bytes_received"] == 0 and runtime["model_training_calls"] == 0, "online target/training isolation")
    need(outputs["target_content_received"] is False and fixed["target_content_received"] is False and fixed["outputs_fixed"] is True, "online freeze declaration")
    for name, field in (("OUTPUTS.json", "outputs_sha256"), ("DECISIONS.json", "decisions_sha256"),
                        ("POLICY_RUNS.json", "policy_runs_sha256"), ("ONLINE_GATE.json", "online_gate_sha256")):
        need(fixed[field] == identities[name]["sha256"], "fixed online " + name)
    need(plan["model"] == {"dtype": "float16", "id": "Qwen/Qwen3-0.6B", "revision": MODEL_REVISION,
                            "training": False, "trust_remote_code": False}, "frozen online decoder")
    generation = plan["generation"]
    expected_generation = {"do_sample": True, "enable_thinking": False, "initial_seed_base": 2026122900,
                           "refinement_seed_base": 2026123900, "max_new_tokens": 64, "temperature": 0.7,
                           "top_k": 20, "top_p": 0.8, "minimum_calls": 128, "maximum_calls": 160,
                           "same_seed_across_policies": True}
    need(all(generation[key] == value for key, value in expected_generation.items()), "frozen online generation")
    need(all(runtime["effective_generation_config"][key] == generation[key] for key in
             ("do_sample", "temperature", "top_p", "top_k", "max_new_tokens")), "effective generation controls")
    model = values["MODEL_MANIFEST.json"]
    need(model["complete"] is True and model["model"] == plan["model"], "complete model manifest")
    weight = next(row for row in model["files"] if row["path"] == "model.safetensors")
    check_identity(weight, plan["transport"]["weight"], "pinned decoder weights")
    for field in ("wall_seconds", "download_seconds", "load_seconds"):
        nonnegative(runtime[field], field)
    packet_map = {row["packet_index"]: row for row in packets}
    records, indexed = outputs["records"], {}
    need(128 <= len(records) <= 160 and fixed["model_calls"] == len(records), "physical call count")
    for row in records:
        key = row["packet_index"], row["policy"], row["action"]
        need(key not in indexed and key[0] in packet_map and key[1] in POLICIES and key[2] in ("initial", "refine"), "unique online call")
        need(row["experimental_split"] == "sealed_test", "online response split")
        need(sha(row["raw_text"].encode()) == row["raw_text_sha256"], "raw response identity")
        need((row["cleaned"], row["known_projected"], row["observable"]) == observe(row["raw_text"], packet_map[key[0]]["damaged_text"])[:3], "online postprocessing")
        need(type(row["input_token_count"]) is int and 0 < row["input_token_count"] <= 1024, "online input tokens")
        ids = row["output_token_ids"]
        need(type(row["output_token_count"]) is int and 0 <= row["output_token_count"] <= 64 and len(ids) == row["output_token_count"]
             and all(type(token) is int and token >= 0 for token in ids), "online output tokens")
        need(row["effective_eos_token_ids"] == [151643, 151645] and row["eos_observed"] == bool(ids and ids[-1] in row["effective_eos_token_ids"]), "online EOS evidence")
        for field in COSTS[2:]:
            nonnegative(row[field], field)
        base = generation["initial_seed_base" if key[2] == "initial" else "refinement_seed_base"]
        need(row["seed"] == base + key[0], "same predeclared seed across policies")
        indexed[key] = row
    slots = [(index, policy) for index in range(64, 96) for policy in order(index)]
    need([(row["packet_index"], row["policy"]) for row in decisions["decisions"]] == slots, "all decision rotation slots")
    need([(row["packet_index"], row["policy"]) for row in runs["policy_runs"]] == slots, "all policy-run rotation slots")
    expected_calls, normalized = [], {policy: [] for policy in POLICIES}
    for (index, policy), decision, run in zip(slots, decisions["decisions"], runs["policy_runs"]):
        damaged = packet_map[index]["damaged_text"]
        need((index, policy, "initial") in indexed, "fresh initial required for every policy")
        initial = indexed[index, policy, "initial"]
        need(initial["prompt"] == prompt(damaged), "online initial prompt")
        choice = choose(policy, damaged, initial, gate, features, decide)
        need(all(decision[key] == value for key, value in choice.items()), "online decision arithmetic recomputation")
        position = order(index).index(policy)
        need(decision["order_position"] == run["order_position"] == position, "online rotation position")
        need(decision["chosen_before_refine_dispatch"] is True and decision["initial_raw_text_sha256"] == initial["raw_text_sha256"]
             and decision["initial_output_token_count"] == initial["output_token_count"], "decision binds fresh initial")
        nonnegative(decision["control_compute_wall_seconds"], "control wall time")
        prefix = [initial]
        if choice["action"] == "refine":
            need((index, policy, "refine") in indexed, "chosen refinement must be observed")
            refined = indexed[index, policy, "refine"]
            need(refined["prompt"] == prompt(damaged, initial["cleaned"]), "refinement uses this policy's raw-cleaned predecessor")
            prefix.append(refined)
        expected_calls.extend((index, policy, row["action"]) for row in prefix)
        cost = ledger(prefix)
        need(run["selected_action"] == choice["action"] and run["selected_variant"] == "known_projected", "online selected output")
        selected = prefix[-1]["known_projected"]
        need(run["selected_output_sha256"] == sha(selected.encode("ascii")), "online selected output identity")
        cost_map = {"actual_model_calls": "call_count", "output_tokens": "output_token_count", "input_tokens": "input_token_count",
                    "generation_call_wall_seconds": "generation_call_wall_seconds", "cuda_event_span_milliseconds": "cuda_event_span_milliseconds"}
        need(all(run[key] == cost[value] for key, value in cost_map.items()) and run["output_tokens"] <= 128, "actual policy cost reconciliation")
        need(run["control_compute_wall_seconds"] == decision["control_compute_wall_seconds"], "control wall reconciliation")
        nonnegative(run["policy_wall_seconds_including_evidence_writes"], "policy wall time")
        need(run["policy_wall_seconds_including_evidence_writes"] >= run["generation_call_wall_seconds"] + run["control_compute_wall_seconds"], "nested measured wall spans")
        normalized[policy].append({"packet_index": index, "damaged_text": damaged, "selected_text": selected,
                                   "selected_action": choice["action"], "actual_cost": cost,
                                   "control_compute_wall_seconds": run["control_compute_wall_seconds"],
                                   "policy_wall_seconds_including_evidence_writes": run["policy_wall_seconds_including_evidence_writes"],
                                   "initial_raw_text_sha256": initial["raw_text_sha256"], "initial_output_token_ids": initial["output_token_ids"]})
    need([(r["packet_index"], r["policy"], r["action"]) for r in records] == expected_calls, "no missing or extra online branch")
    attempts = runtime["generation_attempts"]
    need([(a["packet_index"], a["policy"], a["action"]) for a in attempts] == expected_calls, "durable attempt sequence")
    for attempt, row in zip(attempts, records):
        need(all(attempt[key] is True for key in ("dispatch_intent_recorded", "synchronized_completed", "output_retained")), "unknown physical call")
        need(attempt["seed"] == row["seed"] and attempt["cuda_event_span_milliseconds"] == row["cuda_event_span_milliseconds"], "attempt/response identity")
        nonnegative(attempt["wall_to_synchronization_seconds"], "synchronized wall span")
        need(attempt["wall_to_synchronization_seconds"] <= row["generation_call_wall_seconds"], "synchronization timing")
    need(all(runtime[key] == len(records) for key in ("dispatch_intents", "synchronized_completed_calls", "output_retained_calls"))
         and runtime["uncertain_physical_call_count"] == 0, "durable completed counts")
    total_policy_wall = sum(row["policy_wall_seconds_including_evidence_writes"] for row in runs["policy_runs"])
    need(total_policy_wall <= runtime["wall_seconds"], "policy time within full runtime")
    return {"policies": normalized, "actual_batch": {"all_recorded_call_cost": ledger(records),
            "run_wall_seconds": runtime["wall_seconds"], "download_seconds": runtime["download_seconds"],
            "model_load_seconds": runtime["load_seconds"], "policy_wall_seconds_sum": total_policy_wall,
            "run_wall_seconds_outside_policy_spans": runtime["wall_seconds"] - total_policy_wall,
            "uncertain_physical_call_count": 0}, "target_free_admission_passed": True,
            "source_sha256": sources, "primary_regularization": gate["regularization"]}
