"""Validate saved metadata/bytes and the topology used by the reweighting."""
import struct
from reweight_core import (F, PRICES, MODES, PROFILE, need, sha, canonical, parse, rat,
                           pair, word_hex, node_laws, flow, expectation, fee)

EXTENSIONS = ("txt", "png", "wav", "avi")


def payload_spec():
    rows = [(m, 0, 0) for m in range(4)]
    for branch in range(8):
        a, ei = divmod(branch, 2)
        rows.append((a, 0, (-1, 1)[ei]))
        rows.extend((b, branch + 1, sign) for b in range(4) for sign in (-1, 1))
    need(len(rows) == 76, "Fixed complete payload enumeration")
    return rows


def payload_names():
    return ["payloads/%03d.%s" % (i, EXTENSIONS[m])
            for i, (m, _, _) in enumerate(payload_spec())]


def digest(value):
    need(type(value) is str and len(value) == 64 and
         all(c in "0123456789abcdef" for c in value), "Full lowercase SHA256")
    return value


def model_identity(record):
    need(record["source_profile_sha256"] ==
         "6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3",
         "Source-admitted actual consumer")
    parameters = record["parameters"]
    need(len(parameters) == 18 and len({x["name"] for x in parameters}) == 18,
         "Complete active 18-block identity")
    for p in parameters:
        digest(p["sha256"])
        need(p["dtype"] in ("<f4", "<f8") and type(p["requires_grad"]) is bool
             and type(p["bytes"]) is int and p["bytes"] > 0, "Original parameter descriptor")
    description = {"profile": PROFILE, "source": record["source_profile_sha256"],
                   "physical_profile": record["physical_profile"],
                   "physical_signature": record["physical_signature"], "parameters": parameters}
    need(sha(canonical(description)) == digest(record["sha256"]), "Complete original model seal")
    return record["sha256"]


def public_key(model_sha, root_physical, mask, payloads, state):
    pieces = [PROFILE.encode("ascii"), model_sha.encode("ascii"), root_physical, mask]
    for mode in range(4):
        pieces.extend((bytes([mode]), payloads[mode]))
    for event in state["observed_history"]:
        pieces.extend((bytes([event["action"]]), payloads[event["payload"]]))
    pieces.extend((bytes.fromhex(state["physical_f64_le_hex"]),
                   bytes([state["remaining"], int(state["stopped"])])))
    for mode, pid in enumerate(state["payload_cache"]):
        pieces.extend((bytes([mode]), payloads[pid]))
    h = __import__("hashlib").sha256()
    for p in pieces:
        h.update(len(p).to_bytes(8, "big"))
        h.update(p)
    return h.hexdigest()


def validate_tree(read, stage, context):
    prefix = "science/actual/%s/context_%02d/" % (stage, context)
    gr = read(prefix + "GENERATION.json")
    sr = read(prefix + "SCORES.json")
    g, s = parse(gr), parse(sr)
    need(g["schema"] == "stateful-f64-actual-generation-v1" and g["profile"] == PROFILE,
         "Original generation schema")
    need(s["schema"] == "stateful-f64-actual-post-generation-score-v1"
         and s["generation_sha256"] == sha(gr), "Exact score/generation byte binding")
    need(g["model_before"] == g["model_after"], "No mutation during original generation")
    model_sha = model_identity(g["model_before"])
    embedding, _ = word_hex(g["input"]["embedding_f32_le_hex"], "f", 3072)
    mask, mask_values = word_hex(g["input"]["mask_f32_le_hex"], "f", 4)
    need(g["input"]["embedding_shape"] == [4, 768] and mask_values == (1., 1., 1., 1.),
         "Fixed admitted embedding/mask layout")
    need(g["input"]["embedding_sha256"] == sha(embedding) and g["input"]["mask_sha256"] == sha(mask)
         and g["input_after_sha256"] == {"embedding": sha(embedding), "mask": sha(mask)},
         "Saved generation input identity before/after")
    need(len(g["payloads"]) == 76 and len(g["policy_nodes"]) == 9 and len(g["leaves"]) == 73
         and len(g["edges"]) == 81 and len(g["continuations"]) == 8, "Complete original tree")
    for key in ("targets_read_during_generation", "quality_calls_during_generation", "rng_calls", "optimizer_calls"):
        need(type(g[key]) is int and g[key] == 0, "Original recorded generation boundary")
    payloads = []
    payload_q = [rat(x) for x in s["payload_qualities"]]
    need(len(payload_q) == 76 and all(0 <= q <= 1 for q in payload_q), "All original codec qualities")
    names = payload_names()
    for i, (mode, source_node, innovation) in enumerate(payload_spec()):
        p = g["payloads"][i]
        need(p["index"] == i and p["mode_index"] == mode and p["mode"] == MODES[mode]
             and p["source_node"] == source_node and p["private_innovation"] == innovation
             and p["original_file"] == names[i], "Payload action/innovation/source alignment")
        raw = read(prefix + names[i])
        need(type(p["bytes"]) is int and len(raw) == p["bytes"] and sha(raw) == digest(p["sha256"]),
             "Full original emitted byte identity")
        need(type(p["decoded_valid"]) is bool and type(p["decoded_value_count"]) is int
             and p["decoded_value_count"] >= 0, "Inherited codec descriptor")
        word_hex(p["feedback_f64_le_hex"], "d", 16)
        digest(p["head_f32_sha256"])
        payloads.append(raw)
    root = g["policy_nodes"][0]["state"]
    root_physical, _ = word_hex(root["physical_f64_le_hex"], "d", 16)

    def state_check(state, cache, history, remaining, stopped, steps, parent=None):
        need(state["physical_shape"] == [1, 2, 4, 2], "Full 16-coordinate physical state")
        word_hex(state["physical_f64_le_hex"], "d", 16)
        word_hex(state["readout_f32_le_hex"], "f", 16)
        need(state["mask_f32_le_hex"] == mask.hex(), "Fixed original state mask")
        need(state["payload_cache"] == cache and state["observed_history"] == history,
             "Full ordered output cache and public action/payload history")
        need(type(state["remaining"]) is int and state["remaining"] == remaining
             and state["stopped"] is stopped and state["physical_macro_steps"] == steps,
             "Budget/STOP/physical-step state")
        if parent is not None:
            need(state["physical_f64_le_hex"] == parent["physical_f64_le_hex"]
                 and state["readout_f32_le_hex"] == parent["readout_f32_le_hex"],
                 "Terminal performs no hidden extra physical step")
        need(public_key(model_sha, root_physical, mask, payloads, state)
             == digest(state["public_key_sha256"]), "Independent complete public-key byte reconstruction")

    state_check(root, [0, 1, 2, 3], [], 2, False, 4)
    laws, law_records = [], []
    for i, node in enumerate(g["policy_nodes"]):
        need(type(node["index"]) is int and node["index"] == i, "Exact node order")
        law, record = node_laws(node, stage)
        laws.append(law)
        law_records.append(record)
    expected_edges, expected_leaves = [], []

    def edge(source, action, ki, kd, child, terminal):
        count = g["policy_nodes"][source]["integer_counts"][action]
        expected_edges.append({"source_node": source, "action": action, "kernel_index": ki,
                               "kernel_denominator": kd, "action_count": count,
                               "child_node": child, "terminal_leaf": terminal,
                               "conditional_probability": pair(F(count, 16 * kd))})

    def leaf(index, parent, cache, history, depth, path, count):
        l = g["leaves"][index]
        need(l["index"] == index and l["depth"] == depth and l["private_path"] == list(path)
             and type(l["count"]) is int and l["count"] == count
             and rat(l["probability"]) == F(count, 1024), "All original leaf path/count fields")
        state_check(l["state"], cache, history, 2 - depth, depth < 2, 4 if depth == 0 else 8, parent)
        expected_leaves.append({"index": index, "path": path, "depth": depth,
                                "cache": cache, "probability": F(count, 1024)})

    k = g["policy_nodes"][0]["integer_counts"]
    leaf(0, root, [0, 1, 2, 3], [], 0, (4,), 64 * k[4])
    edge(0, 4, 0, 1, None, 0)
    for branch in range(8):
        action, ei = divmod(branch, 2)
        sign, child_id, first = (-1, 1)[ei], branch + 1, 4 + 9 * branch
        child = g["policy_nodes"][child_id]["state"]
        cache1 = [0, 1, 2, 3]
        cache1[action] = first
        history1 = [{"action": action, "payload": first}]
        state_check(child, cache1, history1, 1, False, 8)
        ell = g["policy_nodes"][child_id]["integer_counts"]
        edge(0, action, ei, 2, child_id, None)
        stop_index = 1 + 9 * branch
        leaf(stop_index, child, cache1, history1, 1, (action, sign, 4), 2 * k[action] * ell[4])
        edge(child_id, 4, 0, 1, None, stop_index)
        continuation = g["continuations"][branch]
        need(continuation["source_node"] == 0 and continuation["child_node"] == child_id
             and continuation["payload"] == first, "Continuation follows the saved action path")
        word_hex(continuation["features_f64_le_hex"], "d", 44)
        word_hex(continuation["held_input_f64_le_hex"], "d", 1)
        for last in range(4):
            for ej, innovation in enumerate((-1, 1)):
                pid, index = first + 1 + 2 * last + ej, stop_index + 1 + 2 * last + ej
                cache2 = list(cache1)
                cache2[last] = pid
                history2 = history1 + [{"action": last, "payload": pid}]
                leaf(index, child, cache2, history2, 2, (action, sign, last, innovation),
                     k[action] * ell[last])
                edge(child_id, last, ej, 2, None, index)
    need(g["edges"] == expected_edges, "All 81 original conditional edges")
    original_p, _, _ = flow(g["edges"], [x["m16"] for x in laws])
    need(original_p == tuple(x["probability"] for x in expected_leaves), "Original DFS mass equals saved count/1024")
    prices = s["prices"]
    for key, value in (("initial", PRICES[0]), ("transition", PRICES[1]), ("stop", PRICES[3])):
        need(prices[key] == {"kind": "binary64", "hex": struct.pack("<d", float(value)).hex(),
                            "exact": pair(value)}, "Fixed exact research fee " + key)
    need(prices["emission"] == [{"kind": "binary64", "hex": struct.pack("<d", float(v)).hex(),
                                "exact": pair(v)} for v in PRICES[2]], "Four fixed emission prices")
    need(prices["timing"] == "terminal-equivalent; not actual running-cost timing", "Fee scope")
    need(s["Q32_or_CE_value_claimed"] is False, "No producer strict-CE claim")
    need(len(s["targets"]) == 4 and len(s["leaves"]) == 73, "Four bound targets and all73 scores")
    for m, target in enumerate(s["targets"]):
        need(target["mode"] == MODES[m] and type(target["bytes"]) is int and target["bytes"] >= 0,
             "Recorded target descriptor only; target bytes are not opened")
        digest(target["sha256"])
    rows = []
    for original, scored in zip(expected_leaves, s["leaves"]):
        i, cache, depth = original["index"], original["cache"], original["depth"]
        qs = tuple(payload_q[p] for p in cache)
        joint = sum(qs, F(0)) / 8 + min(qs) / 2
        price = fee(original["path"], depth)
        valid = all(g["payloads"][p]["decoded_valid"] for p in cache)
        text = g["payloads"][cache[0]]
        nonempty = text["decoded_valid"] and text["decoded_value_count"] > 0
        expected = {"index": i, "probability": pair(original_p[i]),
                    "modal_quality": [pair(q) for q in qs], "joint_quality": pair(joint),
                    "charge_f64_le_hex": struct.pack("<d", float(price)).hex(), "fee": pair(price),
                    "net_reward": pair(joint - price), "all_payloads_valid": valid,
                    "text_valid_nonempty": nonempty}
        need(scored == expected, "Every saved leaf score and exact original fee")
        rows.append(dict(original, modal_quality=qs, joint_quality=joint, fee=price,
                         net_reward=joint-price, all_payloads_valid_probability=F(int(valid)),
                         text_valid_nonempty_probability=F(int(nonempty)),
                         explicit_STOP_probability=F(int(depth < 2)), refinement_depth=F(depth)))
    tree = {"stage": stage, "context": context, "generation_sha256": sha(gr), "scores_sha256": sha(sr),
            "model_sha256": model_sha, "input": g["input"], "targets": s["targets"], "prices": prices,
            "rows": rows, "edges": g["edges"], "laws": laws, "law_records": law_records,
            "public_keys": [n["state"]["public_key_sha256"] for n in g["policy_nodes"]],
            "payload_descriptors": g["payloads"]}
    aggregate = expectation(tree, original_p)
    aggregate.pop("depth_probabilities")
    need(s["expected"] == {k: ([pair(x) for x in v] if isinstance(v, list) else pair(v))
                          for k, v in aggregate.items()}, "All exact original SCORES expectations")
    return tree


def public_compatibility(trees, payload_stage, law_stage, family):
    registry, collisions, mismatches = {}, 0, []
    assignments = []
    for context in range(8, 16):
        target, donor = trees[payload_stage, context], trees[law_stage, context]
        need(target["input"] == donor["input"] and target["targets"] == donor["targets"]
             and target["prices"] == donor["prices"], "Paired original input/target/price descriptors")
        for index, key in enumerate(target["public_keys"]):
            value = donor["laws"][index][family]
            location = {"context": context, "node": index}
            if key in registry:
                collisions += 1
                previous, previous_location = registry[key]
                if value != previous:
                    mismatches.append({"key": key, "first": previous_location, "later": location,
                                       "first_probabilities": previous, "later_probabilities": value})
            else:
                registry[key] = (value, location)
            assignments.append({"context": context, "node": index, "target_public_key": key,
                                "donor_public_key": donor["public_keys"][index], "probabilities": value})
    return {"finite_saved_public_support_consistent": not mismatches, "assignments": assignments,
            "unique_target_public_keys": len(registry), "repeated_occurrences": collisions,
            "mismatches": mismatches,
            "interpretation": "Only a finite public-state table if consistent; no neural policy or off-support execution claim."}
