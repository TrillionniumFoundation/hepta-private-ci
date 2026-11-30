"""One fixed target reconstruction; no candidate quality evaluation or search."""
import time
import numpy as np
import ball_quadratic as Q
import calibration as C
import ray_interval as R
from records import encoded, sha, sync_directory


def put_bytes(store, name, raw):
    store.room(len(raw))
    path = store.root / name
    if path.name != name:
        raise ValueError("flat owned artifact")
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise IOError("short artifact write")
        stream.flush()
        import os
        os.fsync(stream.fileno())
    sync_directory(store.root)
    if path.read_bytes() != raw:
        raise IOError("whole artifact readback")
    return dict(bytes=len(raw), sha256=sha(raw))


def measured(name, work, budget, store, function, capture):
    work[name+"_attempted"] = work.get(name+"_attempted", 0) + 1
    store.event("INTENT", dict(operation=name, work=dict(work)))
    cpu, wall = time.process_time(), time.monotonic()
    try:
        budget()
        answer = function()
        work[name+"_completed"] = work.get(name+"_completed", 0) + 1
        capture(answer)
        budget()
        return answer
    finally:
        elapsed = dict(cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall)
        cost = store.phase_costs.setdefault(name, dict(cpu_seconds=0., wall_seconds=0., calls=0))
        cost["cpu_seconds"] += elapsed["cpu_seconds"]
        cost["wall_seconds"] += elapsed["wall_seconds"]
        cost["calls"] += 1
        store.event("RETURN_OR_FAILURE", dict(operation=name, cost=elapsed, work=dict(work)))


def reconstruct(base, worlds, dc, vg, gzip312, store, work, budget, p, result):
    head = dc.head(base)
    Q.finite(head, (4, 49))
    if Q.words(head) != p["expected"]["parent_head_sha256"]:
        raise ValueError("original parent head")
    all_h, all_raw, all_aligned, all_legal = [], [], [], []
    result.update(worlds=[], selected_head_match=False, model_match=False)
    for item in worlds:
        index, graph, h = item["world_index"], item["graph"], item["h"]
        store.scope = dict(fit=53, world_index=index)
        scores, belief, logits = measured("strict_readout", work, budget, store,
            lambda: vg.strict_scores(head, h),
            lambda out: store.frame(53, "ORIGINAL_SCORES", dict(world_index=index),
                dict(scores=out[0], belief=out[1], logits=out[2])))
        if Q.words(scores) != item["score_sha256"]:
            raise ValueError("original full six-score parity failed")
        work["original_six_score_bit_parity_passes"] = work.get("original_six_score_bit_parity_passes", 0) + 1
        target = measured("target_build", work, budget, store,
            lambda: C.target_snapshot(graph, scores, work, budget),
            lambda out: store.frame(53, "TARGETS", dict(world_index=index,
                exact_upper_initial=Q.fraction_pair(out["exact"]["values"][out["exact"]["initial"]])),
                dict(raw_q=out["raw_q"], aligned_q=out["aligned_q"], legal=out["legal"],
                    actions=np.asarray(out["exact"]["actions"], dtype="i1"),
                    terminal_winners=np.asarray(out["exact"]["terminal_winners"], dtype="i1"))))
        if (target["exact"]["actions"] != item["envelope"]["fixed_b_actions"].tolist()
                or target["exact"]["terminal_winners"] != item["envelope"]["terminal_winners"].tolist()):
            raise ValueError("new teacher differs from saved fixed-B action contract")
        result["worlds"].append(dict(world_index=index, scores_sha256=Q.words(scores),
            raw_q_sha256=Q.words(target["raw_q"]), aligned_q_sha256=Q.words(target["aligned_q"]),
            rows=len(h), exact_upper_initial=Q.fraction_pair(target["exact"]["values"][target["exact"]["initial"]])))
        all_h.append(h); all_raw.append(target["raw_q"])
        all_aligned.append(target["aligned_q"]); all_legal.append(target["legal"])
    store.scope = dict(fit=53, phase="ONE_RAW_DIRECT")
    def capture_problem(problem):
        arrays = {str(i)+"_"+key: block[key] for i, block in enumerate(problem["blocks"])
                  for key in ("gram", "cross", "eigenvalues", "eigenvectors", "coordinates")}
        store.frame(53, "SHARED_TWO_TARGET_BLOCKS", dict(rows=problem["rows"]), arrays)
    problem = measured("shared_setup", work, budget, store,
        lambda: Q.prepare(head[:3], np.concatenate(all_h), np.concatenate(all_legal),
            np.concatenate(all_raw), np.concatenate(all_aligned), work, budget), capture_problem)
    shared = dict(legal_rows=problem["rows"], rows_by_action=[x["rows"] for x in problem["blocks"]],
        radius_squared=Q.fraction_pair(problem["radius2"]),
        gram_sha256=[Q.words(x["gram"]) for x in problem["blocks"]],
        cross_sha256=[Q.words(x["cross"]) for x in problem["blocks"]])
    result["shared"] = shared
    result["original_shared_equal"] = {k: shared[k] == p["expected"]["shared"][k] for k in shared}
    q, method = measured("raw_direct", work, budget, store,
        lambda: Q.direct(problem, 0, work, budget),
        lambda out: store.frame(53, "RAW_DIRECT_RETURN", dict(method=out[1]), dict(q147=out[0])))
    endpoint = head.copy(); endpoint[:3] = q
    result["direct_method"] = method
    result["endpoint"] = put_bytes(store, "RAW_DIRECT_HEAD196.f64", endpoint.astype("<f8", copy=False).tobytes())
    result["original_endpoint_match"] = result["endpoint"]["sha256"] == p["expected"]["endpoint_head_sha256"]
    if endpoint[3].tobytes() != head[3].tobytes() or not dc.exact_radius(head, endpoint)["within_shared_ball"]:
        raise ArithmeticError("complete represented endpoint ball/B49")
    selected = measured("alpha_one_eighth", work, budget, store,
        lambda: R.head_at(head, endpoint, R.key_of(0.125), work, budget),
        lambda out: store.frame(53, "SELECTED_HEAD_RETURN", dict(alpha_hex=0.125.hex()), dict(head196=out)))
    result["selected_head"] = put_bytes(store, "SELECTED_HEAD196.f64", selected.astype("<f8", copy=False).tobytes())
    result["selected_head_match"] = result["selected_head"] == p["expected"]["selected_head"]
    if not result["selected_head_match"]:
        raise ValueError("original selected HEAD196 byte identity NOT restored; no retry")
    candidate, norm = dc.model_with_head(base, selected, "Q")
    result["represented_ball"] = norm
    payload = encoded(candidate)
    result["canonical_payload"] = put_bytes(store, "SELECTED_MODEL.json", payload)
    packed = measured("original_gzip_compress", work, budget, store,
        lambda: gzip312.compress(payload, mtime=0),
        lambda raw: result.update(model=put_bytes(store, "SELECTED_MODEL.json.gz", raw)))
    result["model_match"] = result["model"] == p["expected"]["selected_model"]
    if dc.head(candidate).tobytes() != selected.tobytes() or gzip312.decompress(packed) != payload:
        raise ArithmeticError("actual writer model/head roundtrip")
    if not result["model_match"]:
        result["restoration"] = "HEAD_RESTORED_MODEL_BYTES_NOT_RESTORED"
        raise ValueError("original complete MODEL identity differs; no header patch or retry")
    result["restoration"] = "ORIGINAL_HEAD_AND_MODEL_BYTES_RESTORED"
