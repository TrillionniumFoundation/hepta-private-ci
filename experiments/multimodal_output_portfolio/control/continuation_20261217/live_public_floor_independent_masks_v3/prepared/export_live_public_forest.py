"""Lossless export of one explicit independent-mask tree, without model execution.
The complete-byte oracle relaxes the NN's compressed-feedback information.
"""
import hashlib
import json
import math
import struct
from fractions import Fraction as F

MAX_FOREST = 4 * 1024**2
MAX_WITNESS = 2 * 1024**2
PAYLOAD_BYTES = (63, 3172, 32044, 12616)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")


def pair(value):
    need(type(value) is F and 0 <= value <= 1, "quality is an exact unit rational")
    return [str(value.numerator), str(value.denominator)]


def digest_key(key):
    h = hashlib.sha256()
    for part in key:
        word = bytes([part]) if type(part) is int else part
        need(type(word) is bytes, "original public key bytes")
        h.update(len(word).to_bytes(8, "big"))
        h.update(word)
    return h.hexdigest()


def words(raw, count):
    need(type(raw) is bytes and len(raw) == 4*count, "complete F32 words")
    values = struct.unpack("<" + str(count) + "f", raw)
    need(all(math.isfinite(v) for v in values), "finite F32 words")
    return values


def hex_word(value, count):
    need(type(value) is str and len(value) == 8*count, "complete F32 hex type")
    raw = bytes.fromhex(value)
    need(raw.hex() == value, "canonical F32 hex")
    words(raw, count)
    return raw


def menu(requested, complete):
    return tuple(m for m in range(4) if requested[m]) + (
        (4,) if all(not requested[m] or complete[m] for m in range(4)) else ())


def export_live(tree, binding, floors):
    """No hash-to-bytes recovery: requires the evaluated in-memory build_tree result."""
    need(type(tree) is dict and set(tree) == {
        "root_key", "root_legal_actions", "requested_modalities",
        "payloads", "nodes", "leaves", "branches", "input_available_modalities",
        "public_root_layout"}, "full independent-mask live-tree fields required")
    need(type(binding) is dict and set(binding) == {
        "kind", "query_sha256", "generator_sha256", "objective_sha256",
        "history_contract_sha256"}, "exact external binding fields")
    need(binding["kind"] == "fixed_generator_trace", "fixed generator declaration")
    for name, value in binding.items():
        if name != "kind":
            need(type(value) is str and len(value) == 64 and
                 all(c in "0123456789abcdef" for c in value), "binding digest shape")
    need(type(floors) is tuple and len(floors) == 4, "four fixed quality floors")
    floor_pairs = [pair(q) for q in floors]
    requested = tree["requested_modalities"]
    need(type(requested) is tuple and len(requested) == 4 and any(requested)
         and all(type(v) is bool for v in requested), "requested mask")
    root = tree["root_key"]
    need(type(root) is tuple and len(root) == 3, "initial key components")
    words(root[0], 16)
    available = tree["input_available_modalities"]
    need(type(available) is tuple and len(available) == 4 and any(available)
         and all(type(v) is bool for v in available)
         and tree["public_root_layout"] == "h0-input-available-requested-v2",
         "independent input-availability layout")
    for raw_mask, expected in ((root[1], available), (root[2], requested)):
        mask = words(raw_mask, 4)
        need(all(v in (0.0, 1.0) for v in mask) and
             tuple(bool(v) for v in mask) == expected, "initial mask words")
    initial = b"hepta.live-public.initial.v2\0" + b"".join(
        len(v).to_bytes(8, "big") + v for v in root)
    need(len(initial) <= 4096, "initial public byte cap")
    payloads, actor, leaves, branches = (tree[k] for k in
                                        ("payloads", "nodes", "leaves", "branches"))
    need(all(type(v) is list for v in (payloads, actor, leaves, branches))
         and tuple(map(len, (payloads, actor, leaves, branches))) == (76, 9, 73, 8),
         "complete canonical sizes")
    payload_rows = []
    for p in payloads:
        need(type(p) is dict and {"mode", "raw", "decoded", "complete", "feedback",
             "sha256", "head_sha256", "quality"} <= set(p), "full live payload fields")
        need(type(p["mode"]) is int and 0 <= p["mode"] < 4, "payload modality")
        m, raw = p["mode"], p["raw"]
        need(type(raw) is bytes and len(raw) <= PAYLOAD_BYTES[m] and
             (m == 0 or len(raw) == PAYLOAD_BYTES[m]), "complete bounded payload bytes")
        need(p["sha256"] == sha(raw), "payload full-byte identity")
        need(type(p["complete"]) is bool and type(p["decoded"]) is tuple
             and len(p["decoded"]) == 3 and type(p["decoded"][0]) is bool
             and type(p["decoded"][2]) is str and len(p["decoded"][2]) <= 256,
             "observed completion and decode status")
        need(not p["complete"] or p["decoded"][0], "complete output has valid decode")
        need(type(p["feedback"]) is list and len(p["feedback"]) == 16 and
             all(type(v) in (float, int) and math.isfinite(v) for v in p["feedback"]),
             "actual compressed feedback")
        head_sha = p["head_sha256"]
        need(type(head_sha) is str and len(head_sha) == 64 and
             all(c in "0123456789abcdef" for c in head_sha), "head digest shape")
        payload_rows.append({
            "mode": m, "raw_hex": raw.hex(), "bytes": len(raw), "sha256": p["sha256"],
            "quality": pair(p["quality"]), "complete": p["complete"],
            "decoded_valid": p["decoded"][0], "decode_status": p["decoded"][2],
            "feedback_f64_hex": struct.pack("<16d", *p["feedback"]).hex(),
            "head_sha256": head_sha})
    need([p["mode"] for p in payloads[:4]] == list(range(4)), "four initial outputs")
    expected = [([0, 1, 2, 3], 0, ["STOP"], 64*actor[0]["integer_counts"][4])]
    keys, currents = [root], [list(range(4))]
    for i in range(8):
        a, s, first, stop = i//2, (-1, 1)[i % 2], 4+9*i, 1+9*i
        current = list(range(4))
        current[a] = first
        key = root + (a, payloads[first]["raw"])
        keys.append(key)
        currents.append(current)
        need(payloads[first]["mode"] == a, "first emission modality")
        b = branches[i]
        need(b["first_action"] == a and b["public_key"] == key and b["stop_leaf"] == stop
             and b["refine_leaves"] == [[stop+1+2*j, stop+2+2*j] for j in range(4)],
             "complete canonical first branch")
        k, ell = actor[0]["integer_counts"], actor[i+1]["integer_counts"]
        expected.append((current, 1, [a, s, "STOP"], 2*k[a]*ell[4]))
        for j in range(4):
            for ti, t in enumerate((-1, 1)):
                pid = first+1+2*j+ti
                need(payloads[pid]["mode"] == j, "second emission modality")
                terminal = list(current)
                terminal[j] = pid
                expected.append((terminal, 2, [a, s, j, t], k[a]*ell[j]))
    same_history, actor_rows = {}, []
    for i, (node, key, current) in enumerate(zip(actor, keys, currents)):
        complete = tuple(payloads[j]["complete"] for j in current)
        legal, count = menu(requested, complete), node["integer_counts"]
        need(type(count) is list and len(count) == 5 and
             all(type(v) is int and 0 <= v <= 16 for v in count) and sum(count) == 16
             and all((count[j] > 0) == (j in legal) for j in range(5)),
             "actual complete legal count menu")
        need(node["remaining_refines"] == (2 if i == 0 else 1) and
             node["completed_modalities"] == list(complete) and
             node["legal_actions"] == list(legal) and
             node["public_history_sha256"] == digest_key(key), "actor public-state linkage")
        state, policy = hex_word(node["state_f32_hex"], 16), hex_word(node["policy_f32_hex"], 5)
        need(all(p > 0 for p in words(policy, 5)), "positive actual policy words")
        if i == 0:
            need(state == root[0] and tree["root_legal_actions"] == legal, "root state/menu")
        else:
            need(branches[i-1]["legal_actions"] == list(legal), "continuation menu")
        fact = (state, policy, tuple(count), legal, complete)
        need(same_history.setdefault(key, fact) == fact, "same full history / same actual actor")
        # These indices are lossless audit references, never policy information.
        actor_rows.append({
            "canonical_node": i, "history_steps": [] if i == 0 else [
                {"action": (i-1)//2, "payload_id": 4+9*(i-1)}],
            "public_history_sha256": digest_key(key),
            "state_f32_hex": state.hex(), "policy_f32_hex": policy.hex(),
            "counts": list(count), "legal_actions": list(legal),
            "complete": list(complete), "remaining_refines": 2 if i == 0 else 1})
    canonical_leaves = []
    for leaf, (ids, depth, path, count) in zip(leaves, expected):
        complete = all(not requested[m] or payloads[pid]["complete"] for m, pid in enumerate(ids))
        qs = [payloads[pid]["quality"] for pid in ids]
        joint, fee = sum(qs, F(0))/8 + min(qs)/2, F(8+5*depth+1+(depth < 2), 64)
        reward = joint-fee if complete else F(-1)
        status = "complete" if complete else ("horizon_failure" if depth == 2 else "illegal_stop")
        need(leaf["payload_ids"] == ids and leaf["depth"] == depth and leaf["path"] == path
             and type(leaf["count"]) is int and leaf["count"] == count
             and leaf["structural_complete"] is complete and leaf["terminal_status"] == status
             and leaf["quality"] == joint and leaf["fee"] == fee and leaf["reward"] == reward
             and type(leaf["reward_q32_raw"]) is int
             and leaf["reward_q32_raw"] == round(reward*(1 << 32)), "canonical leaf/reward binding")
        need(depth == 2 or count == 0 or complete, "positive STOP cannot be incomplete")
        canonical_leaves.append({
            "payload_ids": ids, "depth": depth, "path": path, "original_count": count,
            "qualities": [pair(q) for q in qs], "status": status,
            "reward_q32_raw": leaf["reward_q32_raw"],
            "joint_quality": pair(joint), "fee": pair(fee),
            "reward": [str(reward.numerator), str(reward.denominator)]})
    need(sum(l["original_count"] for l in canonical_leaves) == 1024, "original total count")
    nodes, terminal_links, decision_links, visited = [], [], [], set()

    def terminal(index, probability):
        need(index not in visited, "unique latent terminal")
        visited.add(index)
        row = canonical_leaves[index]
        need(row["status"] != "illegal_stop" and
             probability == F(row["original_count"], 1024), "actor leaf probability / legality")
        node_id = len(nodes)
        nodes.append({"kind": "terminal", "status": row["status"],
                      "reward_q32_raw": row["reward_q32_raw"], "qualities": row["qualities"]})
        terminal_links.append({"forest_node": node_id, "canonical_leaf": index,
                               "actor_probability": pair(probability)})
        return node_id

    def decision(index, probability):
        node_id = len(nodes)
        row = actor_rows[index]
        nodes.append({"kind": "decision", "requested": list(requested),
                      "complete": row["complete"], "branches": []})
        decision_links.append({"forest_node": node_id, "canonical_actor_node": index})
        for action in row["legal_actions"]:
            mass = probability * F(row["counts"][action], 16)
            outcomes = []
            if action == 4:
                leaf = 0 if index == 0 else branches[index-1]["stop_leaf"]
                outcomes.append({"probability": ["1", "1"], "observation_hex": "",
                                 "next": terminal(leaf, mass)})
            else:
                for si in range(2):
                    if index == 0:
                        i = 2*action+si
                        pid, child = 4+9*i, decision(i+1, mass/2)
                    else:
                        pid = 4+9*(index-1)+1+2*action+si
                        child = terminal(branches[index-1]["refine_leaves"][action][si], mass/2)
                    outcomes.append({"probability": ["1", "2"],
                                     "observation_hex": payloads[pid]["raw"].hex(), "next": child})
            nodes[node_id]["branches"].append({"action": action, "outcomes": outcomes})
        return node_id

    root_id = decision(0, F(1))
    need(root_id == 0 and len(nodes) <= 1024 and
         all(i in visited or row["original_count"] == 0 for i, row in enumerate(canonical_leaves))
         and sum((F(*map(int, r["actor_probability"])) for r in terminal_links), F(0)) == 1,
         "complete legal forest / retained failure mass")
    forest = {"schema": "hepta.public-history-floor-input.v1", "binding": dict(binding),
              "eta": ["1", "1"], "horizon": 2, "floor_scope": "fixed_initial",
              "floor": floor_pairs, "roots": [{"node": 0, "public_initial_hex": initial.hex(),
                                               "weight": ["1", "1"]}], "nodes": nodes}
    raw = canonical(forest)
    need(len(raw) <= MAX_FOREST, "strict forest exceeds unchanged 4 MiB input cap")
    witness = {
        "schema": "hepta.live-public-floor-witness.v2", "forest_sha256": sha(raw),
        "initial_components_hex": [v.hex() for v in root], "public_initial_hex": initial.hex(),
        "binding": dict(binding), "requested": list(requested), "payloads": payload_rows,
        "input_available": list(available), "public_root_layout": tree["public_root_layout"],
        "actor_nodes": actor_rows, "canonical_leaves": canonical_leaves,
        "decision_links": decision_links, "terminal_links": terminal_links,
        "original_total_count": 1024, "canonical_path_count": 73,
        "chance_contract": "each chosen refinement has independent equiprobable -1,+1",
        "innovation_signs_in_public_history": False, "same_history_checked_by_full_bytes": True,
        "payload_references_are_lossless_audit_indices_not_policy_inputs": True,
        "raw_byte_oracle_is_information_relaxation": True,
        "nn_policy_representability_established": False,
        "provenance_authenticated_here": False, "deployment_authority": False}
    need(len(canonical(witness)) <= MAX_WITNESS, "lossless witness exceeds 2 MiB")
    return raw, witness
