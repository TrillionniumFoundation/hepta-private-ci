"""One fixed, exposure-aware diagnostic over saved calibration and test packets.

No encoder, tokenizer, fit, new teacher or policy selection. Original rollout and
comparison functions perform the fixed Q24/Q32 actor and the same f=0 utility.
Original paid fees remain in each trace; physical saved-data work is counted apart.
"""
from english_pair_math import (ACTIONS, Q24, Q32, canonical, invariant, legal,
                               need, pin, r, sub)
from english_pair_reference import rollout, compare
from diagnostic_fit_admission import (FIT_NAMES, admit_artifacts, admit_manifest, decode)

INITIAL_RECORDS = (
    "CALIBRATION_ACQUISITION.json", "CAL_OUTPUTS.json", "TEST_OUTPUTS.json", "CAL_TASK_SCORES.json",
    "PREFERENCE_Q32.json", "TASK_HEAD_left.json", "TASK_HEAD_right.json", "TRAINED_BUNDLE.json",
    "DATA_MANIFEST.json", "CRITIC_Q24.json", "TRAIN_CRITIC.json")
LATE_RECORDS = ("CAL_COMPARISON.json", "TEST_COMPARISON.json",
                "calibration.outcomes.jsonl", "test.outcomes.jsonl")
OWNER_NAMES = ("calibration.owner_inputs.jsonl", "test.owner_inputs.jsonl")
PACKETS = tuple("ENCODE_" + str(i).zfill(4) + "_PACKET.json" for i in range(256, 640))
NAMES = INITIAL_RECORDS + LATE_RECORDS + OWNER_NAMES + PACKETS


def forbidden_encode(*args, **kwargs):
    raise RuntimeError("diagnostic encoder boundary must never be called")


def stripped_baseline(value):
    """Only physical/cache representation changes; every semantic field stays."""
    out = decode(canonical(value))
    out.pop("mode")
    for event in out["events"]:
        if event["kind"] == "encode":
            event["physical"] = False
    return out


def check_head(typed, identity, side):
    need(type(typed) is dict and set(typed) == {"schema", "cell_id", *identity,
         "modality", "attention", "query_q24", "key_q24", "value_q24", "local_q24", "bias_q24"}
         and typed["schema"] == "hepta.sequence-reader.head.v1"
         and typed["cell_id"] == "english-" + side + "-task"
         and all(typed[k] == value for k, value in identity.items())
         and typed["modality"] == "text" and typed["attention"] == "causal"
         and typed["query_q24"] == typed["key_q24"] == [0] * 384
         and typed["value_q24"] == typed["local_q24"]
         and len(typed["value_q24"]) == 384
         and all(type(x) is int and abs(x) <= Q24 for x in typed["value_q24"])
         and sum(map(abs, typed["value_q24"])) <= 3 * Q24
         and type(typed["bias_q24"]) is int and abs(typed["bias_q24"]) <= Q24 // 8,
         "unchanged full384 typed task head:" + side)


def check_old_runs(rows, old, split):
    need(old["complete"] is True and old["labels_opened"] is False
         and set(old["runs"]) == {"baseline", "learned", "P0"}, "original full unlabeled output table")
    for policy in ("baseline", "learned", "P0"):
        events = old["runs"][policy]
        need(len(events) == 32, "original fixed32 rows, no dropping")
        for row, event in zip(rows, events):
            need(event["episode_id"] == row["episode_id"] and event["split"] == split
                 and event["policy"] == policy and event["complete"] is True
                 and event["original_native_Emit_executed"] is False,
                 "original complete matched policy row")
            invariant(event["budget"])
            need(all(v == 0 for v in event["budget"]["held"].values()), "original no held terminal work")
            if policy == "baseline":
                need(event["history"] == [0, 1] and event["decisions"] == 0
                     and event["P_q32"] == [0, 0] and event["paid_mask"] == [1, 1]
                     and event["abstained"] is False and len(event["events"]) == 6
                     and event["budget"]["used"] == {"encoder": 4, "task_reader": 2,
                         "critic_reader": 0, "control": 0, "preference": 0},
                     "same cheap original fixed-LR baseline")
            else:
                critics = [x for x in event["events"] if x["kind"] == "critic"]
                need(event["history"] == [] and event["decisions"] == 1
                     and event["P_q32"] == [0, 0] and event["paid_mask"] == [0, 0]
                     and event["outputs"] == [None, None] and event["abstained"] is True
                     and len(event["events"]) == 3 and len(critics) == 1
                     and critics[0]["returned"] is True and critics[0]["q32_scores"] == [4 * Q32] * 4
                     and critics[0]["ties"] == [0, 1, 2, 3] and critics[0]["selected"] == "Abstain"
                     and critics[0]["disposition"] == "reference_tie_abstain",
                     "retain the actual old all-upper-bound root abstention, not predicted new behavior")


def packet_cache(rows, records, packets, receipts, state):
    cache = {split: {row["episode_id"]: [[None, None], [None, None]] for row in items}
             for split, items in rows.items()}
    evidence = records["CALIBRATION_ACQUISITION.json"]
    need(evidence["complete"] is True and evidence["rows"] == 32 and evidence["forwards"] == 128
         and evidence["source_labels_opened"] is False and len(evidence["packets"]) == 128,
         "original complete saved calibration acquisition")
    def bind(name, row, side, level, split, duplicate=False):
        value = packets[name]
        feature = value["feature_q24"]
        text = row["sides"][side]["full" if level else "prefix"]
        need(value["schema"] == "hepta.minilm-text.packet.v1"
             and value["raw_input_sha256"] == pin(text.encode("utf-8"))["sha256"]
             and type(feature) is list and len(feature) == 384
             and all(type(x) is int and abs(x) <= Q24 for x in feature)
             and type(value["embedding_f64_be"]) is list and len(value["embedding_f64_be"]) == 384
             and all(type(x) is str and len(x) == 16
                     and set(x) <= set("0123456789abcdef") for x in value["embedding_f64_be"])
             and value["work"] == {"native_batch": 1, "tokenizer_attempts": 1, "tokenizer_returns": 1,
                 "forward_attempts": 1, "forward_returns": 1, "pooled_returns": 1, "quantized_words": 384},
             "whole saved single-forward384 packet, not a new forward:" + name)
        slot = cache[split][row["episode_id"]][side]
        if duplicate:
            prior = slot[level]
            need(prior is not None and feature == prior["feature_q24"]
                 and value["embedding_f64_be"] == packets[prior["packet_pin"]["name"]]["embedding_f64_be"],
                 "actual saved test duplicate word equality")
            state["saved_duplicate_word_pairs"] += 384
        else:
            need(slot[level] is None, "unique saved feature slot")
            slot[level] = {"feature_q24": feature, "packet_pin": receipts(name)}
        state["saved_packet_validations"] += 1
    for i, item in enumerate(evidence["packets"]):
        row, side, level = rows["calibration"][i // 4], (i % 4) // 2, i % 2
        name = PACKETS[i]
        need(item == {"episode_id": row["episode_id"], "side": side, "level": level,
                      "packet_pin": receipts(name)}, "original calibration side/level order")
        bind(name, row, side, level, "calibration")
    original = records["TEST_OUTPUTS.json"]["runs"]
    for i, row in enumerate(rows["test"]):
        events = [x for x in original["baseline"][i]["events"] if x["kind"] == "encode"]
        need(len(events) == 4, "all four original baseline test packets")
        for j, (side, level) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            name = "ENCODE_" + str(384 + 4 * i + j).zfill(4) + "_PACKET.json"
            need(events[j] == {"kind": "encode", "side": side, "level": level,
                 "physical": True, "returned": True, "packet_pin": receipts(name)},
                 "exact original live test packet identity")
            bind(name, row, side, level, "test")
        for policy, first in (("learned", 512), ("P0", 576)):
