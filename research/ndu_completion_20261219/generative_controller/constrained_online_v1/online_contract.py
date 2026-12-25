"""Target-free admission and fresh-prefix decisions for constrained online execution."""
import hashlib
import json
import math

from mask_fsa import current_caption_mask, require
from constrained_controller.inference import ARITHMETIC, raw_features, decide

PRIMARY = "ndu/uncertainty10/eta_1_256"
POLICIES = (PRIMARY, "always_initial/raw", "always_refine/raw")
INFERENCE_SHA = "67e1c4c1e494fb5308d43ec23d157a4cf03ff0a0de23fd86e4affd9319251754"
UNCERTAINTY_SHA = "9fe88600acdd1442a33fbf2e68f05b1d70f7b2a3cdc440501410f91fc8cbc5ab"
CRITIC_PLAN_SHA = "b9c2ecde7215e18a8f8d92d0f28cad73e47173029d04b2a4387c76ba0cb0565b"


def admit(plan, inputs, gate, fixed, identities):
    """There is no target-file argument and no selection of a new primary family."""
    require(set(inputs) == {"schema", "source_license", "target_content_included", "packets"}, "actor input keys")
    require(inputs["target_content_included"] is False, "target-free actor inputs")
    packets = inputs["packets"]
    require(len(packets) == 32 and [row["packet_index"] for row in packets] == list(range(64, 96)), "sealed input indices")
    for packet in packets:
        require(set(packet) == {"packet_index", "damaged_text", "input_bytes", "input_sha256", "experimental_split"}, "packet keys")
        raw = current_caption_mask(packet["damaged_text"])
        require(packet["experimental_split"] == "sealed_test" and packet["input_bytes"] == len(raw)
                and packet["input_sha256"] == hashlib.sha256(raw).hexdigest(), "sealed input identity")
    require(plan["frozen_artifacts"] == identities, "frozen actor/gate/marker identities")
    require(identities["INPUTS.json"] == {"bytes": plan["baseline_identity"]["input_bytes"],
            "sha256": plan["baseline_identity"]["input_sha256"]}, "predeclared online input byte identity")
    require(set(gate) == {"schema", "family", "feature_family", "candidate", "critic_sha256", "critic_plan_sha256",
            "method", "variant", "eta", "regularization", "calibration_selection", "features", "heads",
            "token_budget", "refinement_reservation", "log_moment_clips", "tie_rule", "inference_source_sha256",
            "uncertainty_source_sha256", "arithmetic_contract", "sealed_targets_read"}, "gate contains only declared fields")
    require(set(fixed) == {"critic_sha256", "critic_plan_sha256", "sealed_targets_read", "candidate_count",
            "selected_family_count", "online_gate_sha256", "admission_sha256"}, "fit marker contains only declared fields")
    require(set(gate["calibration_selection"]) == {"candidate", "regularization", "calibration_net_ce",
            "within_tolerance_candidates"}, "declared calibration selection fields")
    require(gate["schema"] == "hepta.ndu.raw-constrained-online-gate.v1", "constrained online gate schema")
    require(gate["family"] == PRIMARY and gate["feature_family"] == "uncertainty10"
            and gate["method"] == "ndu" and gate["variant"] == "raw", "fixed primary family")
    require(gate["eta"] == "1/256" and gate["token_budget"] == 128 and gate["refinement_reservation"] == 64,
            "fixed rate, token budget and reservation")
    require(gate["log_moment_clips"] == {"stop": ["-1", "0"], "refine": ["-1", "64*eta"]}, "frozen clips")
    require(gate["inference_source_sha256"] == INFERENCE_SHA and gate["uncertainty_source_sha256"] == UNCERTAINTY_SHA
            and gate["arithmetic_contract"] == ARITHMETIC, "frozen shared inference arithmetic")
    require(gate["critic_plan_sha256"] == CRITIC_PLAN_SHA and gate["features"] == plan["controller"]["features"],
            "predeclared critic plan and feature order")
    require(gate["tie_rule"] == "strict comparison; equality stops", "frozen strict tie rule")
    require(gate["regularization"] in ("1/100", "1/10", "1"), "calibration lambda menu")
    require(gate["candidate"] == PRIMARY+"/lambda_"+gate["regularization"].replace("/", "_"), "primary candidate identity")
    require(gate["calibration_selection"]["candidate"] == gate["candidate"]
            and gate["calibration_selection"]["regularization"] == gate["regularization"], "calibration-selected gate")
    require(gate["sealed_targets_read"] is False and fixed["sealed_targets_read"] is False, "pre-test critic freeze")
    require(fixed["online_gate_sha256"] == identities["ONLINE_GATE.json"]["sha256"]
            and fixed["critic_sha256"] == gate["critic_sha256"]
            and fixed["critic_plan_sha256"] == gate["critic_plan_sha256"], "fit/gate marker bindings")
    require(fixed["candidate_count"] == 36 and fixed["selected_family_count"] == 12, "full fixed critic menu")
    require(tuple(plan["policies"]) == POLICIES and set(gate["heads"]) == {"stop", "refine"}, "policy/head identities")
    for head in gate["heads"].values():
        weights = head["weights"]
        require(set(head) == {"weights"} and len(weights) == 10
                and all(type(value) in (int, float) and math.isfinite(value) for value in weights), "ten finite weights")
    return packets


def order(packet_index):
    require(type(packet_index) is int and 64 <= packet_index < 96, "schedule input index")
    offset = packet_index % len(POLICIES)
    return POLICIES[offset:]+POLICIES[:offset]


def choose(policy, packet, slot, initial, gate):
    """Only this policy's fresh, actually retained initial output may enter the gate."""
    require(policy in POLICIES and initial["policy"] == policy and initial["action"] == "initial"
            and initial["packet_index"] == packet["packet_index"] and initial["slot"] == slot
            and initial["record_ordinal"] == 2*slot, "fresh initial identity")
    require(initial["seed"] == 2026122900+packet["packet_index"], "predeclared initial seed")
    require(type(slot) is int and 0 <= slot < 96 and slot//3 == packet["packet_index"]-64
            and order(packet["packet_index"])[slot % 3] == policy, "scheduled policy slot")
    tokens = initial["output_token_count"]
    require(type(tokens) is int and 2 <= tokens <= len(packet["damaged_text"])+1 <= 64, "complete initial token bound")
    if policy == PRIMARY:
        values = raw_features(packet["damaged_text"], initial, "uncertainty10")
        return {"features": values, **decide(values, tokens, gate["heads"], "uncertainty10", "ndu", 1/256, budget=128)}
    action = "refine" if policy == POLICIES[2] else "initial"
    return {"features": None, "action": action, "refinement_admissible": tokens+64 <= 128,
            "reserved_output_tokens": 64 if action == "refine" else 0, "fixed_baseline": True}


def prompt(damaged, previous=None):
    current_caption_mask(damaged)
    text = ("Restore a short English kitchen-action caption. Each underscore is exactly one missing character. "
            "Preserve every visible character, every space, and the exact character count. "
            "Return only the completed caption, with no explanation or quotation marks.\nDamaged caption: "+damaged)
    if previous is not None:
        require(type(previous) is str and previous.isascii() and len(previous) == len(damaged), "raw prior output length")
        text += "\nPrevious attempt: "+previous+"\nRepair that attempt using the visible characters and ordinary kitchen language."
    return text


def canonical_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode("utf-8")
