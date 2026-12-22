"""Target-free selected-path inference for the frozen original NeuralMedia semantics.
No target, context ID, evaluator or future payload is a selection input.
Caller-supplied uniform words support replay; this source creates no RNG or model.
"""
import hashlib
from fractions import Fraction as F
from dynamic_policy_event_core import probabilities, hamilton16, fine64_weights, fine64_action

def need(ok, why):
    if not ok:
        raise ValueError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def choose_action(raw, word, law):
    need(type(word) is int and 0 <= word < 1 << 64, "supplied independent uniform uint64")
    p = probabilities(raw)
    counts = hamilton16(p)
    if law == "legacy_hamilton16":
        slot, end = word & 15, 0
        for a, mass in enumerate(counts):
            end += mass
            if slot < end:
                return a, counts, {"law": law, "selected_slot": slot,
                                   "action_mass": [str(mass), "16"]}
        raise AssertionError("complete sixteen-slot law")
    need(law == "fine64_explicit_v1", "no silent change of physical policy law")
    weights, certificate = fine64_weights(p)
    a = fine64_action(weights, word)
    return a, counts, {"law": law, "selected_word": str(word),
                      "action_mass": [str(weights[a]), str(1 << 64)],
                      "fine64_certificate": certificate}

def generate_path(model, embedding, mask, uniform_words, torch, media, codec,
                  checkpoint_sha256, law="legacy_hamilton16"):
    """One actually selected path, not the full counterfactual generation tree.
    Word positions are root action, first innovation, child action, last innovation.
    Probabilistic claims require externally independent uniform words; fixed words
    support deterministic replay only. The caller admits the checkpoint and APIs.
    """
    need(type(checkpoint_sha256) is str and len(checkpoint_sha256) == 64,
         "externally admitted whole checkpoint identity")
    need(tuple(mask.shape) == (4,) and mask.tolist() == [1.0]*4,
         "same current all-four-requested complete protocol")
    need(len(uniform_words) == 4 and all(type(w) is int and 0 <= w < 1 << 64 for w in uniform_words),
         "four fixed independent-word positions")
    need(law in ("legacy_hamilton16", "fine64_explicit_v1"), "explicit law version")
    calls = {"model_initial": 0, "model_advance": 0, "model_policy": 0, "model_head": 0,
             "codec_emit": 0, "codec_decode": 0, "codec_feedback": 0, "codec_quality": 0}
    emissions, actors, used = [], [], []
    def counted(key, function, *args):
        calls[key] += 1
        return function(*args)
    need(torch.is_inference_mode_enabled(),
         "explicit actual N7 I100 wrapper: outer inference_mode plus original inner no_grad")
    with torch.no_grad():
        h = counted("model_initial", model.initial, embedding, mask)
        memory = h.detach().clone()
        memory_raw = media.tensor_words(memory)
        initial_raw = media.tensor_words(h)
        def emit(state, mode, sigma):
            need(media.tensor_words(memory) == memory_raw, "persistent encoder memory unchanged")
            decoder_state = memory if mode == 0 else state
            head = counted("model_head", model.head, decoder_state, mode, sigma)
            need(bool(torch.isfinite(head).all()), "actual finite head")
            values = codec.utf8_tokens((head[i].tolist() for i in range(64))) if mode == 0 else head.tolist()
            raw = counted("codec_emit", codec.emit, mode, values)
            decoded = counted("codec_decode", codec.decode, mode, raw)
            feedback = counted("codec_feedback", codec.feedback, mode, decoded)
            item = {"mode": mode, "innovation": sigma, "raw": raw,
                    "head_f32_sha256": sha(media.tensor_words(head)),
                    "emission_state_f32_hex": media.tensor_words(state).hex(),
                    "head_argument_f32_hex": media.tensor_words(decoder_state).hex(),
                    "complete": codec.output_complete(mode, decoded), "feedback": feedback}
            need(item["complete"], "same original complete-output protocol")
            emissions.append(item)
            return item
        current = [emit(h, mode, 0) for mode in range(4)]
        path, depth, first_branch = [], 0, None
        for stage, remaining in enumerate((2, 1)):
            state_raw = media.tensor_words(h)
            p = counted("model_policy", model.policy, h, remaining, mask)
            raw = media.tensor_words(p)
            action_index = 0 if stage == 0 else 2
            used.append(action_index)
            action, counts, law_record = choose_action(raw, uniform_words[action_index], law)
            actors.append({"state_f32_hex": state_raw.hex(), "remaining_refines": remaining,
                           "policy_f32_hex": raw.hex(), "integer_counts": list(counts),
                           "chosen_action": action, "law_record": law_record})
            if action == 4:
                path.append("STOP")
                break
            innovation_index = 1 if stage == 0 else 3
            used.append(innovation_index)
            sigma = 1 if uniform_words[innovation_index] & 1 else -1
            output = emit(h, action, sigma)
            current[action] = output
            path.extend((action, sigma))
            depth += 1
            if stage == 0:
                first_branch = 2*action+int(sigma == 1)
                h = counted("model_advance", model.advance, h, action,
                            h.new_tensor(output["feedback"]), 1, mask)
        need(depth <= 2 and len(current) == 4 and all(p["complete"] for p in current),
             "whole selected path completes the original requested outputs")
        leaf_index = 0 if depth == 0 else 1+9*first_branch
        if depth == 2:
            leaf_index += 1+2*path[2]+int(path[3] == 1)
        expected = {"model_initial": 1, "model_advance": int(depth > 0),
                    "model_policy": 1+int(depth > 0), "model_head": 4+depth,
                    "codec_emit": 4+depth, "codec_decode": 4+depth,
                    "codec_feedback": 4+depth, "codec_quality": 0}
        need(calls == expected, "complete physical selected-path operation counts")
        return {"schema": "N8.target-free-path.v1", "checkpoint_sha256": checkpoint_sha256,
                "explicit_physical_law": law, "initial_state_f32_hex": initial_raw.hex(),
                "encoder_memory_f32_hex": memory_raw.hex(), "path": path, "depth": depth,
                "canonical_leaf_index": leaf_index, "current_payloads": current,
                "emissions": emissions, "actors": actors, "actual_calls": calls,
                "external_word_positions_used": used, "fee": codec.fee(depth),
                "target_or_evaluator_argument_received": False,
                "probabilistic_claim_requires_external_uniform_independent_words": True,
                "quality_or_generalization_claimed": False}

def verify_against_full_tree(trace, tree, media_members):
    """Whole selected raw outputs versus an independent current full-tree archive."""
    need(tree["checkpoint_sha256"] == trace["checkpoint_sha256"] and
         tree["decoder_route"] == "text-initial-memory-v1" and len(tree["leaves"]) == 73,
         "same whole checkpoint and full-tree route")
    leaf = tree["leaves"][trace["canonical_leaf_index"]]
    need(leaf["path"] == trace["path"] and leaf["depth"] == trace["depth"] and
         F(*map(int, leaf["fee"])) == trace["fee"], "same canonical path/depth/fee")
    node_indices = [0]
    if trace["depth"] > 0:
        node_indices.append(1+2*trace["path"][0]+int(trace["path"][1] == 1))
    need(len(node_indices) == len(trace["actors"]), "every actual actor call")
    for index, actual in zip(node_indices, trace["actors"]):
        expected = tree["policy_nodes"][index]
        for field in ("state_f32_hex", "remaining_refines", "policy_f32_hex", "integer_counts"):
            need(actual[field] == expected[field], "path actor equals independent full-tree actor")
    # Actual N7 uses outer inference_mode plus tree no_grad; all packets replay,
    # including an initial/first packet later overwritten by another refinement.
    emitted_indices = list(range(4))
    if trace["depth"] > 0:
        branch = 2*trace["path"][0]+int(trace["path"][1] == 1)
        emitted_indices.append(4+9*branch)
        if trace["depth"] == 2:
            emitted_indices.append(5+9*branch+2*trace["path"][2]+int(trace["path"][3] == 1))
    need(len(trace["emissions"]) == len(emitted_indices) == 4+trace["depth"],
         "all actual selected-path emissions, not only final surviving packets")
    for emission, index in zip(trace["emissions"], emitted_indices):
        stored, descriptor = tree["payload_storage"][index], tree["payloads"][index]
        need(emission["raw"] == media_members[stored["name"]] and
             len(emission["raw"]) == stored["bytes"] == descriptor["bytes"] and
             sha(emission["raw"]) == stored["sha256"] == descriptor["sha256"] and
             emission["head_f32_sha256"] == descriptor["head_f32_sha256"] and
             emission["emission_state_f32_hex"] == descriptor["emission_public_state_f32_hex"] and
             emission["head_argument_f32_hex"] == descriptor["model_head_argument_state_f32_hex"] and
             emission["complete"] == descriptor["structural_complete"] is True,
             "every emitted raw packet/head/state exactly replays the independent whole tree")
    for payload, index in zip(trace["current_payloads"], leaf["payload_ids"]):
        stored, descriptor = tree["payload_storage"][index], tree["payloads"][index]
        need(payload["raw"] == media_members[stored["name"]] and
             sha(payload["raw"]) == stored["sha256"] == descriptor["sha256"] and
             payload["head_f32_sha256"] == descriptor["head_f32_sha256"],
             "whole selected payload bytes and head commitments equal the actual full-tree leaf")
    need(trace["actual_calls"]["codec_quality"] == 0, "no target quality scoring inside inference")
    return {"schema": "N8.target-free-path-equivalence.v1", "passed": True,
            "whole_selected_payload_bytes_equal": True, "all_actor_words_equal": True,
            "all_emitted_payload_bytes_heads_and_states_equal": True,
            "actual_emissions_compared": len(emitted_indices),
            "target_or_evaluator_used_for_selection": False,
            "Monte_Carlo_distribution_or_speed_claimed": False}
