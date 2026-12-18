"""Independent byte framing for the six fixed real-Rust owner observations.
No Rust/libm point recomputation, ledger authentication, or authority adoption.
"""
import hashlib
import json
from fractions import Fraction

OWNER = "owner-terminal.observed-unit-value.empirical-count-ce.v1"
POINT = "empirical-count-law.fixed-eta-entropic.f64-point.v1"
ETAS = ("3f50000000000000", "3fe6666666666666", "4030000000000000")
SCALE = 1 << 32
STATE = "constant-profile-state"
BOUNDARY = "owner-terminal-boundary-v1"
TARGET = "owner-terminal-observed-ce-target-v1"
FIXTURE = {"nr-low": ("read", -SCALE), "nr-high-a": ("read", SCALE),
           "nr-high-b": ("read", SCALE), "ns-a": ("abstain", 0),
           "ns-b": ("abstain", 0)}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def keys(value, names):
    need(type(value) is dict and set(value) == set(names.split()), "exact object keys")


def integer(value, lo, hi):
    need(type(value) is int and lo <= value <= hi, "bounded integer")
    return value


def u(value, width):
    return integer(value, 0, (1 << (8 * width)) - 1).to_bytes(width, "big")


def hx(value, size=None, cap=65536):
    need(type(value) is str and 0 < len(value) <= 2 * cap and len(value) % 2 == 0
         and all(c in "0123456789abcdef" for c in value), "canonical lowercase hex")
    need(size is None or len(value) == 2 * size, "hex word size")
    return bytes.fromhex(value)


def dg(value):
    raw = hx(value, 32)
    need(raw != bytes(32), "nonzero identity")
    return raw


def sid(value):
    raw = hx(value, cap=256)
    text = raw.decode("utf-8")
    need(text and not any(ord(c) < 32 for c in text), "bounded UTF-8 ID")
    return text


def push(value):
    raw = sid(value).encode("utf-8")
    return u(len(raw), 4) + raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def same_hash(raw, claimed, label):
    dg(claimed)
    need(sha(raw) == claimed, label)
    return bytes.fromhex(claimed)


def word(value):
    bits = int.from_bytes(hx(value, 8), "big")
    exponent, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    need(exponent != 2047, "finite F64 word")
    if exponent:
        mantissa |= 1 << 52
        power = exponent - 1023 - 52
    else:
        power = -1074
    result = Fraction(mantissa << power) if power >= 0 else Fraction(mantissa, 1 << -power)
    return -result if bits >> 63 else result


def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, "duplicate JSON key")
        result[k] = v
    return result


def reject_number(_):
    raise ValueError("unexpected floating JSON token")


def small_int(token):
    need(len(token) <= 20, "integer token limit")
    return int(token)


def parse(raw, integers_only=True):
    return json.loads(raw, object_pairs_hook=unique, parse_int=small_int,
                      parse_float=reject_number if integers_only else float,
                      parse_constant=reject_number)


def pair_bytes(pairs, expected_size):
    need(type(pairs) is list and len(pairs) == expected_size, "pair count")
    result = b"hepta.owner-terminal-joint.original-pairs.v1" + u(len(pairs), 8)
    ordered, events = [], []
    for p in pairs:
        keys(p, "episode_id_hex decision_record_id_hex decision_event_digest outcome_record_id_hex outcome_event_digest")
        outcome = sid(p["outcome_record_id_hex"])
        prefix = outcome.removesuffix(".outcome-record")
        need(prefix in FIXTURE and outcome == prefix + ".outcome-record", "fixture outcome")
        need(sid(p["episode_id_hex"]) == prefix + ".episode"
             and sid(p["decision_record_id_hex"]) == prefix + ".decision", "original pair IDs")
        ordered.append(outcome)
        result += b"".join(push(p[k]) for k in ("episode_id_hex", "decision_record_id_hex", "outcome_record_id_hex"))
        for k in ("decision_event_digest", "outcome_event_digest"):
            result += dg(p[k])
            events.append(p[k])
    need(ordered == sorted(set(ordered)) and len(set(events)) == 2 * len(pairs), "canonical unique pairs")
    return result


def joint_bytes(source, pairs):
    keys(source, "model_id_hex dataset_digest model_digest state_id_hex action_id_hex sample_count estimate_digest synthetic authority_grants_any atoms")
    action = sid(source["action_id_hex"])
    expected = {k + ".outcome-record": r for k, (a, r) in FIXTURE.items() if a == action}
    need(action in ("read", "abstain") and source["synthetic"] is True
         and source["authority_grants_any"] is False, "fixed source scope")
    need(source["sample_count"] == len(expected) and type(source["sample_count"]) is int, "source sample count")
    need(sid(source["state_id_hex"]) == STATE and sid(source["model_id_hex"]) == "observed-terminal-model", "model/state ID")
    atoms = source["atoms"]
    need(type(atoms) is list and len(atoms) == (2 if action == "read" else 1), "fixture atom count")
    count = source["sample_count"]
    frame = b"hepta.bellman-operator.joint-estimate.v1" + push(source["state_id_hex"]) + push(source["action_id_hex"]) + u(count, 4) + u(len(atoms), 4)
    ordering, membership, counts, probabilities = [], {}, [], []
    pair_map = {sid(p["outcome_record_id_hex"]): p["outcome_event_digest"] for p in pairs}
    for atom in atoms:
        keys(atom, "next_state_id_hex reward_q32_raw count probability_q32_raw sources")
        need(sid(atom["next_state_id_hex"]) == BOUNDARY, "terminal atom boundary")
        reward = integer(atom["reward_q32_raw"], -SCALE, SCALE)
        n = integer(atom["count"], 1, count)
        prob = integer(atom["probability_q32_raw"], 0, SCALE)
        need(type(atom["sources"]) is list and len(atom["sources"]) == n, "atom source count")
        ordering.append((BOUNDARY, reward)); counts.append(n); probabilities.append(prob)
        frame += push(atom["next_state_id_hex"]) + reward.to_bytes(8, "big", signed=True) + u(n, 4) + u(prob, 8)
        names = []
        for row in atom["sources"]:
            keys(row, "sample_id_hex evidence_digest")
            name = sid(row["sample_id_hex"])
            need(name in expected and name not in membership and expected[name] == reward, "fixture joint pairing")
            need(row["evidence_digest"] == pair_map[name], "paired outcome evidence")
            membership[name] = reward; names.append(name)
            frame += push(row["sample_id_hex"]) + dg(row["evidence_digest"])
        need(names == sorted(names), "canonical atom sources")
    need(ordering == sorted(set(ordering)) and membership == expected and sum(counts) == count, "complete joint atoms")
    base = [n * SCALE // count for n in counts]
    rank = sorted(range(len(counts)), key=lambda i: (-(counts[i] * SCALE % count), i))
    for i in rank[:SCALE - sum(base)]:
        base[i] += 1
    need(probabilities == base and sum(base) == SCALE, "largest remainder Q32")
    same_hash(frame, source["estimate_digest"], "joint estimate digest")
    return action


def check_case(row):
    keys(row, "schema fixture_only input_json_hex input_sha256 observation_digest owner_scheme owner_binding_digest owner_output_digest evaluated_at terminal_boundary_id_hex owner_declaration all_source_pairs source_pairs estimate source")
    need(row["schema"] == "owner-terminal-rust-numeric-observation-v1" and row["fixture_only"] is True
         and row["owner_scheme"] == OWNER, "owner observation scope")
    d, e, s = row["owner_declaration"], row["estimate"], row["source"]
    keys(d, "artifact_id_hex producer_id_hex generation objective_digest dataset_digest sensor_core_digest training_profile_digest minimum_samples_per_cell frozen_at fitted_at state_id_hex terminal_boundary_id_hex")
    keys(e, "scheme target_id_hex target_digest contract_digest eta_f64_bits value_f64_bits tilted_weights_f64_bits weight_sum_f64_bits output_digest numerical_error_bound population_error_bound authority_grants_any")
    need(e["scheme"] == POINT and e["numerical_error_bound"] is None
         and e["population_error_bound"] is None and e["authority_grants_any"] is False, "point scope and None/DENY")
    eta = e["eta_f64_bits"]
    need(eta in ETAS and sid(e["target_id_hex"]) == TARGET, "fixed eta/target")
    for name, value in (("artifact_id_hex", "observed-terminal-model"), ("producer_id_hex", "owner-test-producer"),
                        ("state_id_hex", STATE), ("terminal_boundary_id_hex", BOUNDARY)):
        need(sid(d[name]) == value, "fixed owner profile ID")
    for name, value in (("generation", 1), ("minimum_samples_per_cell", 2), ("frozen_at", 50), ("fitted_at", 50)):
        need(type(d[name]) is int and d[name] == value, "fixed owner profile integer")
    need(type(row["evaluated_at"]) is int and row["evaluated_at"] == 50
         and row["terminal_boundary_id_hex"] == d["terminal_boundary_id_hex"], "evaluation time/boundary")
    need(d["objective_digest"] == sha(b"objective") and d["sensor_core_digest"] == sha(b"run-snapshot"), "fixture profile digests")
    profile = b"hepta.terminal-cell.profile.v1\0" + dg(d["sensor_core_digest"]) + hashlib.sha256(b"reward-units").digest() + u(2, 8)
    for name in (STATE, "abstain", "read"):
        raw = name.encode(); profile += u(len(raw), 8) + raw
    same_hash(profile, d["training_profile_digest"], "training profile digest")
    all_pairs = row["all_source_pairs"]
    pairs_hash = hashlib.sha256(pair_bytes(all_pairs, 5)).digest()
    action = joint_bytes(s, all_pairs)
    need(s["model_id_hex"] == d["artifact_id_hex"] and s["dataset_digest"] == d["dataset_digest"], "owner model declaration")
    selected = [p for p in all_pairs if FIXTURE[sid(p["outcome_record_id_hex"]).removesuffix(".outcome-record")][0] == action]
    need(row["source_pairs"] == selected, "exact selected original pairs")
    selected_hash = hashlib.sha256(pair_bytes(selected, s["sample_count"])).digest()
    contract = OWNER.encode() + b"".join(dg(d[k]) for k in ("objective_digest", "dataset_digest", "sensor_core_digest", "training_profile_digest")) + push(d["state_id_hex"]) + push(d["terminal_boundary_id_hex"])
    cd = same_hash(contract, e["contract_digest"], "owner contract digest")
    target = b"hepta.bellman-operator.frozen-joint-entropic-target.v1" + push(e["target_id_hex"]) + cd + hx(eta, 8) + u(1, 8) + push(d["terminal_boundary_id_hex"]) + bytes(8)
    same_hash(target, e["target_digest"], "frozen target digest")
    binding = b"hepta.owner-terminal-joint.binding.v1" + cd + pairs_hash + push(d["artifact_id_hex"]) + push(d["producer_id_hex"])
    binding += b"".join(u(d[k], 8) for k in ("generation", "minimum_samples_per_cell", "frozen_at", "fitted_at")) + hx(eta, 8)
    bd = same_hash(binding, row["owner_binding_digest"], "owner binding digest")
    weights = e["tilted_weights_f64_bits"]
    need(type(weights) is list and len(weights) == len(s["atoms"]), "weight count")
    need(all(0 < word(w) <= 1 for w in weights) and word(e["weight_sum_f64_bits"]) > 0, "finite positive point weights")
    word(e["value_f64_bits"])
    output = POINT.encode() + b"".join(push(v) for v in (s["model_id_hex"], s["state_id_hex"], s["action_id_hex"], e["target_id_hex"]))
    output += b"".join(dg(v) for v in (s["dataset_digest"], s["model_digest"], s["estimate_digest"], e["target_digest"], e["contract_digest"])) + u(s["sample_count"], 4)
    output += hx(eta, 8) + hx(e["value_f64_bits"], 8) + hx(e["weight_sum_f64_bits"], 8) + u(len(weights), 8) + b"".join(hx(w, 8) for w in weights)
    od = same_hash(output, e["output_digest"], "actual point output digest")
    owner_output = b"hepta.owner-terminal-joint.estimate.v1" + bd + od + selected_hash + u(row["evaluated_at"], 8)
    owner_digest = same_hash(owner_output, row["owner_output_digest"], "owner output digest")
    raw = hx(row["input_json_hex"])
    payload = {"eta_f64_bits": eta, "point_f64_bits": e["value_f64_bits"], "atoms": [
        {"count": a["count"], "reward_q32_raw": a["reward_q32_raw"], "continuation_f64_bits": "0000000000000000"} for a in s["atoms"]]}
    need(raw == json.dumps(payload, separators=(",", ":")).encode(), "same canonical numeric input bytes")
    input_digest = same_hash(raw, row["input_sha256"], "numeric input SHA256")
    same_hash(b"hepta.owner-terminal-joint.numeric-observation.v1" + owner_digest + input_digest, row["observation_digest"], "observation digest")
    return (eta, action), raw


def check_model(rows):
    need(len(rows) == 6, "exact six case set")
    first = rows[0]
    sources = {}
    for row in rows:
        need(row["owner_declaration"] == first["owner_declaration"]
             and row["all_source_pairs"] == first["all_source_pairs"], "same frozen owner dataset")
        source = row["source"]; key = (sid(source["state_id_hex"]), sid(source["action_id_hex"]))
        need(key not in sources or sources[key] == source, "same action source across eta")
        sources[key] = source
    need(set(sources) == {(STATE, "read"), (STATE, "abstain")}, "complete two-action model")
    frame = b"hepta.bellman-operator.joint-world-model.v1" + push(first["source"]["model_id_hex"]) + dg(first["source"]["dataset_digest"]) + u(2, 4)
    frame += b"".join(dg(sources[k]["estimate_digest"]) for k in sorted(sources))
    for row in rows:
        same_hash(frame, row["source"]["model_digest"], "whole model digest")
    return sha(frame)
