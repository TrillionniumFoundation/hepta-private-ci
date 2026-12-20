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


def legal_actions(requested, complete, remaining):
    codec.need(type(remaining) is int and 0 <= remaining <= 2
               and len(requested) == len(complete) == 4
               and all(type(v) is bool for v in requested + complete)
               and any(requested), "public completion state")
    actions = [m for m in range(4) if requested[m] and remaining > 0]
    if all(not requested[m] or complete[m] for m in range(4)):
        actions.append(4)
    return tuple(actions)


def integer_policy(probabilities, legal):
    values = [F.from_float(float(v)) for v in probabilities.detach().tolist()]
    codec.need(len(values) == 5 and all(v > 0 for v in values), "positive policy words")
    codec.need(legal and tuple(sorted(set(legal))) == legal
               and all(type(j) is int and 0 <= j < 5 for j in legal), "nonempty legal menu")
    total = sum(values[j] for j in legal)
    normalized = [values[j]/total if j in legal else F(0) for j in range(5)]
    quotas = [(16-len(legal)) * v for v in normalized]
    floors = [q.numerator // q.denominator for q in quotas]
    left = 16-len(legal)-sum(floors)
    order = sorted(legal, key=lambda j: (-(quotas[j]-floors[j]), j))
    for j in order[:left]:
        floors[j] += 1
    counts = [floors[j] + int(j in legal) for j in range(5)]
    codec.need(sum(counts) == 16 and all(counts[j] >= 1 for j in legal)
               and all(counts[j] == 0 for j in range(5) if j not in legal), "legal dyadic policy")
    return counts, [pair(p) for p in normalized]


@torch.no_grad()
def build_tree(model, embedding, mask, shared_public):
    # No target, packet ID or evaluator object is an argument to this function.
    payloads, nodes, leaves, branches = [], [], [], []
    h0 = model.initial(embedding, mask)
    requested = tuple(bool(v) for v in mask.tolist())
    root_key = (tensor_words(h0), tensor_words(mask))

    def emission(h, mode, sigma):
        head = model.head(h, mode, sigma)
        codec.need(bool(torch.isfinite(head).all()), "finite actual head")
        values = codec.utf8_tokens((head[i].tolist() for i in range(64))) if mode == 0 else head.tolist()
        raw = codec.emit(mode, values)
        decoded = codec.decode(mode, raw)
        observation = codec.feedback(mode, decoded)
        index = len(payloads)
        payloads.append({"mode": mode, "raw": raw, "decoded": decoded,
                         "complete": codec.output_complete(mode, decoded),
                         "feedback": observation, "sha256": codec.digest(raw),
                         "head_sha256": codec.digest(tensor_words(head))})
        return index

    def node(h, remaining, key, current):
        complete = tuple(payloads[i]["complete"] for i in current)
        legal = legal_actions(requested, complete, remaining)
        codec.need(legal, "nonterminal public menu is nonempty")
        p = model.policy(h, remaining, mask)
        counts, normalized = integer_policy(p, legal)
        actual = (tensor_words(h), tensor_words(p), tuple(counts), legal, complete)
        previous = shared_public.setdefault(key, actual)
        codec.need(previous == actual, "same public history must have same legal actor")
        nodes.append({"public_history_sha256": public_digest(key),
                      "state_f32_hex": actual[0].hex(), "policy_f32_hex": actual[1].hex(),
                      "normalized_represented_probabilities": normalized,
                      "integer_counts": counts, "remaining_refines": remaining,
                      "legal_actions": list(legal), "completed_modalities": list(complete)})
        return counts, legal

    initial = [emission(h0, m, 0) for m in range(4)]
    k, root_legal = node(h0, 2, root_key, initial)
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
            ell, next_legal = node(h1, 1, key, current)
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
                             "legal_actions": list(next_legal),
                             "stop_leaf": stop_index, "refine_leaves": continuation})
    codec.need(len(payloads) == 76 and len(nodes) == 9 and len(leaves) == 73
               and sum(x["count"] for x in leaves) == 1024, "complete canonical tree")
    for leaf in leaves:
        complete = all(not requested[m] or payloads[i]["complete"]
                       for m, i in enumerate(leaf["payload_ids"]))
        leaf["structural_complete"] = complete
        leaf["terminal_status"] = ("complete" if complete else
                                   "horizon_failure" if leaf["depth"] == 2 else "illegal_stop")
        codec.need(leaf["depth"] == 2 or not leaf["count"] or complete,
                   "positive STOP requires all requested content complete")
    return {"root_key": root_key, "root_legal_actions": root_legal,
            "requested_modalities": requested, "payloads": payloads, "nodes": nodes,
            "leaves": leaves, "branches": branches}


def evaluate_tree(tree, targets):
    # Targets enter only after the full public tree has been constructed.
    qualities = [codec.quality(p["mode"], p["decoded"], targets[p["mode"]])
                 for p in tree["payloads"]]
    for index, p in enumerate(tree["payloads"]):
        p["quality"] = qualities[index]
    for leaf in tree["leaves"]:
        q = codec.joint_quality([qualities[i] for i in leaf["payload_ids"]])
        charge = codec.fee(leaf["depth"])
        reward = q-charge if leaf["structural_complete"] else F(-1)
        leaf.update({"quality": q, "fee": charge, "reward": reward,
                     "reward_q32_raw": codec.q32(reward)})
    return tree


def tree_record(tree):
    payloads = []
    for p in tree["payloads"]:
        payloads.append({"mode": codec.MODES[p["mode"]], "bytes": len(p["raw"]),
                         "sha256": p["sha256"], "head_f32_sha256": p["head_sha256"],
                         "decoded_valid": p["decoded"][0], "decode_status": p["decoded"][2],
                         "structural_complete": p["complete"],
                         "feedback_f64_hex": struct.pack("<16d", *p["feedback"]).hex(),
                         "quality": pair(p["quality"])})
    leaves = []
    for leaf in tree["leaves"]:
        leaves.append({**leaf, "quality": pair(leaf["quality"]),
                       "fee": pair(leaf["fee"]), "reward": pair(leaf["reward"])})
    branches = [{**b, "public_key": public_digest(b["public_key"])}
                for b in tree["branches"]]
    return {"schema": "neural-media-actual-tree-completion-v1",
            "initial_public_sha256": public_digest(tree["root_key"]),
            "requested_modalities": list(tree["requested_modalities"]),
            "root_legal_actions": list(tree["root_legal_actions"]),
            "policy_nodes": tree["nodes"], "payloads": payloads,
            "leaves": leaves, "first_branches": branches,
            "payloads_fully_saved": False, "integer_total": 1024,
            "failure_probability_count": sum(l["count"] for l in tree["leaves"]
                                             if not l["structural_complete"]),
            "failure_net_reward": ["-1", "1"],
            "all_canonical_paths_constructed": True,
            "actual_head_outputs": 76, "actual_byte_decodes": 76,
            "policy_calls": 9, "leaf_scores": 73, "rng_calls": 0}


def strict_batch(core, trees):
    codec.need(len(trees) == 8, "fixed eight-context mixture")
    atoms = [{"count": leaf["count"], "reward_q32_raw": leaf["reward_q32_raw"],
              "continuation_f64_bits": ZERO_BITS}
             for tree in trees for leaf in tree["leaves"] if leaf["count"] > 0]
    codec.need(1 <= len(atoms) <= 584 and sum(a["count"] for a in atoms) == 8192,
               "complete positive-mass law, including failure")
    raw = json.dumps({"eta_f64_bits": ONE_BITS, "atoms": atoms},
                     sort_keys=True, separators=(",", ":")).encode("ascii")
    report = core.enclose(raw)
    codec.need(report["input_sha256"] == codec.digest(raw)
               and report["atom_count"] == len(atoms) and report["total_count"] == 8192,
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

    def t16(values, legal):
        codec.need(len(values) == 5 and legal and tuple(sorted(set(legal))) == legal
                   and all(type(a) is int and 0 <= a < 5 for a in legal), "oracle legal menu")
        chosen = [values[a] for a in legal]
        return tuple((sum(v[j] for v in chosen) + (16-len(legal))*min(v[j] for v in chosen))/16
                     for j in (0, 1))

    def record(bounds):
        return [pair(bounds[0]), pair(bounds[1])]

    roots = {}
    for i, tree in enumerate(trees):
        roots.setdefault(tree["root_key"], []).append(i)
    total = [F(0), F(0)]
    detail = []
    for root_key, indices in roots.items():
        root_legal = trees[indices[0]]["root_legal_actions"]
        codec.need(all(trees[i]["root_legal_actions"] == root_legal for i in indices),
                   "same initial public history has one legal menu")
        actions = []
        for a in range(4):
            groups = {}
            for i in indices:
                for b in trees[i]["branches"]:
                    if b["first_action"] == a:
                        groups.setdefault(b["public_key"], []).append((i, b))
            weighted = [F(0), F(0)]
            for key, members in groups.items():
                legal = tuple(members[0][1]["legal_actions"])
                codec.need(all(tuple(b["legal_actions"]) == legal for _, b in members),
                           "same continuation history has one legal menu")
                second = []
                for action in range(4):
                    second.append(average([average([boxes[i][j] for j in b["refine_leaves"][action]])
                                           for i, b in members]))
                second.append(average([boxes[i][b["stop_leaf"]] for i, b in members]))
                value = t16(second, legal)
                probability = F(len(members), 2*len(indices))
                for j in (0, 1):
                    weighted[j] += probability * value[j]
                detail.append({"public_history_sha256": public_digest(key),
                               "conditional_members": len(members), "legal_actions": list(legal),
                               "action_q_intervals": [record(q) for q in second],
                               "value_interval": record(value)})
            actions.append(tuple(weighted))
        actions.append(average([boxes[i][0] for i in indices]))
        value = t16(actions, root_legal)
        for j in (0, 1):
            total[j] += F(len(indices), 8) * value[j]
        detail.append({"initial_public_sha256": public_digest(root_key),
                       "context_members": len(indices), "legal_actions": list(root_legal),
                       "action_q_intervals": [record(q) for q in actions],
                       "value_interval": record(value)})
    upper = sum(F(leaf["count"], 8192) * boxes[i][j][1]
                for i, tree in enumerate(trees) for j, leaf in enumerate(tree["leaves"]))
    lower = total[0]
    codec.need(0 < lower <= upper <= 1 and lower/upper >= F(1, core.MAX_TOTAL),
               "positive comparable oracle bound")
    log_two = core.log_unit(F(2), work)
    bound = -F(core.log_positive(lower/upper, log_two, work)[0], core.GRID)
    return {"schema": "fixed-generator-public-feedback-legal-completion-v1",
            "common_exponent_center": "-1", "eta": "1",
            "lower_relaxed_scaled_partition": pair(lower),
            "candidate_scaled_partition_upper": pair(upper),
            "quantized_ce_regret_upper": pair(bound),
            "unquantized_ce_regret_upper": pair(bound + UNQUANTIZED_MARGIN),
            "initial_public_groups": len(roots), "continuation_details": detail,
            "legal_completion_menus_enforced": True, "failure_net_reward": ["-1", "1"],
            "shared_neural_policy_optimality_claimed": False,
            "outer_generator_global_optimality_claimed": False,
            "population_error_bound": None, "work": work}


def content_summary(trees):
    """Fixed 8x73 path measure, independent of all policy counts and STOP choices."""
    codec.need(len(trees) == 8 and all(len(t["leaves"]) == 73 for t in trees)
               and all(t["requested_modalities"] == (True, True, True, True) for t in trees),
               "fixed four-modality completion cohort")
    paths = [[leaf["path"] for leaf in t["leaves"]] for t in trees]
    codec.need(all(p == paths[0] for p in paths), "same complete canonical paths")
    totals, incomplete = [F(0) for _ in range(4)], 0
    for tree in trees:
        for leaf in tree["leaves"]:
            incomplete += int(not leaf["structural_complete"])
            for mode, index in enumerate(leaf["payload_ids"]):
                payload = tree["payloads"][index]
                codec.need(payload["mode"] == mode and F(0) <= payload["quality"] <= F(1),
                           "actual decoded modality quality")
                totals[mode] += payload["quality"]
    return {"schema": "fixed-uniform-canonical-path-content-v1",
            "contexts": 8, "paths_per_context": 73, "denominator": 584,
            "canonical_paths_sha256": codec.digest(json.dumps(
                paths, separators=(",", ":")).encode("ascii")),
            "quality_means": [pair(q/F(584)) for q in totals],
            "incomplete_path_count": incomplete,
            "policy_counts_used_as_mu": False}


def content_improvement(old, new):
    for field in ("schema", "contexts", "paths_per_context", "denominator",
                  "canonical_paths_sha256", "context_ids"):
        codec.need(old[field] == new[field], "fixed-mu public cohort binding")
    codec.need(old["policy_counts_used_as_mu"] is False and new["policy_counts_used_as_mu"] is False,
               "mu cannot follow the policy")
    before = [F(int(a), int(b)) for a, b in old["quality_means"]]
    after = [F(int(a), int(b)) for a, b in new["quality_means"]]
    codec.need(len(before) == len(after) == 4
               and all(F(0) <= q <= F(1) for q in before+after), "four exact content means")
    gains = [b-a for a, b in zip(before, after)]
    complete = new["incomplete_path_count"] == 0
    improved = all(q > 0 for q in gains)
    result = {"schema": "actual-completion-and-content-gate-v1",
              "mu_denominator": 584, "canonical_paths_sha256": new["canonical_paths_sha256"],
              "context_ids": new["context_ids"],
              "quality_before": [pair(q) for q in before], "quality_after": [pair(q) for q in after],
              "quality_gain": [pair(q) for q in gains],
              "strict_per_modality_threshold": ["0", "1"],
              "candidate_incomplete_path_count": new["incomplete_path_count"],
              "all_candidate_paths_complete": complete, "all_modalities_strictly_improved": improved,
              "content_gate_passed": complete and improved,
              "incomplete_path_locations_preserved_in_actual_trees": True,
              "selection_uses_evaluation_targets": False}
    codec.need(len(json.dumps(result, separators=(",", ":")).encode("ascii")) <= 4096,
               "bounded content decision")
    return result



# Q3 is a separate functional model. The original h-based route above remains byte-identical.
@torch.no_grad()
def build_tree_text_memory(model, embedding, mask, shared_public):
    # No target, packet ID or evaluator object is an argument to this function.
    payloads, nodes, leaves, branches = [], [], [], []
    h0 = model.initial(embedding, mask)
    c = h0.detach().clone()
    c_words = tensor_words(c)
    codec.need(len(c_words) == 64 and bool(torch.isfinite(c).all()), "finite persistent encoder memory")
    requested = tuple(bool(v) for v in mask.tolist())
    root_key = (tensor_words(h0), tensor_words(mask))

    def emission(h, mode, sigma):
        codec.need(tensor_words(c) == c_words, "persistent encoder memory unchanged")
        decoder_state = c if mode == 0 else h
        head = model.head(decoder_state, mode, sigma)
        codec.need(bool(torch.isfinite(head).all()), "finite actual head")
        values = codec.utf8_tokens((head[i].tolist() for i in range(64))) if mode == 0 else head.tolist()
        raw = codec.emit(mode, values)
        decoded = codec.decode(mode, raw)
        observation = codec.feedback(mode, decoded)
        index = len(payloads)
        payloads.append({"mode": mode, "raw": raw, "decoded": decoded,
                         "complete": codec.output_complete(mode, decoded),
                         "feedback": observation, "sha256": codec.digest(raw),
                         "head_sha256": codec.digest(tensor_words(head)),
                         "emission_public_state_f32_hex": tensor_words(h).hex(),
                         "model_head_argument_state_f32_hex": tensor_words(decoder_state).hex(),
                         "text_uses_encoder_memory": mode == 0})
        return index

    def node(h, remaining, key, current):
        complete = tuple(payloads[i]["complete"] for i in current)
        legal = legal_actions(requested, complete, remaining)
        codec.need(legal, "nonterminal public menu is nonempty")
        p = model.policy(h, remaining, mask)
        counts, normalized = integer_policy(p, legal)
        actual = (tensor_words(h), tensor_words(p), tuple(counts), legal, complete)
        previous = shared_public.setdefault(key, actual)
        codec.need(previous == actual, "same public history must have same legal actor")
        nodes.append({"public_history_sha256": public_digest(key),
                      "state_f32_hex": actual[0].hex(), "policy_f32_hex": actual[1].hex(),
                      "normalized_represented_probabilities": normalized,
                      "integer_counts": counts, "remaining_refines": remaining,
                      "legal_actions": list(legal), "completed_modalities": list(complete),
                      "encoder_memory_f32_sha256": codec.digest(c_words)})
        return counts, legal

    initial = [emission(h0, m, 0) for m in range(4)]
    k, root_legal = node(h0, 2, root_key, initial)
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
            ell, next_legal = node(h1, 1, key, current)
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
                             "legal_actions": list(next_legal),
                             "stop_leaf": stop_index, "refine_leaves": continuation})
    codec.need(len(payloads) == 76 and len(nodes) == 9 and len(leaves) == 73
               and sum(x["count"] for x in leaves) == 1024, "complete canonical tree")
    for leaf in leaves:
        complete = all(not requested[m] or payloads[i]["complete"]
                       for m, i in enumerate(leaf["payload_ids"]))
        leaf["structural_complete"] = complete
        leaf["terminal_status"] = ("complete" if complete else
                                   "horizon_failure" if leaf["depth"] == 2 else "illegal_stop")
        codec.need(leaf["depth"] == 2 or not leaf["count"] or complete,
                   "positive STOP requires all requested content complete")
    codec.need(tensor_words(c) == c_words, "persistent encoder memory final equality")
    return {"decoder_route": "text-initial-memory-v1",
            "encoder_memory": {"f32_hex": c_words.hex(), "sha256": codec.digest(c_words),
                               "source": "same tree model.initial output before actions",
                               "policy_reads_memory_as_extra_feature": False},
            "root_key": root_key, "root_legal_actions": root_legal,
            "requested_modalities": requested, "payloads": payloads, "nodes": nodes,
            "leaves": leaves, "branches": branches}



def text_memory_tree_record(tree):
    codec.need(tree["decoder_route"] == "text-initial-memory-v1", "explicit text-memory route")
    record = tree_record(tree)
    record["schema"] = "neural-media-actual-tree-text-initial-memory-v1"
    record["decoder_route"] = tree["decoder_route"]
    record["encoder_memory"] = dict(tree["encoder_memory"])
    record["markov_state"] = "persistent encoder c plus current public h; actor uses original h only"
    record["memory_is_not_a_cached_head_or_payload"] = True
    record["head_argument_is_before_innovation"] = True
    for actual, saved in zip(tree["payloads"], record["payloads"]):
        for name in ("emission_public_state_f32_hex", "model_head_argument_state_f32_hex",
                     "text_uses_encoder_memory"):
            saved[name] = actual[name]
    return record


# Separate policy profile. All preceding 474 lines retain their original bytes.
from promise_event_adapter import EpisodePolicyAdapter, PROFILE as EPISODE_PROFILE


@torch.no_grad()
def build_tree_episode_column(model, embedding, mask, adapter, source_result,
                              shared_reference, shared_counts):
    # Targets, context labels, promises and hidden chance signs are not adapter inputs.
    codec.need(type(adapter) is EpisodePolicyAdapter, "fixed episode adapter")
    payloads, nodes, leaves, branches, events = [], [], [], [], []
    h0 = model.initial(embedding, mask)
    c = h0.detach().clone()
    c_words = tensor_words(c)
    codec.need(len(c_words) == 64 and bool(torch.isfinite(c).all()), "finite persistent encoder memory")
    requested = tuple(bool(v) for v in mask.tolist())
    root_key = (tensor_words(h0), tensor_words(mask))

    def output(index):
        p = payloads[index]
        return (p["mode"], p["raw"], p["decoded"][0], p["decoded"][2], p["complete"])

    def event(kind, before, after, current, history, action=None, parent_action=None):
        meta = adapter.metadata(after)
        public = adapter.public_view(after)
        codec.need(meta["public_view"] == public, "one actual public evaluator view")
        record = {k: meta[k] for k in (
            "profile", "plan_id", "domain", "private_column_id", "phase",
            "remaining_refines", "pending_action", "public_event_schema",
            "public_event_sha256", "preaction_source_outcome", "preaction_source_call_cap")}
        record.update({"kind": kind, "before_phase": None if before is None else before.phase,
                       "before_public_event_sha256": None if before is None else
                           codec.digest(before.event_frame),
                       "action": action, "parent_action_event": parent_action,
                       "initial_payload_ids": [0, 1, 2, 3],
                       "history_action_payload_ids": [list(v) for v in history],
                       "current_payload_ids": list(current),
                       "terminal_kind": ("STOP" if action == 4 else "BUDGET_EXHAUSTED")
                           if kind == "TERMINAL" else None,
                       "promise_value": public["promise_value"],
                        "promise_intervals": public["promise_intervals"],
                        "public_view": public, "record_visibility": "private_audit_only",
                       "private_column_promise": meta["private_column_promise"],
                       "promise_process_id": meta["promise_process_id"],
                       "promise_family_id": meta["promise_family_id"],
                       "evaluator_information": public["evaluator_information"],
                       "column_revealed_to_evaluator": public["column_revealed_to_evaluator"],
                       "evaluator_posterior": public["evaluator_posterior"],
                       "recursive_value_intervals": public["recursive_value_intervals"],
                       "terminal_truth_observed": False,
                       "promise_value_not_yet_installed": False})
        events.append(record)
        return len(events) - 1

    def emission(h, mode, sigma):
        codec.need(tensor_words(c) == c_words, "persistent encoder memory unchanged")
        decoder_state = c if mode == 0 else h
        head = model.head(decoder_state, mode, sigma)
        codec.need(bool(torch.isfinite(head).all()), "finite actual head")
        values = codec.utf8_tokens((head[i].tolist() for i in range(64))) if mode == 0 else head.tolist()
        raw = codec.emit(mode, values)
        decoded = codec.decode(mode, raw)
        observation = codec.feedback(mode, decoded)
        index = len(payloads)
        payloads.append({"mode": mode, "raw": raw, "decoded": decoded,
                         "complete": codec.output_complete(mode, decoded),
                         "feedback": observation, "sha256": codec.digest(raw),
                         "head_sha256": codec.digest(tensor_words(head)),
                         "emission_public_state_f32_hex": tensor_words(h).hex(),
                         "model_head_argument_state_f32_hex": tensor_words(decoder_state).hex(),
                         "text_uses_encoder_memory": mode == 0})
        return index


    def node(h, remaining, key, current, state, observed_event):
        complete = tuple(payloads[i]["complete"] for i in current)
        legal = legal_actions(requested, complete, remaining)
        codec.need(legal, "nonterminal public menu is nonempty")
        # Original NN call is a reference observation, never the operative column counts.
        p = model.policy(h, remaining, mask)
        reference_counts, reference_probabilities = integer_policy(p, legal)
        actual = (tensor_words(h), tensor_words(p), tuple(reference_counts), legal, complete)
        previous = shared_reference.setdefault(key, actual)
        codec.need(previous == actual, "same public history has same reference NN actor")
        counts = adapter.counts(state, actual[0], remaining, tensor_words(mask), complete, legal)
        meta = adapter.metadata(state)
        actor_key = state.public_key if adapter.domain == "public_history" else state.feature_key
        control_key = (meta["plan_id"], adapter.domain, meta["private_column_id"], actor_key)
        old_counts = shared_counts.setdefault(control_key, counts)
        codec.need(old_counts == counts, "one column and observation have one count row")
        nodes.append({"public_history_sha256": public_digest(key),
                      "state_f32_hex": actual[0].hex(),
                      "reference_policy_f32_hex": actual[1].hex(),
                      "reference_normalized_probabilities": reference_probabilities,
                      "reference_integer_counts": reference_counts,
                      "policy_source": "persistent_episode_column",
                      "integer_counts": list(counts),
                      "exact_action_probabilities": [pair(F(v, 16)) for v in counts],
                      "remaining_refines": remaining, "legal_actions": list(legal),
                      "completed_modalities": list(complete),
                      "encoder_memory_f32_sha256": codec.digest(c_words),
                      "actor_feature_key_hex": state.feature_key,
                      "private_column_id": meta["private_column_id"],
                      "observation_event": observed_event,
                      "action_events": [None] * 5})
        return counts, legal, len(nodes) - 1

    def action_state(state, h, remaining, current, history, action, node_index):
        complete = tuple(payloads[i]["complete"] for i in current)
        legal = legal_actions(requested, complete, remaining)
        pending = adapter.branch(state, tensor_words(h), remaining, tensor_words(mask),
                                 complete, legal, action)
        index = event("ACTION", state, pending, current, history, action)
        nodes[node_index]["action_events"][action] = index
        return pending, index

    def terminal(pending, current, history, action, action_event, last,
                 count, depth, audit_path):
        done = adapter.observe_terminal(pending, tuple(output(i) for i in current),
                                        None if last is None else output(last))
        index = event("TERMINAL", pending, done, current, history, action, action_event)
        leaves.append({"payload_ids": list(current), "count": count, "depth": depth,
                       "path": audit_path, "path_is_hidden_enumeration_not_observation": True,
                       "terminal_event": index})
        return len(leaves) - 1

    initial = [emission(h0, m, 0) for m in range(4)]
    root_state = adapter.begin(tensor_words(h0), tensor_words(mask),
                               tuple(output(i) for i in initial), source_result)
    begin_event = event("BEGIN", None, root_state, initial, ())
    k, root_legal, root_node = node(h0, 2, root_key, initial, root_state, begin_event)
    pending, act_event = action_state(root_state, h0, 2, initial, (), 4, root_node)
    terminal(pending, initial, (), 4, act_event, None, 64*k[4], 0, ["STOP"])
    for a in range(4):
        first_pending, first_action_event = action_state(
            root_state, h0, 2, initial, (), a, root_node)
        for s in (-1, 1):
            first = emission(h0, a, s)
            current = list(initial)
            current[a] = first
            observation = h0.new_tensor(payloads[first]["feedback"])
            h1 = model.advance(h0, a, observation, 1, mask)
            key = root_key + (a, payloads[first]["raw"])
            history = ((a, first),)
            child_state = adapter.observe(first_pending, tensor_words(h1),
                                          tensor_words(mask), output(first))
            observed_event = event("OBSERVE", first_pending, child_state, current,
                                   history, a, first_action_event)
            ell, next_legal, child_node = node(h1, 1, key, current, child_state, observed_event)
            pending, act_event = action_state(child_state, h1, 1, current, history, 4, child_node)
            stop_index = terminal(pending, current, history, 4, act_event, None,
                                  2*k[a]*ell[4], 1, [a, s, "STOP"])
            continuation = []
            for b in range(4):
                last_pending, last_action_event = action_state(
                    child_state, h1, 1, current, history, b, child_node)
                indices = []
                for t in (-1, 1):
                    last = emission(h1, b, t)
                    final_media = list(current)
                    final_media[b] = last
                    indices.append(terminal(last_pending, final_media, history + ((b, last),),
                                            b, last_action_event, last, k[a]*ell[b],
                                            2, [a, s, b, t]))
                continuation.append(indices)
            branches.append({"first_action": a, "public_key": key,
                             "legal_actions": list(next_legal), "policy_node": child_node,
                             "first_payload_id": first, "observation_event": observed_event,
                             "stop_leaf": stop_index, "refine_leaves": continuation})
    codec.need(len(payloads) == 76 and len(nodes) == 9 and len(leaves) == 73
               and len(events) == 127 and sum(x["count"] for x in leaves) == 1024
               and all(all(type(v) is int for v in n["action_events"]) for n in nodes),
               "complete conditional-column tree and events")
    for leaf in leaves:
        complete = all(not requested[m] or payloads[i]["complete"]
                       for m, i in enumerate(leaf["payload_ids"]))
        leaf["structural_complete"] = complete
        leaf["terminal_status"] = ("complete" if complete else
                                   "horizon_failure" if leaf["depth"] == 2 else "illegal_stop")
        codec.need(leaf["depth"] == 2 or not leaf["count"] or complete,
                   "positive STOP requires all requested content complete")
    codec.need(tensor_words(c) == c_words, "persistent encoder memory final equality")
    return {"decoder_route": "text-initial-memory-v1", "policy_route": EPISODE_PROFILE,
            "encoder_memory": {"f32_hex": c_words.hex(), "sha256": codec.digest(c_words),
                               "source": "same tree model.initial output before actions",
                               "policy_reads_memory_as_extra_feature": False},
            "root_key": root_key, "root_legal_actions": root_legal,
            "requested_modalities": requested, "payloads": payloads, "nodes": nodes,
            "leaves": leaves, "branches": branches, "controller_events": events,
            "controller": adapter.metadata(root_state)}


def episode_column_tree_record(tree):
    codec.need(tree["policy_route"] == EPISODE_PROFILE, "explicit episode-column route")
    record = text_memory_tree_record(tree)
    record.update({"schema": "neural-media-episode-column-promise-tree-v2",
                   "policy_route": EPISODE_PROFILE, "controller": tree["controller"],
                   "markov_state": "encoder c/current h, complete public events and persistent private J; conditional-quality promises and recursive predictions are audit-only; operative counts retain the original declared domain",
                   "controller_events": tree["controller_events"],
                    "public_event_views": [e["public_view"] for e in tree["controller_events"]],
                    "record_visibility": "private_audit_only",
                    "evaluator_interface_field": "public_event_views",
                   "payloads_fully_saved": True, "payload_storage": "inline_raw_hex",
                   "root_mask_f32_hex": tensor_words_mask(tree),
                   "private_column_conditioned_law": True,
                   "public_observation_uses_full_framed_bytes": True,
                   "public_event_hash_is_only_an_index": True,
                   "phase_is_not_a_positive_time_utility_step": True,
                   "new_recursive_utility_evaluations": 0,
                   "new_entropy_calls": 0, "reference_policy_calls": 9,
                   "column_act_calls_for_enumeration": 45,
                   "economic_fee_schedule": {"startup_left": ["10", "64"],
                                             "first_generation_right": ["5", "64"],
                                             "second_generation_right": ["4", "64"]},
                   "physical_elapsed_time_measured": None,
                   "promise_values_installed": True,
                   "promise_is_saved_conditional_mean_not_terminal_truth": True})
    for actual, saved in zip(tree["payloads"], record["payloads"]):
        saved["raw_hex"] = actual["raw"].hex()
    decision_edges, physical_edges = [], []
    events = tree["controller_events"]
    for node in tree["nodes"]:
        for action, action_event in enumerate(node["action_events"]):
            decision_edges.append({"from_observation_event": node["observation_event"],
                                   "to_action_event": action_event, "action": action,
                                   "physical_probability": pair(F(node["integer_counts"][action], 16))})
            outcomes = [i for i, event in enumerate(events)
                        if event["parent_action_event"] == action_event]
            codec.need(len(outcomes) == (1 if action == 4 else 2),
                       "explicit_complete_action_conditional_outcomes")
            for outcome in outcomes:
                physical_edges.append({
                    "from_action_event": action_event, "to_observation_or_terminal_event": outcome,
                    "physical_probability": pair(F(1, len(outcomes))),
                    "action_step": "STOP" if action == 4 else "GENERATION",
                    "right_fee": ["0", "1"] if action == 4 else
                        (["5", "64"] if node["remaining_refines"] == 2 else ["4", "64"]),
                    "duration_seconds_measured": None})
    codec.need(len(decision_edges) == 45 and len(physical_edges) == 81,
               "complete_decision_and_physical_event_edges")
    record["event_graph"] = {
        "schema": "hepta.fixed677d.public-event-promise-graph.v2",
        "root_observation_event": 0, "conditional_on_private_column": True,
        "decision_edges": decision_edges, "physical_edges": physical_edges,
        "terminal_leaf_links": [{"terminal_event": leaf["terminal_event"], "leaf": i}
                                for i, leaf in enumerate(tree["leaves"])],
        "public_event_identity": "full typed framing reconstructed from raw payloads and descriptors",
        "canonical_event_indices_and_leaf_paths_are_not_public_observations": True,
        "phase_events_do_not_add_recursive_aggregation_or_physical_time": True,
        "terminal_values": "leaves contain separate gross quality, total fee, net reward and Q32",
        "unknown_or_exception_has_no_invented_terminal_payoff": True}
    return record


def tensor_words_mask(tree):
    # Kept as bytes from the actual root; no reconstruction from a hidden context ID.
    return tree["root_key"][1].hex()
