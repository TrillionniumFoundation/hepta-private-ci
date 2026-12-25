"""Select recorded prefixes without reading reference answers or future quality."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
COSTS = ("input_token_count", "output_token_count", "generation_call_wall_seconds",
         "cuda_event_span_milliseconds")
POLICIES = ("initial", "refine", "constraint_gate", "constraint_or_unknown_gate",
            "constraint_or_unknown_token96")
INPUT_SHA = "bb9ac5b77b0e2cca3f358ea771b6ee921c23bf7d821b93c03cf419e13c8edfd3"
MODEL_REVISION = "c1899de289a04d12100db370d81485cdf75e47ca"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    raw = Path(path).read_bytes()
    return json.loads(raw), {"path": str(Path(path).resolve()), "bytes": len(raw), "sha256": sha(raw)}


def write(path, value):
    path = Path(path)
    temporary = path.with_name(path.name+".partial")
    with temporary.open("w") as handle:
        handle.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def observe(raw, damaged):
    candidate = raw.strip()
    if len(candidate) >= 2 and candidate[0] == candidate[-1] and candidate[0] in ("'", '"'):
        candidate = candidate[1:-1]
    fitted = (candidate+"_"*len(damaged))[:len(damaged)]
    known = {i for i, char in enumerate(damaged) if i % 2 == 0 or char.isspace()}
    projected = "".join(damaged[i] if i in known else (char if ord(char) < 128 else "_")
                        for i, char in enumerate(fitted))
    observable = {"input_length": len(damaged), "candidate_length": len(candidate),
                  "known_count": len(known), "known_violations": sum(fitted[i] != damaged[i] for i in known),
                  "ascii_valid": candidate.isascii()}
    unresolved = any(fitted[i] == "_" for i in range(len(damaged)) if i not in known)
    return candidate, projected, observable, unresolved


def prompt(damaged, previous=None):
    value = ("Restore a short English kitchen-action caption. Each underscore is exactly one missing character. "
             "Preserve every visible character, every space, and the exact character count. "
             "Return only the completed caption, with no explanation or quotation marks.\nDamaged caption: "+damaged)
    if previous is not None:
        value += "\nPrevious attempt: "+previous+"\nRepair that attempt using the visible characters and ordinary kitchen language."
    return value


def select_action(policy, initial, damaged):
    """The function has no target, refinement response or refinement cost argument."""
    _, _, observable, unresolved = observe(initial["raw_text"], damaged)
    invalid = (not observable["ascii_valid"] or observable["candidate_length"] != len(damaged)
               or observable["known_violations"] != 0)
    if policy == "initial":
        refine = False
    elif policy == "refine":
        refine = True
    elif policy == "constraint_gate":
        refine = invalid
    elif policy == "constraint_or_unknown_gate":
        refine = invalid or unresolved
    elif policy == "constraint_or_unknown_token96":
        refine = (invalid or unresolved) and initial["output_token_count"]+64 <= 96
    else:
        raise ValueError("unknown frozen policy")
    return "refine" if refine else "initial"


def ledger(rows):
    return {"call_count": len(rows), **{key: sum(row[key] for row in rows) for key in COSTS}}


def admit(inputs, outputs, runtime, fixed, outputs_sha):
    need(runtime.get("passed") is True and outputs.get("complete") is True, "incomplete or failed runtime")
    need(fixed.get("outputs_fixed") is True and fixed.get("model_calls") == 32, "outputs not fixed")
    need(fixed.get("outputs_sha256") == outputs_sha, "output identity mismatch")
    need(fixed.get("source_sha256") == runtime.get("source_sha256"), "source identity mismatch")
    need(runtime.get("target_bytes_received") == 0 and runtime.get("model_training_calls") == 0, "target or training contamination")
    need(outputs.get("target_content_received") is False and fixed.get("target_content_received") is False, "target receipt declaration")
    need(inputs.get("target_content_included") is False and inputs.get("both_splits_previously_studied") is True, "input scope")
    need(type(runtime.get("wall_seconds")) in (float, int) and math.isfinite(runtime["wall_seconds"])
         and runtime["wall_seconds"] >= 0, "run wall time")
    plan = runtime["plan"]
    need(plan["model"]["id"] == "Qwen/Qwen3-0.6B" and plan["model"]["revision"] == MODEL_REVISION, "model identity")
    need(plan["model"]["training"] is False and plan["model"]["trust_remote_code"] is False, "model execution mode")
    generation = plan["generation"]
    expected = {"calls_per_packet": 2, "do_sample": True, "enable_thinking": False,
                "initial_seed_base": 2026121900, "refinement_seed_base": 2026122000,
                "max_new_tokens": 64, "maximum_calls": 32, "temperature": 0.7, "top_k": 20, "top_p": 0.8}
    need(generation == expected, "generation protocol changed")
    packets = {p["packet_index"]: p for p in inputs["packets"]}
    need(len(inputs["packets"]) == 16 and set(packets) == set(range(16)), "packet identity coverage")
    records = outputs["records"]
    need(len(records) == 32, "record count")
    indexed = {}
    for row in records:
        key = row["packet_index"], row["action"]
        need(key not in indexed and key[0] in packets and key[1] in ("initial", "refine"), "duplicate or unknown call")
        packet = packets[key[0]]
        damaged = packet["damaged_text"]
        need(damaged.isascii() and sha(damaged.encode()) == packet["input_sha256"]
             and len(damaged.encode()) == packet["input_bytes"], "damaged input identity")
        raw = row["raw_text"]
        need(sha(raw.encode("utf-8")) == row["raw_text_sha256"], "response identity")
        cleaned, projected, observable, _ = observe(raw, damaged)
        need((row["cleaned"], row["known_projected"], row["observable"]) == (cleaned, projected, observable), "observable recomputation")
        need(type(row["input_token_count"]) is int and 0 < row["input_token_count"] <= 1024, "input token count")
        need(type(row["output_token_count"]) is int and 0 <= row["output_token_count"] <= 64, "output token bound")
        need(len(row["output_token_ids"]) == row["output_token_count"]
             and all(type(token) is int and token >= 0 for token in row["output_token_ids"]), "output token identity")
        for field in COSTS[2:]:
            need(type(row[field]) in (int, float) and math.isfinite(row[field]) and row[field] >= 0, "invalid measured cost")
        need(row["seed"] == generation["initial_seed_base" if key[1] == "initial" else "refinement_seed_base"]+key[0], "call seed")
        need(row["effective_eos_token_ids"] == [151643, 151645], "EOS configuration")
        need(row["eos_observed"] == bool(row["output_token_ids"] and row["output_token_ids"][-1] in row["effective_eos_token_ids"]), "EOS observation")
        indexed[key] = row
    need(set(indexed) == {(i, a) for i in packets for a in ("initial", "refine")}, "missing call branch")
    for i, packet in packets.items():
        need(indexed[i, "initial"]["prompt"] == prompt(packet["damaged_text"]), "initial prompt identity")
        need(indexed[i, "refine"]["prompt"] == prompt(packet["damaged_text"], indexed[i, "initial"]["cleaned"]), "unobserved refinement conditioning")
    attempts = runtime["generation_attempts"]
    need(len(attempts) == 32 and len({(a["packet_index"], a["action"]) for a in attempts}) == 32, "durable attempt coverage")
    for attempt in attempts:
        key = attempt["packet_index"], attempt["action"]
        need(key in indexed and attempt["seed"] == indexed[key]["seed"], "durable attempt identity")
        need(all(attempt.get(k) is True for k in ("dispatch_intent_recorded", "synchronized_completed", "output_retained")), "unknown physical effect")
    need(all(runtime.get(k) == 32 for k in ("dispatch_intents", "synchronized_completed_calls", "output_retained_calls"))
         and runtime.get("uncertain_physical_call_count") == 0, "durable completion counts")
    return packets, indexed


def build(inputs, outputs, runtime, fixed, outputs_sha):
    packets, indexed = admit(inputs, outputs, runtime, fixed, outputs_sha)
    policies = {}
    for policy in POLICIES:
        for variant in ("cleaned", "known_projected"):
            rows = []
            for i, packet in sorted(packets.items()):
                initial = indexed[i, "initial"]
                action = select_action(policy, initial, packet["damaged_text"])
                selected = indexed[i, action]
                prefix = [initial]+([selected] if action == "refine" else [])
                text = selected[variant]
                rows.append({"packet_index": i, "development_split": packet["development_split"],
                             "damaged_text": packet["damaged_text"], "selected_action": action,
                             "selected_text": text, "selected_text_sha256": sha(text.encode()),
                             "prefix_actions": [r["action"] for r in prefix], "trace_cost": ledger(prefix)})
            policies[policy+"/"+variant] = rows
    policies["input_copy"] = [{"packet_index": i, "development_split": p["development_split"],
                              "damaged_text": p["damaged_text"], "selected_action": "copy",
                              "selected_text": p["damaged_text"], "selected_text_sha256": p["input_sha256"],
                              "prefix_actions": [], "trace_cost": ledger([])} for i, p in sorted(packets.items())]
    return {"schema": "hepta.ndu.frozen-prefix-decisions.v1", "development_only": True,
            "reference_targets_read": False, "policies": policies,
            "actual_batch": {"all_recorded_call_cost": ledger(outputs["records"]),
                             "run_wall_seconds": runtime["wall_seconds"],
                             "uncertain_physical_call_count": runtime["uncertain_physical_call_count"],
                             "runtime_passed": runtime["passed"]},
            "trace_cost_is_actual_online_policy_execution": False,
            "policy_overhead_not_measured": True}


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "outputs", "runtime", "fixed", "out"):
        parser.add_argument("--"+name, type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    values, identities = {}, {}
    for name in ("inputs", "outputs", "runtime", "fixed"):
        values[name], identities[name] = read(getattr(args, name))
    try:
        need(identities["inputs"]["sha256"] == INPUT_SHA, "unexpected frozen development inputs")
        result = build(**values, outputs_sha=identities["outputs"]["sha256"])
        result["input_artifacts"] = identities
        result["spec_sha256"] = sha((HERE/"SPEC.json").read_bytes())
        result["selector_source_sha256"] = sha(Path(__file__).read_bytes())
        write(args.out/"DECISIONS.json", result)
        write(args.out/"DECISIONS_FIXED_BEFORE_SCORING.json", {"decisions_sha256": sha((args.out/"DECISIONS.json").read_bytes()),
              "reference_targets_read": False, "policy_count": len(result["policies"]), "packet_count": 16})
    except Exception as error:
        runtime = values["runtime"]
        write(args.out/"ADMISSION_REJECTION.json", {"error": str(error), "type": type(error).__name__, "input_artifacts": identities,
              "runtime_reported_passed": runtime.get("passed"), "runtime_reported_wall_seconds": runtime.get("wall_seconds"),
              "runtime_reported_dispatch_intents": runtime.get("dispatch_intents"),
              "runtime_reported_uncertain_physical_call_count": runtime.get("uncertain_physical_call_count"),
              "failed_physical_cost_assumed_zero": False, "scientific_policy_summary_produced": False})
        raise


if __name__ == "__main__":
    main()
