"""Strict semantic projection of an already sealed observable teacher trace."""
import hashlib
import json

TRACE_SHA256 = "af2798355fc2e2181d02d2b830fbca0d1249db10abafbd07cc69e06540435cde"
TRACE_FREEZE = "e2dae56d855e27c1d5496f5d147f0b135dfcc5d1841953307295c62011e0c6af"
ACTOR = "/root/editing_theory"
SYSTEM = "Choose the next tool action from A, B, C, D, E, F. Follow the provided task and action contract. Respond with one action letter."


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def semantic_prompt(observation):
    common = {"task", "source", "action_contract", "permission", "stage"}
    optional = {"snapshot", "validation", "resource_after_commit"}
    if not common <= set(observation) or set(observation) - common - optional:
        raise ValueError("nonsemantic or unknown observation field")
    if observation["source"] not in ("quota_adjustment", "bounded_transfer"):
        raise ValueError("unknown source")
    if observation["permission"] not in ("pending", "granted", "denied"):
        raise ValueError("invalid permission observation")
    if observation["stage"] not in ("start", "snapshot_ready", "validated", "committed"):
        raise ValueError("terminal/future state cannot be an action input")
    for name in ("task", "action_contract"):
        if type(observation[name]) is not str:
            raise ValueError("invalid semantic text")
    numeric = ({"quantity", "delta", "minimum", "maximum"} if observation["source"] == "quota_adjustment"
               else {"source_units", "destination_units", "amount", "destination_capacity"})
    for name in ("snapshot", "resource_after_commit"):
        if name in observation:
            if set(observation[name]) != numeric or any(type(v) is not int for v in observation[name].values()):
                raise ValueError("nonsemantic numeric resource field")
    if "validation" in observation:
        keys = {"valid", "requested_quantity"} if observation["source"] == "quota_adjustment" else {"valid", "requested_source_units", "requested_destination_units"}
        validation = observation["validation"]
        if set(validation) != keys or type(validation["valid"]) is not bool:
            raise ValueError("invalid validation observation")
        if any(type(v) is not int for k, v in validation.items() if k != "valid"):
            raise ValueError("invalid numeric validation field")
    return canonical(observation)


def load_trace(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != TRACE_SHA256:
        raise ValueError("unrecognized sealed trace")
    trace = json.loads(raw)
    result = trace["result"]
    if result["source_freeze_sha256"] != TRACE_FREEZE or not result["passed"] or result["episodes"] != 8 or result["actual_actions"] != 30 or result["fresh_samples"] != 0:
        raise ValueError("trace collection qualification missing")
    if len(trace["actions"]) != 30 or trace["rejections"]:
        raise ValueError("missing or rejected action")
    previous, steps, rows = {}, {}, []
    for record in trace["actions"]:
        body = {k: v for k, v in record.items() if k != "record_sha256"}
        if digest(body) != record["record_sha256"]:
            raise ValueError("action record hash mismatch")
        decision, before = record["decision"], record["before"]
        ref = decision["episode_ref"]
        if decision["actor"] != ACTOR or digest({k: v for k, v in decision.items() if k != "action_id"}) != decision["action_id"]:
            raise ValueError("unbound actor/decision")
        if decision["step"] != steps.get(ref, 0) or decision["previous_record_sha256"] != previous.get(ref, "0" * 64):
            raise ValueError("missing or reordered episode step")
        for name in ("episode_ref", "step", "observation_sha256", "previous_record_sha256"):
            if before[name] != decision[name]:
                raise ValueError("decision does not bind its observed state")
        if digest(before["observation"]) != before["observation_sha256"]:
            raise ValueError("semantic observation hash mismatch")
        if type(decision["action"]) is not str or len(decision["action"]) != 1 or decision["action"] not in "ABCDEF":
            raise ValueError("invalid actual teacher action")
        user = semantic_prompt(before["observation"])
        rows.append({"event_id": record["record_sha256"], "episode_ref": ref, "step": decision["step"],
                     "source": before["observation"]["source"], "observation": before["observation"],
                     "user": user, "action": "ABCDEF".index(decision["action"]),
                     "semantic_input_sha256": hashlib.sha256(user.encode()).hexdigest()})
        previous[ref] = record["record_sha256"]
        steps[ref] = steps.get(ref, 0) + 1
    if len(steps) != 8 or sum(steps.values()) != 30:
        raise ValueError("episode/step accounting mismatch")
    return rows
