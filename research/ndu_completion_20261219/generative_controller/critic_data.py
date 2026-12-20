"""Admit the new cohort traces; labels are exposed only by train/calibration API."""
from fractions import Fraction as F
import json
import math

from critic import features
from freeze_decisions import HERE, MODEL_REVISION, need, observe, prompt, sha
from score_decisions import text_metrics

SPLITS = {"train": set(range(32)), "calibration": set(range(32, 64)), "sealed_test": set(range(64, 96))}
INPUT_IDENTITIES = {"train": "c98f47d78e2a9b16335af11dd2c44181ad5b34468d710e18758df66a3e9a6777",
                    "calibration": "6179e12ca650714b93a47c103c01f3502ac92df49f3decd1df752cd0e40b404e",
                    "sealed_test": "71d85b63fedbcfea805ff58ed082494ad43ad7f835c8407a76e43d23d68a3f59"}


def frozen_inputs():
    packets = {}
    for split, identity in INPUT_IDENTITIES.items():
        raw = (HERE/"new_cohort"/"runtime_v2"/"selection"/"actor_inputs"/("INPUTS_"+split+".json")).read_bytes()
        need(sha(raw) == identity, "frozen cohort input identity")
        value = json.loads(raw)
        need(value["experimental_split"] == split and value["target_content_included"] is False, "frozen input split")
        packets.update({p["packet_index"]: p for p in value["packets"]})
    return packets


def admit(inputs, outputs, runtime, fixed, output_sha):
    packets = {p["packet_index"]: p for p in inputs["packets"]}
    need(len(packets) == len(inputs["packets"]) and set(packets) == set(range(96)), "complete frozen 96-context cohort required")
    expected_inputs = frozen_inputs()
    need(all(all(p.get(k) == expected_inputs[i][k] for k in ("damaged_text", "input_bytes", "input_sha256"))
             for i, p in packets.items()), "generation inputs differ from frozen cohort")
    need(inputs.get("target_content_included") is False, "input target isolation")
    need(runtime.get("passed") is True and outputs.get("complete") is True and fixed.get("outputs_fixed") is True, "incomplete runtime")
    need(fixed.get("outputs_sha256") == output_sha and fixed.get("source_sha256") == runtime.get("source_sha256"), "prediction/source identity")
    need(runtime.get("target_bytes_received") == 0 and runtime.get("model_training_calls") == 0, "target receipt or decoder training")
    need(outputs.get("target_content_received") is False and fixed.get("target_content_received") is False, "target isolation declaration")
    plan = runtime["plan"]
    need(plan["model"]["id"] == "Qwen/Qwen3-0.6B" and plan["model"]["revision"] == MODEL_REVISION, "decoder identity")
    need(plan["generation"]["max_new_tokens"] == 64, "generation token bound")
    need(all(plan["generation"].get(k) == v for k, v in {"do_sample": True, "enable_thinking": False,
         "temperature": 0.7, "top_p": 0.8, "top_k": 20}.items()), "frozen generation configuration")
    records = outputs["records"]
    need(len(records) == 192 and fixed.get("model_calls") == 192, "generation count")
    indexed = {}
    for row in records:
        key = row["packet_index"], row["action"]
        need(key not in indexed and key[0] in packets and key[1] in ("initial", "refine"), "duplicate/unknown generation")
        split = next(name for name, indices in SPLITS.items() if key[0] in indices)
        need(row["experimental_split"] == split, "response split identity")
        packet = packets[key[0]]
        damaged = packet["damaged_text"]
        need(sha(damaged.encode()) == packet["input_sha256"] and len(damaged.encode()) == packet["input_bytes"], "input identity")
        need(sha(row["raw_text"].encode()) == row["raw_text_sha256"], "response identity")
        observed = observe(row["raw_text"], damaged)
        need((row["cleaned"], row["known_projected"], row["observable"]) == observed[:3], "derived payload/observable")
        need(type(row["output_token_count"]) is int and 0 <= row["output_token_count"] <= 64
             and len(row["output_token_ids"]) == row["output_token_count"], "output token count")
        need(type(row["input_token_count"]) is int and 0 < row["input_token_count"] <= 1024, "input token count")
        for field in ("generation_call_wall_seconds", "cuda_event_span_milliseconds"):
            need(type(row[field]) in (int, float) and math.isfinite(row[field]) and row[field] >= 0, "measured cost")
        indexed[key] = row
    for index, packet in packets.items():
        initial, refined = indexed[index, "initial"], indexed[index, "refine"]
        need(initial["prompt"] == prompt(packet["damaged_text"]), "initial prompt")
        need(refined["prompt"] == prompt(packet["damaged_text"], initial["cleaned"]), "refinement conditioning")
        for action, row in (("initial", initial), ("refine", refined)):
            base = plan["generation"]["initial_seed_base" if action == "initial" else "refinement_seed_base"]
            need(row["seed"] == base+index, "generation seed")
    attempts = runtime["generation_attempts"]
    need(len(attempts) == 192 and {(a["packet_index"], a["action"]) for a in attempts} == set(indexed), "durable attempt coverage")
    for item in attempts:
        need(all(item.get(k) is True for k in ("dispatch_intent_recorded", "synchronized_completed", "output_retained")), "unknown physical effect")
        need(item["seed"] == indexed[item["packet_index"], item["action"]]["seed"], "durable attempt seed identity")
    need(all(runtime.get(k) == 192 for k in ("dispatch_intents", "synchronized_completed_calls", "output_retained_calls"))
         and runtime.get("uncertain_physical_call_count") == 0, "durable count")
    return packets, indexed


def labeled_examples(packets, indexed, targets, split):
    need(split in ("train", "calibration"), "sealed labels forbidden to fitting API")
    need(targets["experimental_split"] == split, "label split mismatch")
    mapping = {p["packet_index"]: p for p in targets["packets"]}
    need(len(mapping) == 32 and len(targets["packets"]) == 32 and set(mapping) == SPLITS[split], "label coverage")
    result = []
    for index in sorted(SPLITS[split]):
        packet, target = packets[index], mapping[index]
        initial, refined = indexed[index, "initial"], indexed[index, "refine"]
        quality = {}
        for variant in ("cleaned", "known_projected"):
            quality[variant] = {action: str(F(text_metrics(row[variant], target["target_text"], packet["damaged_text"])["legacy_byte_edit_quality"]))
                                for action, row in (("stop", initial), ("refine", refined))}
        result.append({"packet_index": index, "experimental_split": split, "participant_id": target["participant_id"],
                       "features": features(packet["damaged_text"], initial),
                       "initial_output_tokens": initial["output_token_count"], "refine_output_tokens": refined["output_token_count"],
                       "quality": quality})
    return result
