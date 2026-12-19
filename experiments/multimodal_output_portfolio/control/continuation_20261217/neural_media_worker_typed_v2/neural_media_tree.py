"""Actual serialized closed-loop trees, exact counts and frozen interval calls."""
import hashlib
import json
import struct
from fractions import Fraction as F

import torch

import neural_media_codecs as codec
from neural_media_model import tensor_words

ONE_BITS = "3ff0000000000000"
ZERO_BITS = "0000000000000000"
UNQUANTIZED_MARGIN = F(1, 1 << 32)


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def rational(record):
    return F(int(record["numerator"]), int(record["denominator"]))


def public_digest(key):
    h = hashlib.sha256()
    for piece in key:
        if type(piece) is int:
            piece = bytes([piece])
        h.update(len(piece).to_bytes(8, "big"))
        h.update(piece)
    return h.hexdigest()


def integer_policy(probabilities):
    values = [F.from_float(float(v)) for v in probabilities.detach().tolist()]
    codec.need(len(values) == 5 and all(v > 0 for v in values), "positive policy words")
    total = sum(values)
    normalized = [v / total for v in values]
    quotas = [11 * v for v in normalized]
    floors = [q.numerator // q.denominator for q in quotas]
    left = 11 - sum(floors)
    order = sorted(range(5), key=lambda j: (-(quotas[j]-floors[j]), j))
    for j in order[:left]:
        floors[j] += 1
    counts = [x + 1 for x in floors]
    codec.need(sum(counts) == 16 and min(counts) >= 1, "dyadic policy")
    return counts, [pair(p) for p in normalized]


@torch.no_grad()
def build_tree(model, embedding, mask, shared_public):
    # No target, packet ID or evaluator object is an argument to this function.
    payloads, nodes, leaves, branches = [], [], [], []
    h0 = model.initial(embedding, mask)
    root_key = (tensor_words(h0), tensor_words(mask))

    def emission(h, mode, sigma):
        head = model.head(h, mode, sigma)
        codec.need(bool(torch.isfinite(head).all()), "finite actual head")
        values = head.argmax(-1).tolist() if mode == 0 else head.tolist()
        raw = codec.emit(mode, values)
        decoded = codec.decode(mode, raw)
        observation = codec.feedback(mode, decoded)
        index = len(payloads)
        payloads.append({"mode": mode, "raw": raw, "decoded": decoded,
                         "feedback": observation, "sha256": codec.digest(raw),
                         "head_sha256": codec.digest(tensor_words(head))})
        return index

    def node(h, remaining, key):
        p = model.policy(h, remaining, mask)
        counts, normalized = integer_policy(p)
        actual = (tensor_words(h), tensor_words(p), tuple(counts))
        previous = shared_public.setdefault(key, actual)
        codec.need(previous == actual, "same public history must have same actor")
        nodes.append({"public_history_sha256": public_digest(key),
                      "state_f32_hex": actual[0].hex(), "policy_f32_hex": actual[1].hex(),
                      "normalized_represented_probabilities": normalized,
                      "integer_counts": counts, "remaining_refines": remaining})
        return counts

    initial = [emission(h0, m, 0) for m in range(4)]
    k = node(h0, 2, root_key)
    leaves.append({"payload_ids": list(initial), "count": 64*k[4], "depth": 0,
                   "path": ["STOP"]})
    for a in range(4):
        for s in (-1, 1):
            first = emission(h0, a, s)
            current = list(initial)
            current[a] = first
            observation = h0.new_tensor(payloads[first]["feedback"])
            h1 = model.advance(h0, a, observation, 1, mask)
            key = root_key + (a, payloads[first]["raw"])
            ell = node(h1, 1, key)
            stop_index = len(leaves)
            leaves.append({"payload_ids": list(current), "count": 2*k[a]*ell[4],
                           "depth": 1, "path": [a, s, "STOP"]})
            continuation = []
            for b in range(4):
                indices = []
                for t in (-1, 1):
                    last = emission(h1, b, t)
                    terminal = list(current)
                    terminal[b] = last
                    indices.append(len(leaves))
                    leaves.append({"payload_ids": terminal, "count": k[a]*ell[b],
                                   "depth": 2, "path": [a, s, b, t]})
                continuation.append(indices)
            branches.append({"first_action": a, "public_key": key,
                             "stop_leaf": stop_index, "refine_leaves": continuation})
    codec.need(len(payloads) == 76 and len(nodes) == 9 and len(leaves) == 73
               and sum(x["count"] for x in leaves) == 1024, "complete tree")
    return {"root_key": root_key, "payloads": payloads, "nodes": nodes,
            "leaves": leaves, "branches": branches}


def evaluate_tree(tree, targets):
    # Evaluator runs only after the whole target-free public tree exists.
    qualities = [codec.quality(p["mode"], p["decoded"], targets[p["mode"]])
                 for p in tree["payloads"]]
    for index, p in enumerate(tree["payloads"]):
        p["quality"] = qualities[index]
    for leaf in tree["leaves"]:
        q = codec.joint_quality([qualities[i] for i in leaf["payload_ids"]])
        charge = codec.fee(leaf["depth"])
        reward = q - charge
        leaf.update({"quality": q, "fee": charge, "reward": reward,
                     "reward_q32_raw": codec.q32(reward)})
    return tree


def tree_record(tree):
    payloads = []
    for p in tree["payloads"]:
        payloads.append({"mode": codec.MODES[p["mode"]], "bytes": len(p["raw"]),
                         "sha256": p["sha256"], "head_f32_sha256": p["head_sha256"],
                         "decoded_valid": p["decoded"][0], "decode_status": p["decoded"][2],
                         "feedback_f64_hex": struct.pack("<16d", *p["feedback"]).hex(),
                         "quality": pair(p["quality"])})
    leaves = []
    for leaf in tree["leaves"]:
        leaves.append({**leaf, "quality": pair(leaf["quality"]),
                       "fee": pair(leaf["fee"]), "reward": pair(leaf["reward"])})
    branches = [{**b, "public_key": public_digest(b["public_key"])}
                for b in tree["branches"]]
    return {"schema": "neural-media-actual-tree-v1",
            "initial_public_sha256": public_digest(tree["root_key"]),
            "policy_nodes": tree["nodes"], "payloads": payloads,
            "leaves": leaves, "first_branches": branches,
            "payloads_fully_saved": False, "integer_total": 1024,
            "actual_head_outputs": 76, "actual_byte_decodes": 76,
            "policy_calls": 9, "leaf_scores": 73, "rng_calls": 0}


def strict_batch(core, trees):
    codec.need(len(trees) == 8, "fixed eight-context mixture")
    atoms = [{"count": leaf["count"], "reward_q32_raw": leaf["reward_q32_raw"],
              "continuation_f64_bits": ZERO_BITS}
             for tree in trees for leaf in tree["leaves"]]
    codec.need(len(atoms) == 584 and sum(a["count"] for a in atoms) == 8192,
               "declared finite law count")
    raw = json.dumps({"eta_f64_bits": ONE_BITS, "atoms": atoms},
                     sort_keys=True, separators=(",", ":")).encode("ascii")
    report = core.enclose(raw)
    codec.need(report["input_sha256"] == codec.digest(raw)
               and report["atom_count"] == 584 and report["total_count"] == 8192,
               "exact core result binding")
    return raw, report


def improvement(old, new):
    lower = rational(new["ce_interval"]["lower"]) - rational(old["ce_interval"]["upper"])
    return {"new_minus_old_quantized_ce_lower": pair(lower),
            "required_unquantized_margin": pair(UNQUANTIZED_MARGIN),
            "strictly_accepted": lower > UNQUANTIZED_MARGIN,
            "unquantized_ce_gain_lower": pair(lower - UNQUANTIZED_MARGIN)}


def oracle(core, trees):
    # Same initial public h/mask and same actual observed bytes share continuation.
    # Hidden context IDs and innovation signs are never grouping coordinates.
    codec.need(len(trees) == 8, "oracle cohort")
    work = {"exp_terms": 0, "exp_squares": 0, "log_terms": 0}
    boxes = []
    for tree in trees:
        values = []
        for leaf in tree["leaves"]:
            u = 1 + F(leaf["reward_q32_raw"], 1 << 32)
            lo, hi = core.exp_negative(u, work)
            values.append((F(lo, core.GRID), F(hi, core.GRID)))
        boxes.append(values)

    def average(values):
        return tuple(sum(v[j] for v in values) / len(values) for j in (0, 1))

    def t16(values):
        codec.need(len(values) == 5, "oracle common legal menu")
        return tuple((sum(v[j] for v in values) + 11*min(v[j] for v in values))/16
                     for j in (0, 1))

    def record(bounds):
        return [pair(bounds[0]), pair(bounds[1])]

    roots = {}
    for i, tree in enumerate(trees):
        roots.setdefault(tree["root_key"], []).append(i)
    total = [F(0), F(0)]
    detail = []
    for root_key, indices in roots.items():
        actions = []
        for a in range(4):
            groups = {}
            for i in indices:
                for b in trees[i]["branches"]:
                    if b["first_action"] == a:
                        groups.setdefault(b["public_key"], []).append((i, b))
            weighted = [F(0), F(0)]
            for key, members in groups.items():
                second = []
                for action in range(4):
                    second.append(average([average([boxes[i][j] for j in b["refine_leaves"][action]])
                                           for i, b in members]))
                second.append(average([boxes[i][b["stop_leaf"]] for i, b in members]))
                value = t16(second)
                probability = F(len(members), 2*len(indices))
                for j in (0, 1):
                    weighted[j] += probability * value[j]
                detail.append({"public_history_sha256": public_digest(key),
                               "conditional_members": len(members),
                               "action_q_intervals": [record(q) for q in second],
                               "value_interval": record(value)})
            actions.append(tuple(weighted))
        actions.append(average([boxes[i][0] for i in indices]))
        value = t16(actions)
        for j in (0, 1):
            total[j] += F(len(indices), 8) * value[j]
        detail.append({"initial_public_sha256": public_digest(root_key),
                       "context_members": len(indices),
                       "action_q_intervals": [record(q) for q in actions],
                       "value_interval": record(value)})
    upper = sum(F(leaf["count"], 8192) * boxes[i][j][1]
                for i, tree in enumerate(trees) for j, leaf in enumerate(tree["leaves"]))
    lower = total[0]
    codec.need(0 < lower <= upper <= 1 and lower/upper >= F(1, core.MAX_TOTAL),
               "positive comparable oracle bound")
    log_two = core.log_unit(F(2), work)
    bound = -F(core.log_positive(lower/upper, log_two, work)[0], core.GRID)
    return {"schema": "fixed-generator-public-feedback-dyadic-relaxation-v1",
            "common_exponent_center": "-1", "eta": "1",
            "lower_relaxed_scaled_partition": pair(lower),
            "candidate_scaled_partition_upper": pair(upper),
            "quantized_ce_regret_upper": pair(bound),
            "unquantized_ce_regret_upper": pair(bound + UNQUANTIZED_MARGIN),
            "initial_public_groups": len(roots), "continuation_details": detail,
            "shared_neural_policy_optimality_claimed": False,
            "outer_generator_global_optimality_claimed": False,
            "population_error_bound": None, "work": work}

