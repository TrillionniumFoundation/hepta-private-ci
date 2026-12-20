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

    def node(h, remaining, key, current, last_action=None, observed_feedback=None):
        complete = tuple(payloads[i]["complete"] for i in current)
        legal = legal_actions(requested, complete, remaining)
        codec.need(legal, "nonterminal public menu is nonempty")
        p = model.policy(h, remaining, mask, last_action, observed_feedback)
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
            ell, next_legal = node(h1, 1, key, current, a, observation)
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
