"""Admit the fixed 192 raw trajectories; labels exposed only through train/cal API."""
from fractions import Fraction as F
import math

from freeze_decisions import COSTS, HERE, MODEL_REVISION, ledger, need, prompt, read, sha
from score_decisions import text_metrics
from .artifact_io import MAX_DECODED, MAX_PARTS, PART_BYTES, bind_bundle, load_originals, load_record
from .fitting import PLAN_SHA256
from .inference import raw_features
from .raw_validation import EOS_IDS, mask_bytes, replay_completed_output
from .tokenizer_evidence import validate_processor, validate_tokenizer
from .uncertainty_observation import ARITHMETIC

INPUT_SHA256 = "39fabb894605438224f11fd1ff08f3fb0c6da3655b0662c9c6eed13d1b77185b"
SELECTION_SHA256 = "0cbbb6d1f40975173b6f6e0c4ecfff1fd8f46df2075e33a483d1e9e710eaf549"
SPLITS = {"train": set(range(32)), "calibration": set(range(32, 64)), "sealed_test": set(range(64, 96))}
SCORE_STAGE = "actual GenerateDecoderOnlyOutput.scores after ASCII mask, temperature, top_k, top_p"


def finite_nonnegative(value, label):
    need(type(value) in (int, float) and math.isfinite(value) and value >= 0, "nonnegative finite " + label)


def admit_headers(values, identities, controller_plan):
    inputs, output, runtime = (values[name] for name in ("INPUTS.json", "OUTPUTS.json", "RUN_MANIFEST.json"))
    actor_plan, fixed = values["PLAN.json"], values["PREDICTIONS_FIXED_BEFORE_SCORING.json"]
    need(output["schema"] == "hepta.ndu.constrained-text-payloads.v1", "constrained output schema")
    need(runtime["passed"] is True and output["complete"] is True and fixed["outputs_fixed"] is True, "complete constrained execution")
    need(runtime["plan"] == actor_plan and runtime["source_sha256"] == fixed["source_sha256"], "actor plan/source binding")
    need(runtime["target_bytes_received"] == runtime["model_training_calls"] == 0 and output["target_content_received"] is False
         and fixed["target_content_received"] is False and inputs["target_content_included"] is False, "target/training isolation")
    bindings = fixed["artifact_sha256"]
    expected_bound = {"OUTPUTS.json", "TOKEN_BYTES.json", "TOKENIZER_ADMISSION.json", "PROCESSOR_PREFLIGHT.json", "DECODER_SOURCE_MANIFEST.json", "INPUTS.json", "PLAN.json"}
    need(set(bindings) == expected_bound and all(identities[name]["sha256"] == digest for name, digest in bindings.items()), "frozen constrained artifact identities")
    need(identities["INPUTS.json"]["sha256"] == INPUT_SHA256 and actor_plan["cohort"]["critic_plan_sha256"] == PLAN_SHA256, "frozen cohort and raw critic plan")
    need(actor_plan["model"] == {"dtype": "float16", "id": "Qwen/Qwen3-0.6B", "revision": MODEL_REVISION,
                                 "training": False, "trust_remote_code": False}, "fixed decoder identity")
    generation = actor_plan["generation"]
    required = {"calls_per_packet": 2, "do_sample": True, "enable_thinking": False, "initial_seed_base": 2026122900,
                "refinement_seed_base": 2026123900, "max_new_tokens": 64, "maximum_calls": 192,
                "temperature": 0.7, "top_p": 0.8, "top_k": 20, "use_model_defaults": False}
    need(all(generation[key] == value for key, value in required.items()), "predeclared generation settings")
    storage = actor_plan["artifact_storage"]
    need(storage["record_part_bytes"] == PART_BYTES and storage["maximum_parts_per_record"] == MAX_PARTS
         and storage["maximum_decoded_bytes_per_record"] == MAX_DECODED, "predeclared record capacities")
    need(actor_plan["uncertainty_observations"]["canonical_source_sha256"] == controller_plan["normalized_score_observations"]["canonical_source_sha256"], "canonical observation identity")
    need(runtime["input_count"] == 96 and len(inputs["packets"]) == 96 and [p["packet_index"] for p in inputs["packets"]] == list(range(96)), "complete fixed input order")
    packets = {packet["packet_index"]: packet for packet in inputs["packets"]}
    for index, packet in packets.items():
        need(type(index) is int and set(packet) == {"packet_index", "damaged_text", "input_bytes", "input_sha256", "experimental_split"}, "target-free packet roles")
        raw = mask_bytes(packet["damaged_text"])
        split = next(name for name, indices in SPLITS.items() if index in indices)
        need(packet["experimental_split"] == split and packet["input_bytes"] == len(raw) and packet["input_sha256"] == sha(raw), "packet split and bytes")
    need(all(runtime["libraries"][name] == version for name, version in actor_plan["libraries"].items() if name != "torch"), "pinned runtime libraries")
    model = values["MODEL_MANIFEST.json"]
    need(model["complete"] is True and model["model"] == actor_plan["model"], "complete model artifact manifest")
    weight = next(row for row in model["files"] if row["path"] == "model.safetensors")
    need(all(weight[key] == actor_plan["transport"]["weight"][key] for key in ("path", "bytes", "sha256")), "pinned complete weights")
    need(all(not runtime["model_loading_info"].get(key) for key in ("missing_keys", "unexpected_keys", "mismatched_keys", "error_msgs")), "complete decoder weight load")
    for field in ("wall_seconds", "load_seconds", "preflight_seconds", "download_and_preflight_seconds"):
        finite_nonnegative(runtime[field], field)
    return packets


def load_cohort(root, bundle, selection_path):
    values, identities, manifest_files = load_originals(root)
    bind_bundle(bundle, values, identities)
    controller_plan, identities["controller_plan"] = read(HERE / "constrained_controller/PLAN.json")
    need(identities["controller_plan"]["sha256"] == PLAN_SHA256, "frozen raw controller plan")
    selection, identities["selection_manifest"] = read(selection_path)
    need(identities["selection_manifest"]["sha256"] == SELECTION_SHA256, "fixed participant-disjoint selection")
    packets = admit_headers(values, identities, controller_plan)
    table, contract_sha = validate_tokenizer(root, values, identities)
    validate_processor(values, list(packets.values()))
    runtime, output = values["RUN_MANIFEST.json"], values["OUTPUTS.json"]
    slots = [(index, action) for index in range(96) for action in ("initial", "refine")]
    need(len(output["records"]) == 192 and [(r["packet_index"], r["action"]) for r in output["records"]] == slots, "all 192 original record slots")
    attempts = runtime["generation_attempts"]
    need(len(attempts) == 192 and [(a["packet_index"], a["action"]) for a in attempts] == slots, "all 192 durable attempts")
    need(all(runtime[key] == 192 for key in ("dispatch_intents", "synchronized_completed_calls", "output_retained_calls"))
         and runtime["uncertain_physical_call_count"] == 0 and values["PREDICTIONS_FIXED_BEFORE_SCORING.json"]["model_calls"] == 192, "known physical call counts")
    indexed, used_parts, replay_rows = {}, set(), []
    for entry, attempt in zip(output["records"], attempts):
        row = load_record(root, entry, manifest_files)
        index, action = row["packet_index"], row["action"]
        packet = packets[index]
        need(row["schema"] == "hepta.ndu.ascii-mask-decoded-output.v1" and row["experimental_split"] == packet["experimental_split"], "raw record schema/split")
        need(row["postprocessing_applied"] is False and row["projection_applied"] is False, "unmodified raw output")
        need(row["input_sha256"] == packet["input_sha256"] and row["raw_text_sha256"] == sha(row["raw_text"].encode("ascii")), "raw/input identity")
        need(row["token_table_sha256"] == identities["TOKEN_BYTES.json"]["sha256"] and row["tokenizer_admission_contract_sha256"] == contract_sha, "raw token-table contract")
        need(row["score_stage"] == SCORE_STAGE and row["normalization_arithmetic"] == ARITHMETIC
             and all(step["score_stage"] == SCORE_STAGE for step in row["token_observations"]), "actual final-score source")
        replay = replay_completed_output(packet["damaged_text"], row, table)
        termination = row["termination_record"]
        need(all(termination[key] == row[key] for key in ("raw_text_sha256", "token_table_sha256", "maximum_new_tokens", "terminal_eos_id"))
             and termination["mask_sha256"] == packet["input_sha256"] and row["output_ascii_bytes"] == packet["input_bytes"], "termination identities")
        prior = indexed[index, "initial"]["raw_text"] if action == "refine" else None
        need(row["prompt"] == prompt(packet["damaged_text"], prior), "exact raw refinement predecessor")
        expected_seed = (2026122900 if action == "initial" else 2026123900) + index
        need(row["seed"] == attempt["seed"] == expected_seed and row["effective_eos_token_ids"] == list(EOS_IDS), "seed and EOS identities")
        need(type(row["input_token_count"]) is int and 0 < row["input_token_count"] <= 1024, "actual input token count")
        state_keys = ("model_dispatch_started", "model_generate_returned", "synchronized_completed", "output_validated")
        need(all(row["execution_state"][key] is True and attempt[key] is True for key in state_keys)
             and all(attempt[key] is True for key in ("dispatch_intent_recorded", "output_retained"))
             and not attempt.get("failed", False) and not attempt.get("known_not_dispatched", False), "completed validated physical attempt")
        need(attempt["record_artifact"] == entry["record_artifact"] and attempt["input_sha256"] == packet["input_sha256"]
             and attempt["maximum_new_tokens"] == row["maximum_new_tokens"] and attempt["output_token_count"] == row["output_token_count"], "durable output binding")
        need(attempt["experimental_split"] == packet["experimental_split"]
             and all(attempt[key] == row[key] for key in ("output_token_ids", "raw_text_sha256",
                 "score_reduction_wall_seconds", "whole_output_validation_wall_seconds")), "pre-storage decoded output checkpoint binding")
        for field in (*COSTS[2:], "score_reduction_wall_seconds", "whole_output_validation_wall_seconds"):
            finite_nonnegative(row[field], field)
        for field in ("wall_to_synchronization_seconds", "output_persistence_wall_seconds"):
            finite_nonnegative(attempt[field], field)
        need(row["cuda_event_span_milliseconds"] == attempt["cuda_event_span_milliseconds"]
             and row["generation_call_wall_seconds"] >= attempt["wall_to_synchronization_seconds"] + row["score_reduction_wall_seconds"] + row["whole_output_validation_wall_seconds"], "measured nested call costs")
        features = {family: raw_features(packet["damaged_text"], row, family) for family in ("raw7", "uncertainty10")} if action == "initial" else None
        compact = {key: row[key] for key in ("packet_index", "experimental_split", "action", "raw_text", "raw_text_sha256", "seed", *COSTS,
                   "score_reduction_wall_seconds", "whole_output_validation_wall_seconds")}
        compact.update(features=features, output_persistence_wall_seconds=attempt["output_persistence_wall_seconds"], decoded_record_sha256=entry["record_artifact"]["decoded_sha256"])
        indexed[index, action] = compact
        parts = {part["name"] for part in entry["record_artifact"]["parts"]}
        need(used_parts.isdisjoint(parts), "distinct physical record parts")
        used_parts.update(parts)
        replay_rows.append({"packet_index": index, "action": action, **replay})
        del row
    need(used_parts == {name for name in manifest_files if name.startswith("RECORD_")}, "no missing or unexplained record parts")
    batch = {"all_recorded_call_cost": ledger(list(indexed.values())), "run_wall_seconds": runtime["wall_seconds"],
             "load_seconds": runtime["load_seconds"], "preflight_seconds": runtime["preflight_seconds"],
             "download_and_preflight_seconds": runtime["download_and_preflight_seconds"], "uncertain_physical_call_count": 0,
             **{key + "_sum": sum(row[key] for row in indexed.values()) for key in
                ("score_reduction_wall_seconds", "whole_output_validation_wall_seconds", "output_persistence_wall_seconds")}}
    need(batch["all_recorded_call_cost"]["generation_call_wall_seconds"] + batch["output_persistence_wall_seconds_sum"] <= runtime["wall_seconds"], "recorded costs fit full runtime")
    admission = {"passed": True, "sealed_targets_read": False, "record_count": 192, "actual_batch": batch,
                 "per_record_replay": replay_rows, "token_table_entries": len(table), "input_artifacts": identities}
    return packets, indexed, selection, admission


def labeled_examples(packets, indexed, targets, split, selected_participants):
    need(split in ("train", "calibration"), "sealed labels forbidden to raw fitting API")
    need(targets["experimental_split"] == split, "raw label split")
    mapping = {row["packet_index"]: row for row in targets["packets"]}
    need(len(targets["packets"]) == 32 and set(mapping) == SPLITS[split], "raw train/cal label coverage")
    people = {row["participant_id"] for row in mapping.values()}
    need(people == set(selected_participants) and len(people) == 4
         and all(sum(row["participant_id"] == person for row in mapping.values()) == 8 for person in people), "fixed participant quotas")
    result = []
    for index in sorted(mapping):
        packet, target = packets[index], mapping[index]
        initial, refined = indexed[index, "initial"], indexed[index, "refine"]
        need(packet["experimental_split"] == split, "feature/label split binding")
        result.append({"packet_index": index, "experimental_split": split, "participant_id": target["participant_id"],
            "features": initial["features"], "initial_output_tokens": initial["output_token_count"],
            "refine_output_tokens": refined["output_token_count"],
            "quality": {action: str(F(text_metrics(row["raw_text"], target["target_text"], packet["damaged_text"])["legacy_byte_edit_quality"]))
                        for action, row in (("initial", initial), ("refine", refined))}})
    return result
