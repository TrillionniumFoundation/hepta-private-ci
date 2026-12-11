"""One fixed public SCAN, equal-radius, frozen-feature experiment.

No private Hepta input is accepted. No cloud API, network request, adaptive
hyperparameter expansion/search beyond the fixed grid, retry, or model download
is performed. All choices precede test decoding.
This is a head-only analytic-gradient Adam ablation, not the official all-model
Adam benchmark. A completed experiment is not a claim that either method won.
"""

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

WALL0 = time.monotonic()
import numpy as np
import projection as P

CHECKPOINTS = (10, 30, 100, 300)
RATES = (0.001, 0.01)
BASE_CANONICAL = "9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
TRAIN_X_EXPECTED = "e722ee3c6d5611decef79f0729e500b5d00a3b2d5f1ee79ca12b8095d5b1a6da"
TRAIN_Y_EXPECTED = "cb464d39c7922e4b1cdac9ff27efb56e5315063387aa7079552afb2f1a4742fc"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_info(path, root=None):
    data = path.read_bytes()
    return {"path": str(path.relative_to(root)) if root else str(path),
            "bytes": len(data), "sha256": sha(data)}


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: np.ascontiguousarray(z[k]) for k in z.files}


def canonical(values):
    digest = hashlib.sha256()
    for name in sorted(values):
        a = np.asarray(values[name])
        digest.update(name.encode()); digest.update(b"\0")
        digest.update(a.dtype.str.encode()); digest.update(b"\0")
        digest.update(",".join(map(str, a.shape)).encode()); digest.update(b"\0")
        digest.update(np.ascontiguousarray(a).tobytes())
    return digest.hexdigest()


def clock():
    return time.process_time(), time.monotonic()


def elapsed(start):
    return {"cpu_seconds": time.process_time()-start[0],
            "wall_seconds": time.monotonic()-start[1]}


def words(a):
    v = np.asarray(a, dtype="<f4")
    if not np.isfinite(v).all():
        raise ValueError("nonfinite stored head")
    return [int(x) for x in v.view("<u4")]


def from_words(values):
    return np.asarray(values, dtype="<u4").view("<f4").copy()


def assert_file(root, pin):
    path = root / pin["path"]
    data = path.read_bytes()
    assert len(data) == pin["bytes"] and sha(data) == pin["sha256"], pin["path"]
    return len(data)


def runtime_description():
    cpu = {}
    path = Path("/proc/cpuinfo")
    if path.exists():
        for line in path.read_text().split("\n\n",1)[0].splitlines():
            if ":" in line:
                key,value = (part.strip() for part in line.split(":",1))
                if key in ("vendor_id","cpu family","model","model name","stepping"):
                    cpu[key] = value
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        np.show_config()
    pools = None
    try:
        from threadpoolctl import threadpool_info
    except ImportError:
        pass
    else:
        pools = threadpool_info()
        assert all(p.get("num_threads") == 1 for p in pools
                   if p.get("user_api") in ("blas","openmp"))
    return {"python":sys.version,"numpy":np.__version__,"platform":platform.platform(),
            "cpu":cpu,"process_affinity_cpu_count":len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
            "numpy_configuration":buf.getvalue(),"optional_threadpoolctl_observation":pools,
            "threadpoolctl_available":pools is not None,
            "threads_requested_via_environment":{k:os.environ.get(k) for k in
               ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")}}


def main(root, out):
    started = clock()
    protocol_path = root / "PROTOCOL_FROZEN.json"
    plan = json.loads(protocol_path.read_text())
    assert plan["status"] == "FROZEN_AFTER_PARENT_REVIEW"
    assert tuple(plan["optimization"]["steps"]) == CHECKPOINTS
    assert tuple(plan["optimization"]["rates"]) == RATES
    assert P.SHIFT == plan["projection"]["dyadic_scale_bits"] == 30
    assert not (out/"RESULT.json").exists() and not (out/"CANDIDATE_COMMIT.json").exists()
    for pin in plan["source_pins"]:
        assert_file(root, pin)
    bytes_checked = sum(assert_file(root, p) for p in plan["input_pins"] if p["phase"] == "fit")
    assert all(os.environ.get(k) == "1" for k in
               ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))
    stats = {"official_forward_calls": 0, "official_forward_rows": 0,
             "official_forward_chunks": 0, "head_calls": 0, "head_rows": 0,
             "tensor_words_loaded": 0, "gradient_calls": 0,
             "gradient_label_token_visits": 0, "loss_calls": 0,
             "loss_label_token_visits": 0, "optimizer_steps": 0,
             "storage_projection_calls": 0, "contracted_proposals": 0,
             "projection_coordinates_seen": 0, "test_decodes_before_commit": 0,
             "stored_head_fraction_norm_checks": 0, "candidate_serialization_word_checks": 0,
             "input_bytes_hashed_before_commit": bytes_checked}
    costs = {}

    def guard():
        if time.process_time() >= plan["budgets"]["child_cpu_seconds"]:
            raise RuntimeError("whole child CPU ceiling")
        if time.monotonic()-WALL0 >= plan["budgets"]["child_wall_seconds"]:
            raise RuntimeError("whole child wall ceiling")

    data_start = clock()
    runtime = runtime_description()
    dump(out/"RUNTIME_IDENTITY.json",runtime)
    base = arrays(root/"inputs/model.npz")
    assert canonical(base) == BASE_CANONICAL
    assert sum(a.size for a in base.values()) == 803975
    assert all(a.dtype == np.dtype("float32") and np.isfinite(a).all() for a in base.values())
    train = arrays(root/"inputs/train65.npz")
    evidence = arrays(root/"inputs/evidence.npz")
    x, y = train["x"], train["y"]
    assert x.dtype == y.dtype == np.dtype("<i8") and x.shape == y.shape == (65, 59)
    assert sha(x.tobytes()) == TRAIN_X_EXPECTED == plan["data"]["train_x_raw_sha256"]
    assert sha(y.tobytes()) == TRAIN_Y_EXPECTED == plan["data"]["train_y_raw_sha256"]
    assert np.array_equal(x, np.concatenate((evidence["x_prim"], evidence["x_old"])))
    assert np.array_equal(y, np.concatenate((evidence["y_prim"], evidence["y_old"])))
    literal = json.loads((root/"inputs/TRAIN65_LITERAL.json").read_text())
    assert len(literal) == 65
    assert np.array_equal(x, np.asarray([r["x"] for r in literal], dtype="<i8"))
    assert np.array_equal(y, np.asarray([r["y"] for r in literal], dtype="<i8"))
    spec = json.loads((root/"inputs/model_spec.json").read_text())
    classes = list(spec["classes"])
    assert classes == ["I_WALK", "I_LOOK", "I_RUN", "I_JUMP", "I_TURN_LEFT", "I_TURN_RIGHT", "END"]
    toks = {t["name"]: int(t["id"]) for t in spec["input"]["tokens"]}
    jc, pc, jid = 3, [0, 1, 2], toks["jump"]
    assert not np.any(x[1:] == jid) and np.all((x == toks["OUT"]) == (y >= 0))
    mask = y >= 0
    target = y[mask]
    assert len(target) == 3120
    anchor = np.r_[base["head.weight"][jc], base["head.bias"][[jc]]].astype("<f4")
    anchor_words = words(anchor)
    prior_heads = arrays(root/"inputs/PRIOR_CANDIDATE_HEADS.npz")
    prior_commit = json.loads((root/"inputs/PRIOR_CANDIDATE_COMMIT.json").read_text())
    assert prior_commit["selected"]["E1"] == "E1_ADAM_LR0.01_S300"
    expected_prior_choice = min(
        (k for k,v in prior_commit["metadata"].items() if v["embedding"] == "E1" and v["method"] == "Adam"),
        key=lambda k: (prior_commit["metadata"][k]["train_ce"], prior_commit["metadata"][k]["steps"],
                       prior_commit["metadata"][k]["lr"]))
    assert expected_prior_choice == prior_commit["selected"]["E1"]
    assert words(prior_heads["E1_KEEP"]) == anchor_words
    radii = {}
    for name, r in plan["radii"].items():
        q = prior_heads[r["source_head"]]
        assert sha(q.tobytes()) == r["source_head_raw_sha256"]
        radius = P.squared_units(words(q), anchor_words)
        assert str(radius) == r["squared_units_2pow_minus298"]
        assert P.fraction_record(radius) == r["exact_radius_squared"]
        radii[name] = radius
    costs["input_binding_and_exact_budget_reconstruction"] = elapsed(data_start)

    ps = clock()
    controls = P.fixed_controls()
    cast_inputs = [1.+2.**-24, 1.+3.*2.**-24, -1.-2.**-24, -1.-3.*2.**-24,
                   2.**-150, 3.*2.**-150, 2.**-126-2.**-150, -0.]
    cast_expected = [0x3f800000,0x3f800002,0xbf800000,0xbf800002,0,2,0x00800000,0x80000000]
    cast_actual = words(np.asarray(cast_inputs,dtype="<f4"))
    assert cast_actual == cast_expected
    controls["numpy_cast_fixed_tie_controls"] = {"expected_words":cast_expected,"actual_words":cast_actual}
    dump(out/"PROJECTION_CONTROLS.json", controls)
    costs["projection_fixed_controls"] = elapsed(ps)
    es = clock()
    embedding = base["tok_emb.weight"].astype(np.float64)
    embedding[jid] = embedding[[toks[k] for k in ("walk", "look", "run")]].mean(axis=0)
    embedding = embedding.astype("<f4")
    assert int(np.count_nonzero(embedding.view("<u4") != base["tok_emb.weight"].view("<u4"))) == 128
    params = {**base, "tok_emb.weight": embedding}
    assert all(np.array_equal(params[k].view("<u4"), base[k].view("<u4")) for k in base if k != "tok_emb.weight")
    assert np.array_equal(np.delete(embedding, jid, axis=0).view("<u4"),
                          np.delete(base["tok_emb.weight"], jid, axis=0).view("<u4"))
    np.save(out/"SHARED_EMBEDDING_ROW.npy", embedding[jid], allow_pickle=False)
    embedding_squared = P.squared_units(words(embedding[jid]), words(base["tok_emb.weight"][jid]))
    costs["shared_embedding_repair"] = elapsed(es)

    mspec = importlib.util.spec_from_file_location("scan_official_fixed_forward", root/"inputs/forward.py")
    fwd = importlib.util.module_from_spec(mspec)
    mspec.loader.exec_module(fwd)
    original_linear, original_tensor = fwd._linear, fwd._tensor
    captured = []
    def counted_tensor(p, key):
        stats["tensor_words_loaded"] += int(np.asarray(p[key]).size)
        return original_tensor(p, key)
    def capture_linear(a, p, name):
        if name == "head":
            captured.append(a.copy())
            stats["official_forward_chunks"] += 1
        return original_linear(a, p, name)
    fwd._tensor = counted_tensor
    fwd._linear = capture_linear
    def head_logits(hidden, theta):
        hw, hb = base["head.weight"].copy(), base["head.bias"].copy()
        hw[jc], hb[jc] = theta[:128], theta[128]
        result = original_linear(hidden, {"head.weight": hw, "head.bias": hb}, "head").astype("<f4")
        stats["head_calls"] += 1
        stats["head_rows"] += len(hidden)
        assert np.isfinite(result).all()
        return result
    def forward_hidden(rows):
        captured.clear()
        result = fwd.forward(params, rows)
        hidden = np.concatenate(captured, axis=0)
        stats["official_forward_calls"] += 1
        stats["official_forward_rows"] += len(rows)
        assert np.array_equal(result.view("<u4"), head_logits(hidden, anchor).view("<u4"))
        return hidden, result

    fs = clock()
    hidden, train_base_logits = forward_hidden(x)
    H = np.concatenate((hidden[mask], np.ones((3120, 1))), axis=1)
    full = original_linear(hidden, params, "head")[mask]
    stats["head_calls"] += 1; stats["head_rows"] += len(x)
    others = [k for k in range(7) if k != jc]
    top = full[:, others].max(axis=1)
    lse = top + np.log(np.exp(full[:, others]-top[:, None]).sum(axis=1))
    labelscores = full[np.arange(3120), target]
    jump = (target == jc).astype(np.float64)
    train_base_pred = train_base_logits.argmax(axis=-1)
    base_old_right = np.all((train_base_pred[1:] == y[1:]) | (y[1:] < 0), axis=1)
    np.savez_compressed(out/"TRAIN_FEATURE_CACHE.npz", hidden=hidden, original_logits=train_base_logits,
                        x=x, y=y, other_full_logits=full)
    feature_receipt = {"H_raw_sha256": sha(np.ascontiguousarray(H).tobytes()),
        "H_shape": list(H.shape), "hidden_raw_sha256": sha(hidden.tobytes()),
        "six_protected_logits_sha256": sha(np.ascontiguousarray(full[:, others]).tobytes()),
        "matches_prior_training_H": sha(H.tobytes()) == plan["prior_identity"]["E1_H_raw_sha256"],
        "prior_bit_identity_required_for_current_shared_feature_comparison": False}
    costs["shared_training_feature_construction_and_cache"] = elapsed(fs)

    def ce(theta):
        stats["loss_calls"] += 1; stats["loss_label_token_visits"] += 3120
        z = H @ np.asarray(theta, dtype=np.float64)
        v = np.where(jump > 0, np.logaddexp(0., lse-z),
                     (lse-labelscores)+np.logaddexp(0., z-lse))
        answer = float(v.mean())
        assert math.isfinite(answer)
        return answer
    def gradient(theta):
        stats["gradient_calls"] += 1; stats["gradient_label_token_visits"] += 3120
        diff = H @ theta-lse
        probability = np.exp(-np.logaddexp(0., -diff))
        g = H.T @ (probability-jump)/3120
        assert np.isfinite(g).all()
        return g
    def map_proposal(theta, radius):
        with np.errstate(over="raise", invalid="raise"):
            provisional = np.asarray(theta, dtype="<f4")
        q, receipt = P.project(words(provisional), anchor_words, radius)
        stats["storage_projection_calls"] += 1
        stats["projection_coordinates_seen"] += 129
        stats["contracted_proposals"] += int(receipt["contracted"])
        return from_words(q), receipt

    heads, metadata, train_predictions, projection_traces, trajectories = {}, {}, {}, {}, {}
    def retain(label, theta, radius_name, info):
        theta = np.asarray(theta, dtype="<f4").copy()
        ws = words(theta)
        norm_squared = P.squared_units(ws, anchor_words)
        independent = P.independent_fraction_norm(ws, anchor_words)
        assert independent.numerator * (1 << 298) == norm_squared * independent.denominator
        stats["stored_head_fraction_norm_checks"] += 1
        if radius_name is not None:
            assert norm_squared <= radii[radius_name]
        pp = head_logits(hidden, theta).argmax(axis=-1).astype("<i2")
        right = np.all((pp == y) | (y < 0), axis=1)
        broken = int((base_old_right & ~right[1:]).sum())
        heads[label] = theta
        train_predictions[label] = pp
        metadata[label] = {"label": label, "radius": radius_name, "method": info["method"],
            "head_raw_sha256": sha(theta.tobytes()), "train_ce": ce(theta),
            "old_train_no_new_sequence_errors": broken == 0,
            "old_train_broken_sequences": broken, "old_train_correct": int(right[1:].sum()),
            "primitive_train_correct": bool(right[0]), "train_token_errors": int(((pp != y)&mask).sum()),
            "exact_head_squared_norm": P.fraction_record(norm_squared),
            "exact_head_squared_units": str(norm_squared), "head_l2_display": math.sqrt(float(independent)),
            "changed_head_f32_words": sum(a != b for a, b in zip(ws, anchor_words)),
            "exact_total_squared_norm_including_common_embedding": P.fraction_record(norm_squared+embedding_squared),
            **info}
        np.save(out/(label+".head.npy"), theta, allow_pickle=False)
        dump(out/(label+".training.json"), metadata[label])
    retain("E1_KEEP", anchor, None, {"method": "KEEP"})

    ds = clock()
    old_out = train_base_logits[1:][x[1:] == toks["OUT"]].astype(np.float64)
    old_winner = old_out.argmax(axis=1)
    primitive = old_out[np.isin(old_winner, pc)]
    assert len(primitive) > 0
    floor = float((primitive.max(axis=1)-primitive[:, pc].mean(axis=1)).min())
    primitive_mean = base["head.weight"][pc].astype(np.float64).mean(axis=0)
    original_row = base["head.weight"][jc].astype(np.float64)
    # Match the author's delta-then-apply storage arithmetic for the row.
    direct_row = original_row+(primitive_mean-original_row)
    direct_raw = np.r_[direct_row,
                       base["head.bias"][pc].astype(np.float64).mean()+0.9*floor].astype("<f4")
    # The direct recipe uses only base tensors and these 64 old evidence inputs.
    # Existing full-input author bias/deltas are neither loaded nor used.
    direct_matches_prior = words(direct_raw) == words(prior_heads["E1_DIRECT64"])
    np.save(out/"UNPROJECTED_DIRECT64.npy", direct_raw, allow_pickle=False)
    costs["DIRECT64_shared_recipe"] = elapsed(ds)
    selected = {}
    for radius_name in ("R_ADAM", "R_DIRECT"):
        ds = clock()
        theta, receipt = map_proposal(direct_raw, radii[radius_name])
        name = radius_name+"_DIRECT64"
        retain(name, theta, radius_name, {"method": "DIRECT64_STORAGE_PROJECTED", "floor": floor,
              "projection": receipt, "raw_direct_matches_prior_f32": direct_matches_prior})
        selected[radius_name] = {"direct": name if metadata[name]["old_train_no_new_sequence_errors"] else "E1_KEEP"}
        costs[radius_name+"_DIRECT64_projection_and_training_gate"] = elapsed(ds)

    cs = clock()
    g = gradient(anchor.astype(np.float64))
    checks = []
    directions = [np.eye(129)[j] for j in (0,31,127,128)]
    directions.append(np.where(np.arange(129)%2, -1., 1.)/math.sqrt(129))
    for direction in directions:
        epsilon = 1e-4
        fd = (ce(anchor.astype(np.float64)+epsilon*direction)-ce(anchor.astype(np.float64)-epsilon*direction))/(2*epsilon)
        analytic = float(g @ direction)
        error = abs(fd-analytic)
        assert error <= 1e-7*max(1.,abs(analytic))
        checks.append({"finite_difference": fd, "analytic": analytic, "absolute_error": error})
    costs["shared_analytic_gradient_check"] = elapsed(cs)

    optimization_start = clock()
    for radius_name in ("R_ADAM", "R_DIRECT"):
        family_start = clock()
        names = []
        for lr in RATES:
            trajectory = f"{radius_name}_ADAM_LR{lr:g}"
            theta = anchor.astype(np.float64)
            first, second = np.zeros(129), np.zeros(129)
            points = np.empty((301,129), dtype="<f4")
            moments1, moments2 = np.empty((301,129), dtype="<f8"), np.empty((301,129), dtype="<f8")
            points[0], moments1[0], moments2[0] = theta, first, second
            trace = []
            completed = 0
            try:
                for step in range(1,301):
                    g = gradient(theta)
                    first = .9*first+.1*g
                    second = .999*second+.001*g*g
                    proposal = theta-lr*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)
                    stored, receipt = map_proposal(proposal, radii[radius_name])
                    theta = stored.astype(np.float64)
                    points[step], moments1[step], moments2[step] = stored, first, second
                    trace.append({"step":step, "stored_head_raw_sha256":sha(stored.tobytes()), **receipt})
                    completed = step
                    stats["optimizer_steps"] += 1
                    if step in CHECKPOINTS:
                        name = trajectory+f"_S{step}"
                        retain(name, stored, radius_name, {"method":"ADAM_STORAGE_PROJECTED", "lr":lr,"steps":step})
                        names.append(name)
                    if step % 8 == 0:
                        guard()
                        if time.process_time()-optimization_start[0] >= plan["budgets"]["all_optimizer_cpu_seconds"]:
                            raise RuntimeError("fixed four-trajectory optimizer CPU ceiling")
            finally:
                # A catchable numerical/budget failure preserves every completed
                # step. A fatal external kill can prevent this final flush; the
                # owner then records an incomplete run, never a completed one.
                np.savez_compressed(out/(trajectory+".trajectory.npz"),
                    theta=points[:completed+1],m=moments1[:completed+1],v=moments2[:completed+1])
                dump(out/(trajectory+".projection.json"),{"completed_steps":completed,"receipts":trace})
            trajectories[trajectory+"__theta"] = points
            trajectories[trajectory+"__m"] = moments1
            trajectories[trajectory+"__v"] = moments2
            projection_traces[trajectory] = trace
        eligible = [name for name in names if metadata[name]["old_train_no_new_sequence_errors"]]
        selected[radius_name]["adam"] = min(eligible, key=lambda n:(metadata[n]["train_ce"],metadata[n]["steps"],metadata[n]["lr"])) if eligible else "E1_KEEP"
        selected[radius_name]["adam_eligible_checkpoints"] = eligible
        costs[radius_name+"_Adam_two_trajectories_with_checks"] = elapsed(family_start)
    costs["all_four_optimizer_trajectories_inclusive"] = elapsed(optimization_start)
    if costs["all_four_optimizer_trajectories_inclusive"]["cpu_seconds"] > plan["budgets"]["all_optimizer_cpu_seconds"]:
        raise RuntimeError("optimizer family exceeded full inclusive CPU ceiling")
    guard()

    commit_start = clock()
    np.savez_compressed(out/"ALL_TRAINING_TRAJECTORIES.npz", **trajectories)
    dump(out/"ALL_STEP_PROJECTION_RECEIPTS.json", projection_traces)
    np.savez(out/"CANDIDATE_HEADS.npz", **heads)
    parsed = arrays(out/"CANDIDATE_HEADS.npz")
    assert set(parsed) == set(heads)
    for name in heads:
        assert words(parsed[name]) == words(heads[name])
        stats["candidate_serialization_word_checks"] += 129
    np.savez_compressed(out/"TRAIN_PREDICTIONS.npz", **train_predictions)
    legacy_matches = {name:[old for old,v in prior_heads.items() if old.startswith("E1_") and words(v)==words(theta)]
                      for name,theta in heads.items()}
    costs["pretest_complete_trajectory_and_candidate_storage"] = elapsed(commit_start)
    commit = {"status":"SEALED_BEFORE_TEST_DECODE", "protocol":file_info(protocol_path,root),
              "source":file_info(Path(__file__),root), "selection":selected, "metadata":metadata,
              "legacy_identical_head_labels":legacy_matches, "gradient_checks":checks,
              "features":feature_receipt, "shared_embedding_exact_squared_norm":P.fraction_record(embedding_squared),
              "candidate_heads":file_info(out/"CANDIDATE_HEADS.npz"),
              "test_decodes_before_commit":stats["test_decodes_before_commit"],
              "cost_to_commit":elapsed(started)}
    dump(out/"CANDIDATE_COMMIT.json",commit)
    commit_sha = sha((out/"CANDIDATE_COMMIT.json").read_bytes())
    print(json.dumps({"event":"CANDIDATES_COMMITTED", "sha256":commit_sha,"selected":selected}),flush=True)

    test_start = clock()
    assert (out/"CANDIDATE_COMMIT.json").exists()
    test_bytes = sum(assert_file(root,p) for p in plan["input_pins"] if p["phase"] == "evaluate")
    test = arrays(root/"inputs/test_inputs.npz")
    prior_predictions = arrays(root/"inputs/PRIOR_PREDICTIONS.npz")
    assert canonical(test) == plan["data"]["test_canonical_sha256"]
    tx, ty = test["x"],test["y"]
    assert tx.shape == ty.shape == (3568,59)
    assert np.array_equal(tx,prior_predictions["x"]) and np.array_equal(ty,prior_predictions["y"])
    assert np.array_equal(test["idx"],prior_predictions["idx"])
    train_set = {row.tobytes() for row in x}
    overlap = {"new":sum(row.tobytes() in train_set for row in tx[:2568]),
               "old":sum(row.tobytes() in train_set for row in tx[2568:])}
    assert overlap == {"new":0,"old":0}
    assert not np.any(tx[2568:] == jid)
    costs["test_identity_decode_and_overlap"] = elapsed(test_start)
    predictions = {name:np.empty((3568,59),dtype="<i2") for name in heads}
    groups = {}
    for name, theta in heads.items():
        groups.setdefault(theta.tobytes(),[]).append(name)
    backbone_cpu = backbone_wall = head_cpu = head_wall = 0.
    for left,right in ((0,2568),(2568,3568)):
        for begin in range(left,right,128):
            end=min(begin+128,right)
            bs=clock(); h,baseline_logits=forward_hidden(tx[begin:end]); bc=elapsed(bs)
            backbone_cpu+=bc["cpu_seconds"];backbone_wall+=bc["wall_seconds"]
            hs=clock()
            for labels in groups.values():
                name=labels[0]
                logits = baseline_logits if name=="E1_KEEP" else head_logits(h,heads[name])
                pp=logits.argmax(axis=-1).astype("<i2")
                for alias in labels: predictions[alias][begin:end]=pp
            hc=elapsed(hs);head_cpu+=hc["cpu_seconds"];head_wall+=hc["wall_seconds"]
            guard()
    costs["shared_test_backbone_including_baseline_parity"]={"cpu_seconds":backbone_cpu,"wall_seconds":backbone_wall}
    costs["all_candidate_test_readouts_deduplicated"]={"cpu_seconds":head_cpu,"wall_seconds":head_wall}

    def metrics(pred, reference):
        result={}
        for label,sl in (("new",slice(0,2568)),("old",slice(2568,None))):
            yy=ty[sl]
            good=np.all((pred[sl]==yy)|(yy<0),axis=1)
            basegood=np.all((reference[sl]==yy)|(yy<0),axis=1)
            result[label]={"n":len(good),"correct":int(good.sum()),
                "fixed_vs_reference":int((good&~basegood).sum()),
                "broken_vs_reference":int((~good&basegood).sum()),
                "wrong_tokens":int(((pred[sl]!=yy)&(yy>=0)).sum())}
        return result
    report_metrics={name:metrics(pred,predictions["E1_KEEP"]) for name,pred in predictions.items()}
    historical={name:metrics(pred,prior_predictions["E1_KEEP"])
                for name,pred in prior_predictions.items() if name.startswith("E1_") or name=="E0_KEEP"}
    historical_parity={name:{old:bool(np.array_equal(predictions[name],prior_predictions[old]))
                            for old in legacy_matches[name]} for name in heads}
    np.savez_compressed(out/"ALL_TEST_PREDICTIONS.npz", **predictions,x=tx,y=ty,idx=test["idx"])
    assert sha((out/"CANDIDATE_COMMIT.json").read_bytes())==commit_sha
    guard()
    result={"schema":"weightcode.same_stored_radius.public_head_ablation.v1",
        "status":"COMPLETED_WITH_ALL_OUTCOMES", "scientific_success_claimed":False,
        "protocol":file_info(protocol_path,root),"source":file_info(Path(__file__),root),
        "candidate_commit_sha256":commit_sha,"selected_before_test":selected,
        "metadata":metadata,"metrics_against_current_E1_KEEP":report_metrics,
        "historical_unconstrained_controls_not_retrained":historical,
        "historical_identical_head_prediction_parity":historical_parity,
        "old_raw_direct_matches_current_recipe":direct_matches_prior,
        "features":feature_receipt,"data_overlap":overlap,
        "all_primary_candidates_reported":len(heads),"unique_test_head_readouts":len(groups),
        "all_checkpoints_train_selected_only":True,"fresh_generalization_claimed":False,
        "shared_embedding_edit_is_supplied_to_both_methods":True,
        "shared_embedding_exact_squared_norm":P.fraction_record(embedding_squared),
        "optimizer_scope":"analytic smooth seven-way CE gradient of 129 frozen-feature head coordinates; no neural backprop",
        "same_maximum_norm_not_same_attained_norm":True,
        "prior_costs_and_scope":plan["prior_identity"],
        "counts":{**stats,"base_parameter_words_validated":803975,
                  "optimizer_coordinate_updates":129*stats["optimizer_steps"]},
        "input_evaluation_bytes_hashed_after_commit":test_bytes,
        "phase_costs":costs,"process_cost_at_result_construction":elapsed(started),
        "runtime":{**runtime,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        "limits":["This post-hoc method study reuses a previously consumed public test split.",
                  "The common embedding is a supplied structural repair, not discovered by Adam here.",
                  "Direct mean-row transfer and CE optimization have different objectives and structural priors.",
                  "Equal radii and editable support do not imply equal work or equal final norm.",
                  "Storage projection is inward-rounded radial contraction, not exact projection onto the F32 lattice.",
                  "Historical controls were not retrained; source/backend prediction parity is reported separately.",
                  "Selection gates preserve old training sequences only, not a theorem of held-out retention.",
                  "Completed experiment does not authorize applying any model or selecting using test results."]}
    dump(out/"RESULT.json",result)
    dump(out/"CHILD_COMPLETE_COST.json",{"self_cpu_seconds":time.process_time(),
         "wall_since_pre_numpy_import_seconds":time.monotonic()-WALL0,
         "result_sha256":sha((out/"RESULT.json").read_bytes()),
         "note":"External owner waited RUSAGE_CHILDREN/wall is authoritative including interpreter startup and exit."})
    print(json.dumps({"event":"COMPLETED","result_sha256":sha((out/"RESULT.json").read_bytes())}),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    try:
        main(args.root.resolve(),args.out.resolve())
    except BaseException as error:
        if args.out.exists():
            dump(args.out/"FAILURE.json",{"type":type(error).__name__,"message":str(error),
                 "traceback":traceback.format_exc(),"self_cpu_seconds":time.process_time(),
                 "wall_since_pre_numpy_import_seconds":time.monotonic()-WALL0,
                 "no_retry_or_parameter_change":True})
        raise
