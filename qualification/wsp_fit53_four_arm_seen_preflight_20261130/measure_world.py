"""One existing world through the four-arm64 body and its unchanged serializer."""
import json
import time
import zlib
import paired_world as P
import world_journal as J
import frame_groups as G


def sections(current, work, budget):
    """Physical raw blobs; independent compressed sizes are not additive."""
    at = len(J.MAGIC); blobs = {}; checkpoint = None; frame_bytes = 0
    while at < len(current):
        header = current[at:at + J.HEADER.size]; kind, size = J.HEADER.unpack(header)
        payload = current[at + J.HEADER.size + 32:at + J.HEADER.size + 32 + size]
        if len(payload) != size or bytes.fromhex(J.digest(header + payload)) != current[at + J.HEADER.size:at + J.HEADER.size + 32]:
            raise ValueError("complete source CURRENT frame")
        if kind == b"B": blobs[J.digest(payload)] = payload
        elif kind == b"C": checkpoint = json.loads(payload); frame_bytes += len(payload)
        else: raise ValueError("source CURRENT frame kind")
        at += J.HEADER.size + 32 + size
    report = {}
    for name, ref in checkpoint["construction"].items():
        report["construction/" + name] = ref["$json"]
    for arm, arrays in checkpoint["prefix"]["raw"].items():
        for name, ref in arrays.items(): report[arm + "/" + name] = ref["$array"]["sha256"]
    for arm, ref in checkpoint["prefix"]["exact_certificates"].items(): report[arm + "/certificate"] = ref["$json"]
    cache = {}; result = {}
    for name, key in report.items():
        if key not in cache:
            budget(); raw = blobs[key]
            work["section_compressions_attempted"] = work.get("section_compressions_attempted", 0) + 1
            compressed = zlib.compress(raw, 6)
            cache[key] = dict(raw_bytes=len(raw), raw_sha256=key, separately_compressed_bytes=len(compressed))
            work["section_compressions_completed"] = work.get("section_compressions_completed", 0) + 1
        result[name] = cache[key]; budget()
    return dict(sections=result, distinct_blob_count=len(blobs), checkpoint_json_bytes=frame_bytes,
        raw_blob_bytes=sum(map(len, blobs.values())), sequence=checkpoint["sequence"],
        scope="JSON-ref bytes may reference separately retained blobs; individual compressed sizes are not a whole-world sum.")


def measure(root, graph, H_cached, base, heads, head_pins, world_cap, domain,
            ctx, vg, exact, dc, work, budget, write):
    start, cpu = time.monotonic(), time.process_time()
    before = dict(vg.WORK); prefix = {}; journal = None; groups = None
    old_graph = P.canonical(graph); old_hidden = H_cached.tobytes()
    public_pin = dict(bytes=len(P.canonical(graph["public"])), sha256=P.digest(P.canonical(graph["public"])))
    domains = []
    for candidate_domain in P.DOMAINS:
        try: P.public_contract(graph["public"], candidate_domain, seen_public_pin=public_pin); domains.append(candidate_domain)
        except ValueError: pass
    if domains != [domain]: raise ValueError("fixed original world must have the declared numeric support")
    def tick(key):
        work[key] = work.get(key, 0) + 1; budget()
    try:
        groups = G.Groups(root / "retained", work, budget)
        groups._event("MODEL_CONTEXT_STARTED", base_canonical_sha256=P.digest(P.canonical(base)), head_sha256=head_pins)
        tick("model_context_initializations_attempted"); policy = ctx.NumpyPolicy(base)
        work["model_context_initializations_completed"] = 1; groups._event("MODEL_CONTEXT_COMPLETED")
        journal = J.Journal(groups.root / "CURRENT_WORLD.bin", 0, graph["public"], work, budget)
        def checkpoint(stage):
            journal.register("observation_" + stage, dict(work=dict(work),
                original_work_delta={k: vg.WORK[k] - before[k] for k in before},
                original_arithmetic_audit=dict(ctx.arithmetic_audit)))
            journal.checkpoint(stage, None)
        journal.register("schedule", dict(index=0, fit=53, world_index=48,
            public=graph["public"], seen_fixture=True, fresh_entropy_calls=0))
        tick("graph_builds_attempted"); checkpoint("GRAPH_STARTED")
        built = vg.build(ctx, graph["public"], base, world_cap, budget)
        work["graph_builds_completed"] = 1; work["complete_states_constructed"] = len(built["states"])
        journal.register("original_build_return", built); checkpoint("GRAPH_RETURNED")
        normalized = dc.canonical(dc.serializable(built)).encode()
        work["graph_normalization_bytes"] = len(normalized)
        actual_graph = json.loads(normalized)
        journal.register("graph", actual_graph); checkpoint("GRAPH_COMPLETED")
        if normalized != old_graph: raise ValueError("rebuilt complete original graph bytes differ")
        tick("semantic_inputs_attempted"); checkpoint("FEATURES_STARTED")
        X, feature_report = vg.semantic_inputs(ctx, actual_graph["public"], policy, actual_graph["states"], budget)
        work["semantic_inputs_completed"] = 1
        journal.register("features", X); journal.register("feature_report", feature_report); checkpoint("FEATURES_COMPLETED")
        tick("hidden_calls_attempted"); checkpoint("HIDDEN_STARTED")
        H = vg.strict_hidden(base, X); work["hidden_calls_completed"] = 1
        journal.register("hidden", H); checkpoint("HIDDEN_COMPLETED")
        if H.dtype != H_cached.dtype or H.shape != H_cached.shape or H.tobytes() != old_hidden:
            raise ValueError("new hidden words differ from original whole-pinned cache")
        result, _ = P.evaluate_world(actual_graph, H, heads, head_pins, domains[0], vg, exact,
            work, budget, prefix=prefix, sink=journal, seen_public_pin=public_pin)
        journal.close(); journal = None
        current = G.read(groups.root / "CURRENT_WORLD.bin", J.CAP)
        recovered = J.recover(current, work, budget)
        if (recovered["tail"] != "COMPLETE" or recovered["checkpoint"]["sequence"] != 36
                or recovered["checkpoint"]["stage"] != "WORLD_COMPLETED"):
            raise ValueError("all36 original four-arm checkpoints required")
        current_pin = write("WORLD_BEFORE_GROUP.bin", current)
        item = groups.commit(0)
        work["whole_worlds_grouped"] = 1
        if groups.manifest["complete"] or len(groups.manifest["worlds"]) != 1:
            raise ValueError("one old world cannot authorize64 complete worlds")
        for group in groups.manifest["groups"]:
            body = G.read(groups.root / group["name"], G.GROUP_CAP)
            members = [x for x in groups.manifest["worlds"] if x["group"] == group["name"]]
            if G.inspect_group(body, group, members, work, budget)["tail_status"] != "EMPTY":
                raise ValueError("complete committed group readback")
        if G.read(groups.root / "CURRENT_WORLD.bin", J.CAP): raise ValueError("durably committed CURRENT must be empty")
        detail = sections(current, work, budget)
        delta = {k: vg.WORK[k] - before[k] for k in before}; n = len(H)
        expected = dict(own_graphs=1, own_optimal_DPs=1, semantic_complete_rows=n, hidden_forward_calls=1,
            hidden_forward_rows=n, readout_forward_calls=4, readout_forward_rows=4*n, complete_policy_DPs=4)
        if any(delta[k] != v for k, v in expected.items()) or (work["exact_certificates_completed"],
                work["exact_policy_DPs_completed"], work["exact_occupancy_completed"]) != (3, 6, 3):
            raise ValueError("complete actual operation counts")
        return dict(schema="hepta-fit53-four-arm-seen-capacity-v1", fit=53, world_index=48, states=n,
            graph_rebuilt_byte_equal=True, hidden_rebuilt_word_equal=True, current=current_pin,
            committed_world=item, section_sizes=detail, original_work_delta=delta,
            original_arithmetic_audit=dict(ctx.arithmetic_audit), paired=result,
            retained_groups_complete=False, all64_capacity_guaranteed=False, cpu_bound_for64_proved=False,
            unchanged_serializer=True, seen_quality_is_diagnostic_only=True,
            fresh_entropy_calls=0, fresh_worlds=0, training_steps=0, solver_calls=0,
            body_cost=dict(cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-start))
    except BaseException as error:
        failure = dict(type=type(error).__name__, message=str(error)[:1024], work=dict(work),
            original_work_delta={k: vg.WORK[k] - before[k] for k in before},
            original_arithmetic_audit=dict(ctx.arithmetic_audit), automatic_retry=False)
        if journal is not None and not journal.failed:
            try:
                journal.register("batch_failure_observation", failure); journal.checkpoint("BATCH_FAILED", prefix or None)
            except BaseException: work["failure_checkpoint_errors"] = work.get("failure_checkpoint_errors", 0) + 1
        if groups is not None and not groups.failed:
            try: groups._event("BATCH_FAILED", failure=failure)
            except BaseException: work["failure_ledger_errors"] = work.get("failure_ledger_errors", 0) + 1
        raise
    finally:
        if journal is not None: journal.close()
