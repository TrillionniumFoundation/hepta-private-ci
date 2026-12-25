"""Target-free admission and policy scheduling for the frozen online comparison."""
import hashlib
import math

PRIMARY = "ndu/known_projected/eta_1_256"
POLICIES = (PRIMARY, "always_initial/known_projected", "always_refine/known_projected")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def admit(plan, inputs, gate, fixed, identities, inference_sha, arithmetic):
    """All identities come from the source bundle; no target-file API exists."""
    need(set(inputs) == {"schema", "source_license", "target_content_included", "packets"}, "actor input keys")
    need(inputs["target_content_included"] is False, "target-free actor inputs")
    packets = inputs["packets"]
    need(len(packets) == 32 and [p["packet_index"] for p in packets] == list(range(64, 96)), "sealed cohort indices")
    for packet in packets:
        need(set(packet) == {"packet_index", "damaged_text", "input_bytes", "input_sha256", "experimental_split"}, "packet keys")
        raw = packet["damaged_text"].encode("ascii")
        need(packet["experimental_split"] == "sealed_test" and 4 <= len(raw) <= 63, "sealed input domain")
        need(packet["input_bytes"] == len(raw) and packet["input_sha256"] == sha(raw), "input byte identity")
    need(all(plan["frozen_artifacts"][name] == identity for name, identity in identities.items()), "frozen artifact identities")
    need(gate["schema"] == "hepta.ndu.online-conditional-moment-gate.v1", "online gate schema")
    need(gate["family"] == PRIMARY and gate["method"] == "ndu" and gate["variant"] == "known_projected", "primary family")
    need(gate["eta"] == "1/256" and gate["token_budget"] == 128 and gate["refinement_reservation"] == 64, "frozen rate and budget")
    need(gate["log_moment_clips"] == {"stop": ["-1", "0"], "refine": ["-1", "64*eta"]}, "frozen clipping")
    need(gate["tie_rule"] == "strict comparison; equality stops", "frozen strict tie rule")
    need(gate["arithmetic_source_sha256"] == inference_sha and gate["arithmetic_contract"] == arithmetic, "shared arithmetic source")
    need(gate["sealed_targets_read"] is False and fixed["sealed_targets_read"] is False, "pre-test gate freeze")
    need(fixed["online_gate_sha256"] == identities["ONLINE_GATE.json"]["sha256"], "gate freeze identity")
    need(fixed["critic_sha256"] == gate["critic_sha256"] and fixed["critic_plan_sha256"] == gate["critic_plan_sha256"], "critic freeze identity")
    need(fixed["candidate_count"] == 36 and fixed["selected_family_count"] == 12, "frozen candidate menu")
    need(tuple(plan["policies"]) == POLICIES, "frozen policy order")
    for action in ("stop", "refine"):
        weights = gate["heads"][action]["weights"]
        need(len(weights) == 7 and all(type(w) in (int, float) and math.isfinite(w) for w in weights), "finite seven-coordinate head")
    return packets


def order(packet_index):
    need(type(packet_index) is int and 64 <= packet_index < 96, "schedule index")
    shift = packet_index % len(POLICIES)
    return POLICIES[shift:] + POLICIES[:shift]


def choose(policy, damaged, initial, gate, features, decide):
    """The only response argument is the fresh initial response of this policy."""
    need(policy in POLICIES, "known online policy")
    tokens = initial["output_token_count"]
    need(type(tokens) is int and 0 <= tokens <= 64, "initial token bound")
    if policy == PRIMARY:
        feature = features(damaged, initial)
        decision = decide(feature, tokens, gate["heads"], "ndu", 1/256, budget=128)
        return {"features": feature, **decision}
    action = "refine" if policy == POLICIES[2] else "initial"
    return {"features": None, "action": action, "refinement_admissible": tokens + 64 <= 128,
            "reserved_output_tokens": 64 if action == "refine" else 0,
            "fixed_baseline": True}


def prompt(damaged, previous=None):
    text = ("Restore a short English kitchen-action caption. Each underscore is exactly one missing character. "
            "Preserve every visible character, every space, and the exact character count. "
            "Return only the completed caption, with no explanation or quotation marks.\nDamaged caption: " + damaged)
    if previous is not None:
        text += "\nPrevious attempt: " + previous + "\nRepair that attempt using the visible characters and ordinary kitchen language."
    return text
