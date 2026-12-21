"""Static first-order, fixed-observation NDU proposal for the existing NeuralMedia.

The original model/tree/codecs/adjoint/bridge are unmodified. A ROOT-owned driver
must pin/import them, build the actual baseline train trees, freeze output bytes,
and only then load heldout data. This module has no entry-point or file writer.
No training, import or candidate execution occurred during preparation.

The differentiable target is explicitly a frozen-public-observation surrogate.
It preserves text-initial-memory routing and the baseline public partition.
Actual codec feedback, quantization and partition changes have no derivative
here. They must be regenerated and assessed after each full F32 checkpoint.
"""
import array
import copy
import hashlib
import math
import struct
import sys

import torch

import neural_media_codecs as codec
import neural_media_model as media
import neural_ndu_bridge as bridge
import recursive_ndu_adjoint as core

BASELINE_SHA256 = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
TRAIN_IDS = ("P06_02", "P09_01", "P14_03", "P08_25",
             "P15_11", "P16_02", "P12_05", "P22_105")
PROFILE_NAMES = ("mean", "recursive_mean_variance", "implicit_cubic_q8over9")
ARMS = ("mean", "implicit_cubic_q8over9")
STEP = 1 / 8


def require(ok, why):
    if not ok:
        raise ValueError(why)


def finite_tensor(value, label):
    require(bool(torch.isfinite(value).all()), label + " must be finite")


def profiles():
    return {
        "mean": core.Profile(),
        "recursive_mean_variance": core.Profile(alpha=0.25),
        "implicit_cubic_q8over9": core.Profile(alpha=0.25, beta=1.0, cubic=0.125, dt=0.125),
    }


def float64_words(value):
    require(value.device.type == "cpu" and value.dtype == torch.float64, "CPU F64 gradient storage")
    finite_tensor(value, "F64 gradient")
    words = array.array("d", value.detach().contiguous().view(-1).tolist())
    require(words.itemsize == 8, "eight-byte double storage")
    if sys.byteorder != "little":
        words.byteswap()
    return words.tobytes()


def trainable_checkpoint(raw, layout):
    """Explicitly unfreeze every original block; old loader freezes 115 policy words."""
    require(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == BASELINE_SHA256,
            "the same complete 677d baseline, not a policy-only file")
    model = media.from_checkpoint(raw, layout)
    require(not model.static and len(media.SHAPES) == 16, "original nonstatic 16-block model")
    for name, _shape in media.SHAPES:
        model.weights[name].requires_grad_(True)
    require(all(model.weights[name].requires_grad for name, _ in media.SHAPES),
            "all 827123 parameters trainable in both objective arms")
    require(sum(model.weights[name].numel() for name, _ in media.SHAPES) == 827123,
            "complete shared parameter count")
    rebuilt, rebuilt_layout = model.checkpoint()
    require(rebuilt == raw and rebuilt_layout == layout, "unfreezing changes no F32 word")
    return model


def admit_training_packets(packets):
    require(len(packets) == 8 and tuple(p["video_id"] for p in packets) == TRAIN_IDS,
            "fixed eight training participants in original order")
    for packet in packets:
        require(packet["split"] == "train", "heldout packets cannot enter this interface")
        embedding, mask = packet["embedding"], packet["mask"]
        require(embedding.dtype == mask.dtype == torch.float32
                and embedding.device.type == mask.device.type == "cpu"
                and tuple(embedding.shape) == (4, 768) and tuple(mask.shape) == (4,),
                "fixed preencoded F32 input/mask interface")
        finite_tensor(embedding, "preencoded embedding")
        require(not embedding.requires_grad and not mask.requires_grad
                and bool((mask == 1).all()), "frozen bank encoder and all four requested modalities")
        require(len(packet["targets"]) == 4 and all(target[0] for target in packet["targets"]),
                "valid training targets, used only in scoring")


def public_skeleton(tree):
    """Read a live, complete baseline tree; never merge nodes by latent similarity."""
    require(tree["decoder_route"] == "text-initial-memory-v1", "original persistent text-memory route")
    require(len(tree["payloads"]) == 76 and len(tree["nodes"]) == 9
            and len(tree["leaves"]) == 73 and len(tree["branches"]) == 8,
            "complete baseline physical catalog")
    require(tree["requested_modalities"] == (True, True, True, True)
            and tuple(tree["root_legal_actions"]) == tuple(range(5)), "original full legal root menu")
    require(all(leaf["structural_complete"] for leaf in tree["leaves"]),
            "baseline contains no structural failure")
    require(all(tuple(node["legal_actions"]) == tuple(range(5)) for node in tree["nodes"]),
            "baseline all-five-action actor menus")
    groups, observations, public_to_actor = {}, [], {}
    for n, branch in enumerate(tree["branches"]):
        action = n // 2
        stop = 1 + 9 * n
        require(branch["first_action"] == action and branch["stop_leaf"] == stop
                and branch["refine_leaves"] == [[stop + 1 + 2 * b, stop + 2 + 2 * b] for b in range(4)],
                "canonical branch/leaf indices")
        first_payload = tree["leaves"][stop]["payload_ids"][action]
        payload = tree["payloads"][first_payload]
        key = branch["public_key"]
        require(key == tree["root_key"] + (action, payload["raw"]), "actual public output bytes")
        observation = tuple(payload["feedback"])
        require(len(observation) == 16 and all(math.isfinite(x) for x in observation),
                "finite actual public feedback")
        observations.append(observation)
        groups.setdefault(key, []).extend(range(stop, stop + 9))
        node = tree["nodes"][1 + n]
        signature = (node["state_f32_hex"], node["policy_f32_hex"],
                     tuple(node["legal_actions"]), tuple(node["completed_modalities"]))
        require(public_to_actor.setdefault(key, signature) == signature, "same public history, same actor")
    groups = tuple(tuple(indices) for indices in groups.values())
    require(len(groups) == 7 and sorted(i for group in groups for i in group) == list(range(1, 73)),
            "the existing baseline seven public groups, before any generator update")
    return groups, tuple(observations)



def compact_training_reference(tree):
    """Retain the exact fields used by soft_graph after archiving the actual tree.

    The ROOT driver must save all real media bytes and actual scores first.
    Decoded sample arrays are then unnecessary for the differentiable bridge.
    Full public-key bytes stay in memory; publication may use length+SHA.
    """
    public_skeleton(tree)
    first = {tree["leaves"][branch["stop_leaf"]]["payload_ids"][branch["first_action"]]
             for branch in tree["branches"]}
    payloads = []
    for index, payload in enumerate(tree["payloads"]):
        item = {"mode": payload["mode"], "head_sha256": payload["head_sha256"]}
        if index in first:
            item.update(raw=payload["raw"], feedback=list(payload["feedback"]))
        payloads.append(item)
    return {
        "decoder_route": tree["decoder_route"], "requested_modalities": tree["requested_modalities"],
        "root_legal_actions": tree["root_legal_actions"], "root_key": tree["root_key"],
        "nodes": [dict(node) for node in tree["nodes"]], "payloads": payloads,
        "leaves": [{"payload_ids": list(leaf["payload_ids"]),
                    "structural_complete": leaf["structural_complete"]} for leaf in tree["leaves"]],
        "branches": [dict(branch) for branch in tree["branches"]],
    }


def graph_spec(groups, profile):
    terminals = tuple("leaf_" + str(i) for i in range(73))
    branches = tuple(
        bridge.BranchSpec("public_" + str(g), tuple(terminals[i] for i in group), profile)
        for g, group in enumerate(groups)
    )
    root = bridge.BranchSpec("root", (terminals[0],) + tuple(branch.name for branch in branches), profile)
    return bridge.GraphSpec(terminals, branches + (root,), "root")


def soft_graph(model, packet, baseline, check, progress):
    """All 76 heads remain attached to one theta; observations are explicit constants.

    Baseline head/state/policy word commitments are checked using already needed
    forward outputs. No extra model call is used for these identity comparisons.
    Targets never enter initial(), advance(), policy(), a public key, or feedback.
    """
    groups, observations = public_skeleton(baseline)
    counters = {"initial": 0, "advance": 0, "policy": 0, "head": 0,
                "soft_quality": 0, "head_commitments": 0, "state_policy_commitments": 0}
    progress["current_forward_counters"] = counters
    progress["operation"] = "initial"
    check()
    h0 = model.initial(packet["embedding"], packet["mask"])
    counters["initial"] += 1
    require(media.tensor_words(h0).hex() == baseline["nodes"][0]["state_f32_hex"],
            "baseline actual initial state from the same preencoded input")
    cursor, terminal_seen = 0, 0

    def emission(state, mode, sigma):
        nonlocal cursor
        check()
        progress["operation"] = "head:" + str(cursor)
        decoder_state = h0 if mode == 0 else state
        raw = model.head(decoder_state, mode, sigma)
        counters["head"] += 1
        finite_tensor(raw, "soft raw head")
        payload = baseline["payloads"][cursor]
        require(payload["mode"] == mode and
                hashlib.sha256(media.tensor_words(raw)).hexdigest() == payload["head_sha256"],
                "same baseline actual F32 head, including initial-memory text routing")
        counters["head_commitments"] += 1
        cursor += 1
        quality = media.soft_quality(mode, raw, packet["targets"][mode]).double()
        counters["soft_quality"] += 1
        finite_tensor(quality, "soft quality")
        require(quality.numel() == 1 and 0 <= float(quality.detach()) <= 1, "soft quality domain")
        return quality

    def policy(state, remaining, node_index):
        check()
        progress["operation"] = "policy:" + str(node_index)
        p = model.policy(state, remaining, packet["mask"])
        counters["policy"] += 1
        finite_tensor(p, "policy probability words")
        node = baseline["nodes"][node_index]
        require(media.tensor_words(state).hex() == node["state_f32_hex"]
                and media.tensor_words(p).hex() == node["policy_f32_hex"],
                "baseline actual state/policy word equality")
        counters["state_policy_commitments"] += 1
        require(tuple(p.shape) == (5,) and bool((p > 0).all()), "five positive actor probabilities")
        p = p.double()
        normalized = p / p.sum()
        q = (1 + 11 * normalized) / 16
        finite_tensor(q, "continuous floor-mixture law")
        return q

    def terminal(qualities, depth):
        nonlocal terminal_seen
        values = torch.stack(qualities)
        value = values.sum() / 8 + values.min() / 2 - float(codec.fee(depth))
        finite_tensor(value, "soft net terminal payoff")
        actual = float(value.detach())
        progress["last_terminal_domain_check"] = {
            "leaf": terminal_seen, "depth": depth, "soft_qualities": [float(v.detach()) for v in qualities],
            "fee": str(codec.fee(depth)), "net_value": actual,
            "net_value_f64_hex": struct.pack("<d", actual).hex(), "in_original_domain": 0 <= actual <= 1}
        require(0 <= actual <= 1, "soft net payoff outside original [0,1]; no clip")
        terminal_seen += 1
        return value

    initial = [emission(h0, mode, 0) for mode in range(4)]
    q0 = policy(h0, 2, 0)
    terminals, masses = [terminal(initial, 0)], [q0[4]]
    quality_ties = 1 if sum(float(q.detach()) == min(float(x.detach()) for x in initial) for q in initial) > 1 else 0
    for n in range(8):
        action, sigma = n // 2, (-1 if n % 2 == 0 else 1)
        current = list(initial)
        current[action] = emission(h0, action, sigma)
        check()
        progress["operation"] = "advance:" + str(n)
        observation = h0.new_tensor(observations[n])
        h1 = model.advance(h0, action, observation, 1, packet["mask"])
        counters["advance"] += 1
        q1 = policy(h1, 1, 1 + n)
        reach = q0[action] / 2
        terminals.append(terminal(current, 1))
        masses.append(reach * q1[4])
        values = [float(x.detach()) for x in current]
        quality_ties += int(values.count(min(values)) > 1)
        for second in range(4):
            for innovation in (-1, 1):
                changed = list(current)
                changed[second] = emission(h1, second, innovation)
                terminals.append(terminal(changed, 2))
                masses.append(reach * q1[second] / 2)
                values = [float(x.detach()) for x in changed]
                quality_ties += int(values.count(min(values)) > 1)
    require(cursor == 76 and len(terminals) == len(masses) == 73, "all fixed heads/leaves used")
    phi, mu = torch.stack(terminals), torch.stack(masses)
    edge_items = [mu[i] for group in groups for i in group]
    edge_items += [mu[0]] + [mu[list(group)].sum() for group in groups]
    weights = torch.stack(edge_items)
    require(tuple(phi.shape) == (73,) and tuple(weights.shape) == (80,)
            and phi.dtype == weights.dtype == torch.float64
            and phi.requires_grad and weights.requires_grad, "attached terminal/raw-weight tensors")
    require(counters == {"initial": 1, "advance": 8, "policy": 9, "head": 76,
                         "soft_quality": 76, "head_commitments": 76,
                         "state_policy_commitments": 9}, "complete soft forward schedule")
    return phi, weights, groups, {"counters": counters, "minimum_quality_tie_leaves": quality_ties,
                                  "frozen_public_feedback": True,
                                  "feedback_gradient_included": False,
                                  "actual_serialized_objective_gradient": False}


def exact_parameter_edit(before, after):
    """Exact F32-word edit norm in units 2^-149; no proposed norm guarantee."""
    require(len(before) == len(after) == 4 * media.PARAMETERS, "complete parameter edit")
    squared, changed, offset, blocks = 0, 0, 0, []
    for name, shape in media.SHAPES:
        size = 4 * math.prod(shape)
        block_squared, block_changed = 0, 0
        for old, new in zip(struct.iter_unpack("<I", before[offset:offset + size]),
                            struct.iter_unpack("<I", after[offset:offset + size])):
            delta = media.f32_units(new[0]) - media.f32_units(old[0])
            block_squared += delta * delta
            block_changed += int(old[0] != new[0])
        blocks.append({"name": name, "parameter_words": size // 4,
                       "changed_words": block_changed,
                       "squared_edit_units_2pow_minus298": str(block_squared)})
        squared += block_squared
        changed += block_changed
        offset += size
    require(offset == len(before), "all parameter blocks compared exactly")
    return {"changed_parameter_words": changed, "squared_edit_units_2pow_minus298": str(squared),
            "squared_edit_denominator": str(1 << 298), "blocks": blocks,
            "nominal_step_radius_is_pre_F32": True}


def propose_fixed_pair(model, training_packets, baseline_trees, *, check, progress):
    """Two equal one-step proposals from one shared forward graph per train context.

    No old exponential propose(), text repair, line search, heldout read or RNG.
    Context gradients accumulate in F64 in fixed order. Mean and NDU use the
    same 16 parameter blocks, initial bytes, step and projection. Both full
    checkpoint results are returned; this function never selects or adopts.
    The caller owns progress and can retain a real prefix after an exception.
    """
    require(type(progress) is dict and not progress, "fresh caller-owned progress record")
    progress["stage"] = "admit_training"
    admit_training_packets(training_packets)
    require(len(baseline_trees) == 8, "all actual baseline training trees")
    require(len({tree["root_key"] for tree in baseline_trees}) == 8,
            "original eight distinct public roots for contextwise recursive training")
    parameter_names = tuple(name for name, _ in media.SHAPES)
    parameters = tuple(model.weights[name] for name in parameter_names)
    require(not model.static and len(parameters) == 16
            and sum(p.numel() for p in parameters) == 827123
            and all(p.requires_grad and p.dtype == torch.float32 and p.device.type == "cpu"
                    for p in parameters), "explicit all-block full-theta proposal")
    before, baseline_layout = model.checkpoint()
    require(hashlib.sha256(before).hexdigest() == BASELINE_SHA256, "same complete fixed baseline")
    accumulated = {arm: [torch.zeros_like(p, dtype=torch.float64) for p in parameters] for arm in ARMS}
    records, total = [], {"initial": 0, "advance": 0, "policy": 0, "head": 0,
                          "soft_quality": 0, "core_graph_evaluations": 0, "Torch_VJP_calls": 0}
    progress["completed_contexts"], progress["counters"] = records, total
    profile_menu = profiles()
    for context, (packet, baseline) in enumerate(zip(training_packets, baseline_trees)):
        check()
        progress.update(stage="soft_graph", current_context=context)
        phi, weights, groups, forward = soft_graph(model, packet, baseline, check, progress)
        for key in ("initial", "advance", "policy", "head", "soft_quality"):
            total[key] += forward["counters"][key]
        values, edge_values = phi.detach().tolist(), weights.detach().tolist()
        bounds = {}
        record = {"context": context, "video_id": packet["video_id"], "split": "train",
                  "forward": forward, "terminal_values": values, "raw_weights": edge_values,
                  "public_groups_leaf_indices": [list(group) for group in groups],
                  "profiles": {}, "VJP": {}, "complete": False}
        records.append(record)
        for name in PROFILE_NAMES:
            check()
            progress.update(stage="recursive_adjoint", current_profile=name)
            bound = bridge.evaluate_outputs(graph_spec(groups, profile_menu[name]), values, edge_values)
            total["core_graph_evaluations"] += 1
            require(all(math.isfinite(v) for v in
                        (bound.value, bound.max_implicit_residual, *bound.terminal_gradient,
                         *bound.edge_weight_gradient)), "finite fixed-profile recursive adjoint")
            bounds[name] = bound
            record["profiles"][name] = {
                "value": bound.value, "value_f64_hex": struct.pack("<d", bound.value).hex(),
                "terminal_cotangent": list(bound.terminal_gradient),
                "raw_weight_cotangent": list(bound.edge_weight_gradient),
                "max_implicit_residual": bound.max_implicit_residual,
                "profile_gradient_unused_and_unlearned": True,
            }
        for index, arm in enumerate(ARMS):
            check()
            progress.update(stage="Torch_VJP", current_arm=arm)
            bound = bounds[arm]
            terminal_cotangent = phi.new_tensor(bound.terminal_gradient)
            weight_cotangent = weights.new_tensor(bound.edge_weight_gradient)
            finite_tensor(terminal_cotangent, "terminal VJP coefficient")
            finite_tensor(weight_cotangent, "raw-weight VJP coefficient")
            gradients = torch.autograd.grad(
                outputs=(phi, weights), inputs=parameters,
                grad_outputs=(terminal_cotangent, weight_cotangent),
                retain_graph=index == 0, create_graph=False, allow_unused=False,
            )
            total["Torch_VJP_calls"] += 1
            require(len(gradients) == 16, "all shared blocks returned from one VJP")
            blocks = []
            with torch.no_grad():
                for block, (name, parameter, gradient) in enumerate(zip(parameter_names, parameters, gradients)):
                    require(tuple(gradient.shape) == tuple(parameter.shape)
                            and gradient.dtype == torch.float32 and gradient.device.type == "cpu",
                            "same complete parameter ordering and F32 VJP")
                    finite_tensor(gradient, "actual model parameter gradient")
                    raw = media.tensor_words(gradient)
                    accumulated[arm][block].add_(gradient.double())
                    finite_tensor(accumulated[arm][block], "ordered F64 gradient accumulation")
                    blocks.append({"name": name, "shape": list(gradient.shape), "bytes": len(raw),
                                   "sha256": hashlib.sha256(raw).hexdigest()})
            record["VJP"][arm] = {"blocks": blocks, "create_graph": False,
                                  "all_parameters_shared_across_nodes": True}
            del gradients
        record["complete"] = True
        del bounds, phi, weights, terminal_cotangent, weight_cotangent
    require(total == {"initial": 8, "advance": 64, "policy": 72, "head": 608,
                      "soft_quality": 608, "core_graph_evaluations": 24, "Torch_VJP_calls": 16},
            "same complete forward and VJP menu for both objectives")
    require(model.checkpoint() == (before, baseline_layout), "gradient evaluation did not mutate baseline")
    candidates = {}
    progress["completed_candidates"] = {}
    for arm in ARMS:
        check()
        progress.update(stage="one_projected_step", current_arm=arm)
        with torch.no_grad():
            gradient = [value / 8 for value in accumulated[arm]]
            squared_parts = [float((value * value).sum()) for value in gradient]
            require(all(math.isfinite(value) and value >= 0 for value in squared_parts), "finite gradient squares")
            squared = math.fsum(squared_parts)
            require(math.isfinite(squared) and squared >= 0, "finite complete gradient norm")
            norm = math.sqrt(squared)
            scale = STEP / max(1.0, norm)
            candidate = copy.deepcopy(model)
            for name, direction in zip(parameter_names, gradient):
                updated = (candidate.weights[name].double() + scale * direction).clamp(-4, 4)
                finite_tensor(updated, "projected F64 proposal")
                candidate.weights[name].copy_(updated.to(dtype=torch.float32))
            raw, layout = candidate.checkpoint()
            gradient_parts, gradient_layout, offset = [], [], 0
            for (name, shape), value in zip(media.SHAPES, gradient):
                block_words = float64_words(value)
                gradient_parts.append(block_words)
                gradient_layout.append({"name": name, "shape": list(shape), "dtype": "f64le",
                                        "offset": offset, "bytes": len(block_words)})
                offset += len(block_words)
            gradient_raw = b"".join(gradient_parts)
            require(len(gradient_raw) == 8 * media.PARAMETERS, "complete F64 accumulated gradient bytes")
            edit = exact_parameter_edit(before, raw)
        record = {
            "objective": arm, "baseline_sha256": BASELINE_SHA256,
            "checkpoint_sha256": hashlib.sha256(raw).hexdigest(),
            "checkpoint_bytes": len(raw), "parameters": 827123, "trainable_blocks": list(parameter_names),
            "gradient_f64le_sha256": hashlib.sha256(gradient_raw).hexdigest(),
            "gradient_f64le_bytes": len(gradient_raw), "gradient_layout": gradient_layout,
            "gradient_l2": norm, "scale": scale, "nominal_step": "1/8",
            "nominal_norm_cap": "1", "parameter_projection": ["-4", "4"],
            "gradient_ascent": True, "fixed_steps": 1, "post_step_repairs": 0,
            "shared_forward_with_other_arm": True, "gradient_accumulation": "F32 VJP -> F64 ordered sum / 8",
            "exact_f32_edit": edit, "selected_or_adopted": False,
        }
        candidates[arm] = {"model": candidate, "checkpoint_bytes": raw, "checkpoint_layout": layout,
                           "gradient_f64le": gradient_raw, "record": record}
        progress["completed_candidates"][arm] = record
    progress["stage"] = "pair_complete_pending_actual_acceptance"
    return {
        "schema": "neural-media-shared-theta-frozen-public-recursive-ndu-proposal-pair.v1",
        "baseline_sha256": BASELINE_SHA256, "baseline_layout": baseline_layout,
        "candidates": candidates, "training_records": records, "counters": total,
        "pre_step_global_values": {
            name: math.fsum(row["profiles"][name]["value"] for row in records) / 8
            for name in PROFILE_NAMES
        },
        "preencoded_backbone_frozen": True, "actual_encoder_forward_calls": 0,
        "full_adapter_flow_heads_policy_trainable": True,
        "frozen_public_observation_surrogate": True, "codec_or_partition_derivative": False,
        "actual_serialized_objective_gradient": False, "higher_order_gradient": False,
        "heldout_used": False, "actual_quality_or_deployment_acceptance": False,
    }
