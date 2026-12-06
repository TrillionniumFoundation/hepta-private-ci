#!/usr/bin/env python3
"""Independent exact replay of frozen adaptive graph study; never fit a head."""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import numpy as np

sys.dont_write_bytecode = True
P = argparse.ArgumentParser()
P.add_argument("--study", type=Path, required=True)
P.add_argument("--base-study", type=Path, required=True)
P.add_argument("--input-root", type=Path, required=True)
P.add_argument("--output", type=Path, required=True)
P.add_argument("--fit-dir", type=Path)
P.add_argument("--fresh-dir", type=Path)
P.add_argument("--tiny-forward", action="store_true")
ARGS = P.parse_args()
STUDY, ROOT, BASEDIR, OUT = ARGS.study, ARGS.input_root, ARGS.base_study, ARGS.output
FIT = ARGS.fit_dir if ARGS.fit_dir is not None else STUDY / "fit"
FRESH = ARGS.fresh_dir if ARGS.fresh_dir is not None else STUDY / "fresh"
SEEDS = (65201, 65203, 65209)
IDS, OODS = (151601, 151603, 151609), (161601, 161603, 161609)
GRAPHS = ("no_cross", "dense", "ring16", "two_direct2", "collector16", "random16", "random_search16", "adaptive_swap16")
LAMBDAS = (0., 1e-12, 1e-10, 1e-8, 1e-6, 1e-4, .01, 1.)
PENALTY = np.array([1, 1, 1, 0, 1, 1, 1, 0], dtype=np.float64)
COUNTS = {"source_hashes": 0, "candidate_hashes": 0, "search_candidates": 0,
          "shared_baseline_unique": 0, "grid_candidates": 0, "head_stationarity_checks": 0,
          "validation_argmins": 0, "fresh_records": 0, "paired_records": 0,
          "fresh_dataset_bitwise_regenerations": 0, "tiny_forward_calls": 0,
          "tiny_forward_episodes": 0, "task_head_fits": 0}
MAXDELTA = {}
STATIONS = []
PRECISION = []
START, CPU = time.perf_counter(), time.process_time()

def check(ok, message):
    if not ok:
        raise AssertionError(message)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def readjson(path):
    return json.loads(Path(path).read_bytes())

def arrays(path):
    with np.load(path, allow_pickle=False) as z:
        return {key: z[key].copy() for key in z.files}

def same(a, b, label):
    a, b = np.asarray(a), np.asarray(b)
    check(a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes(), "bitwise mismatch: " + label)

def close(a, b, label, tolerance=2e-12):
    difference = float(np.max(np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float))))
    MAXDELTA[label] = max(MAXDELTA.get(label, 0.), difference)
    check(difference <= tolerance, "numeric mismatch: " + label + " " + repr(difference))

def mse(prediction, y):
    return float(np.mean((prediction.astype(np.float64) - y)**2))

def stats(values):
    mean = float(np.mean(values))
    se = float(np.std(values, ddof=1) / np.sqrt(len(values)))
    return {"mean": mean, "standard_error": se, "descriptive_normal_95_interval": [mean-1.96*se, mean+1.96*se]}

def verify_stats(observed, expected, label):
    for key, value in expected.items():
        close(observed[key], value, label + "_" + key)

def normalizer(features, query):
    groups = [features[query == sign].astype(np.float64) for sign in (-1, 1)]
    check(all(len(x) >= 4 for x in groups), "branch training support")
    return (np.array([x.mean(0) for x in groups], dtype=np.float32),
            np.array([np.maximum(x.std(0), 1e-6) for x in groups], dtype=np.float32))

def design(features, query, center, scale):
    result = np.zeros((len(query), 8), dtype=np.float32)
    for branch, sign in enumerate((-1, 1)):
        use = query == sign
        result[use, 4*branch:4*branch+3] = (features[use]-center[branch])/scale[branch]
        result[use, 4*branch+3] = 1
    check(np.isfinite(result).all(), "nonfinite design")
    return result

def information(mask):
    paths = {}
    for source in (0, 1):
        distance, queue = {source: 0}, [source]
        for sender in queue:
            for receiver in range(8):
                if mask[receiver, sender] and receiver not in distance:
                    distance[receiver] = distance[sender]+1
                    queue.append(receiver)
        paths[str(source)] = distance.get(7)
    edges = int(np.sum(mask)) - 8
    return {"cross_edges": edges,
            "incoming_cross_degrees": (mask.sum(axis=1)-1).tolist(),
            "source_to_sink_shortest_paths": paths,
            "logical_payload_bytes_per_episode": edges*40*3*4}

def connected(mask):
    return all(v is not None for v in information(mask)["source_to_sink_shortest_paths"].values())

def sparse(mask):
    check(mask.shape == (8, 8) and mask.dtype == np.int8 and np.isin(mask, (0, 1)).all(),
          "invalid sparse mask domain")
    check((np.diag(mask) == 1).all() and (mask.sum(1) == 3).all() and connected(mask), "sparse contract")

def random_mask(rng):
    mask = np.eye(8, dtype=np.int8)
    for receiver in range(8):
        choices = np.array([sender for sender in range(8) if sender != receiver])
        mask[receiver, rng.choice(choices, 2, replace=False)] = 1
    return mask

def fixed_masks(seed):
    graphs = {"no_cross": np.eye(8, dtype=np.int8), "dense": np.ones((8, 8), dtype=np.int8)}
    ring = np.eye(8, dtype=np.int8)
    direct = ring.copy()
    direct[7, 0] = direct[7, 1] = 1
    collector = ring.copy()
    for receiver in range(8):
        ring[receiver, (receiver-1) % 8] = ring[receiver, (receiver+1) % 8] = 1
        senders = [1, 2] if receiver == 0 else [0, 2] if receiver == 1 else [0, 1]
        collector[receiver, senders] = 1
    rng = np.random.default_rng(seed+901000)
    for proposals in range(1, 20001):
        random = random_mask(rng)
        if connected(random):
            break
    else:
        raise AssertionError("reference random proposal ceiling")
    graphs.update(ring16=ring, two_direct2=direct, collector16=collector, random16=random)
    return graphs, proposals

def source_checks():
    seal = readjson(FIT / "SOURCE_SEAL.json")
    manifest_bytes = (ROOT.parent / "UPSTREAM_INPUTS.json").read_bytes()
    manifest_blob = hashlib.sha1(b"blob " + str(len(manifest_bytes)).encode() + b"\0" + manifest_bytes).hexdigest()
    check(manifest_blob == "2c1622fd47a905f406c5dc0ab8422bfb805ddcdb", "published upstream Git blob identity")
    manifest = json.loads(manifest_bytes)
    check(manifest["commit"] == seal["base"]["upstream_commit"] == "951e6f06b6b5a0595a3714df7767426f8e71c546"
          and len(manifest["files"]) == 120, "published upstream source identity")
    expected_upstream = {"upstream/"+row["path"]:row["sha256"] for row in manifest["files"]}
    actual_upstream = {key:value for key,value in seal["base"]["files"].items() if key.startswith("upstream/")}
    check(expected_upstream == actual_upstream, "manifest/source seal correspondence")
    check(sha(BASEDIR / "query_decoder.py") == "94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565",
          "base source changed")
    for tag, digest in seal["base"]["files"].items():
        prefix, relative = tag.split("/", 1)
        path = (ROOT if prefix == "upstream" else BASEDIR) / relative
        check(sha(path) == digest, "source SHA mismatch: " + tag)
        COUNTS["source_hashes"] += 1
    for name, digest in seal["local"].items():
        check(sha(STUDY / name) == digest, "local SHA mismatch: " + name)
        COUNTS["source_hashes"] += 1
    candidates = readjson(FIT / "CANDIDATES_SEAL.json")
    for name, digest in candidates["files"].items():
        check(sha(FIT / name) == digest, "candidate SHA mismatch: " + name)
        COUNTS["candidate_hashes"] += 1
    marker = readjson(FRESH / "FRESH_DATA_ACCESS_STARTED.json")
    check(marker["candidate_seal_sha256"] == sha(FIT / "CANDIDATES_SEAL.json"), "fresh seal mismatch")
    check(tuple(marker["id_seeds"]) == IDS and tuple(marker["ood_seeds"]) == OODS and marker["episodes_per_split"] == 1024,
          "fresh seed contract")
    return seal, candidates

SEAL, CANDIDATES_SEAL = source_checks()
FIT_RECORD = readjson(FIT / "FIT.json")
EVAL = readjson(FRESH / "EVALUATION.json")
check(FIT_RECORD["status"] == EVAL["status"] == "complete", "incomplete original run")
check(FIT_RECORD["hidden_updates"] == FIT_RECORD["gradient_calls"] == 0 and FIT_RECORD["fresh_access"] is False,
      "fit scientific scope changed")
check(FIT_RECORD["counts"] == {"forward_calls":399, "forward_episodes":47736, "head_fits":537}, "fit budget differs")
check(EVAL["counts"] == {"forward_calls":48, "forward_episodes":49152, "head_fits":0}, "fresh budget differs")
check(EVAL["fit_calls"] == 0, "fresh fit performed")
FIT_ROWS = {(r["seed"], r["graph"]): r for r in FIT_RECORD["records"]}
SEARCH_ROWS = {(r["seed"], r["method"]): r for r in FIT_RECORD["search"]}
COMMON_ROWS = {r["seed"]:r for r in FIT_RECORD["shared_baselines"]}
EVAL_ROWS = {(r["seed"],r["distribution"],r["graph"]):r for r in EVAL["records"]}
PAIRED = {(r["seed"],r["distribution"],r["difference"]):r for r in EVAL["paired_differences"]}
check(len(FIT_ROWS)==24 and len(SEARCH_ROWS)==6 and len(COMMON_ROWS)==3 and len(EVAL_ROWS)==48 and len(PAIRED)==42,
      "record cardinality")

# Import only the already audited helper/backend for data regeneration and optional forward replay.
spec = importlib.util.spec_from_file_location("frozen_query_decoder_replay", BASEDIR/"query_decoder.py")
BASE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(BASE)
SOURCE, MODEL, GENERATE, INITIALIZE = BASE.load_backend(ROOT)
PARAMS = {seed:BASE.params_for(SOURCE, seed, INITIALIZE) for seed in SEEDS}

def forward_replay(seed, mask, x, expected, label):
    if not ARGS.tiny_forward:
        return
    take = min(8, len(x))
    out = BASE.forward(MODEL, PARAMS[seed], x[:take], mask)
    same(out["features"], expected[:take], label)
    COUNTS["tiny_forward_calls"] += 1
    COUNTS["tiny_forward_episodes"] += take

def check_head(features, query, y, center, scale, w32, w64, lam, rank, singular, recorded_stationarity, label):
    norm_center, norm_scale = normalizer(features, query)
    same(center, norm_center, label+" center")
    same(scale, norm_scale, label+" scale")
    check(w64.dtype == np.float64 and w32.dtype == np.float32 and np.isfinite(w64).all() and np.isfinite(w32).all(),
          "head dtype/finite")
    same(w64.astype(np.float32), w32, label+" weight cast")
    d32 = design(features, query, center, scale)
    d = d32.astype(np.float64)
    normal = d.T@(d@w64-y) + len(y)*lam*PENALTY*w64
    stationarity = float(np.max(abs(normal))/(1+np.max(abs(d.T@y))))
    close(stationarity, recorded_stationarity, "stationarity")
    check(stationarity <= 1e-7, "stationarity gate")
    rows = len(y)+8 if lam else len(y)
    cutoff = np.finfo(np.float64).eps * max(rows, 8)
    check(singular.shape == (8,) and np.isfinite(singular).all() and (singular >= 0).all(), "singular shape/domain")
    check(np.all(singular[:-1] >= singular[1:]), "singular ordering")
    check(int(rank) == int(np.count_nonzero(singular > cutoff*singular[0])), "rank/cutoff mismatch")
    pred = d32 @ w32
    check(np.isfinite(pred).all() and pred.dtype == np.float32, "prediction finite FP32")
    STATIONS.append(stationarity)
    COUNTS["head_stationarity_checks"] += 1
    return pred, cutoff

ALL_SEARCH = {}
ALL_CANDIDATES = {}
ALL_FITS = {}
for seed in SEEDS:
    with np.load(SOURCE / f"task_run/data_{seed}.npz", allow_pickle=False) as development:
        dev = {key:development[key].copy() for key in ("train_x","train_y","validation_x","validation_y")}
    x, y = dev["train_x"].astype(np.float32), dev["train_y"]
    xv, yv = dev["validation_x"].astype(np.float32), dev["validation_y"]
    q, qv = x[:,-1,4].copy(), xv[:,-1,4].copy()
    check(len(x)==128 and len(xv)==64, "development counts")
    graphs, fixed_proposals = fixed_masks(seed)
    check(COMMON_ROWS[seed]["fixed_random_proposals"] == fixed_proposals, "single random generator")
    previous_baseline = None
    for method in ("random_search16", "adaptive_swap16"):
        archive = arrays(FIT/f"{seed}_{method}_search.npz")
        record = SEARCH_ROWS[seed, method]
        same(archive["query32"], q, "search query")
        same(archive["target64"], y, "search target")
        same(archive["baseline_mask"], graphs["collector16"], "search baseline graph")
        if previous_baseline is not None:
            for k,v in archive.items():
                if k.startswith("baseline_"):
                    same(v, previous_baseline[k], "same common baseline "+k)
        else:
            previous_baseline = archive
        bp, bcut = check_head(archive["baseline_features32"], q, y,
              archive["baseline_center32"][0], archive["baseline_scale32"][0],
              archive["baseline_weights32"][0], archive["baseline_weights64"][0],
              1e-8, archive["baseline_rank"][0], archive["baseline_singular64"][0],
              archive["baseline_stationarity"][0], "baseline")
        bscore = mse(bp,y)
        close(bscore, archive["baseline_train_mse"][0], "baseline_train")
        close(bcut, archive["baseline_relative_cutoff"][0], "baseline_cutoff",0)
        close(bscore, record["shared_baseline_train_mse"], "baseline_record")
        close(bscore, COMMON_ROWS[seed]["train_mse"], "common_record")
        if method == "random_search16":
            COUNTS["shared_baseline_unique"] += 1
            forward_replay(seed, graphs["collector16"], x, archive["baseline_features32"], "common forward")
        check(archive["masks"].shape == (57,8,8) and archive["features32"].shape == (57,128,3), "search NPZ shape")
        scores = []
        for i in range(57):
            sparse(archive["masks"][i])
            prediction, cutoff = check_head(archive["features32"][i], q, y,
              archive["candidate_center32"][i], archive["candidate_scale32"][i],
              archive["candidate_weights32"][i], archive["candidate_weights64"][i],
              1e-8, archive["candidate_rank"][i], archive["candidate_singular64"][i],
              archive["candidate_stationarity"][i], method+str(i))
            value=mse(prediction,y);scores.append(value)
            close(value, archive["candidate_train_mse"][i], "search_train")
            close(cutoff, archive["candidate_relative_cutoff"][i], "search_cutoff",0)
            close(value, record["candidates"][i]["train_mse"], "search_row_score")
            for key, expected in information(archive["masks"][i]).items():
                check(record["candidates"][i][key] == expected, "search graph info "+key)
            forward_replay(seed,archive["masks"][i],x,archive["features32"][i],"search forward")
            COUNTS["search_candidates"]+=1
        # Full independent RNG/proposal replay, including rejected paths/duplicates.
        rng = np.random.default_rng(seed+(902000 if method=="random_search16" else 903000))
        incumbent=graphs["collector16"].copy()
        seen={incumbent.tobytes()};best=-1;bestscore=bscore
        evaluated=duplicates=missing=0
        for index, proposal in enumerate(record["proposals"]):
            check(proposal["proposal"]==index,"proposal sequence")
            if method=="random_search16":
                mask=random_mask(rng);edit=None
            else:
                mask=incumbent.copy()
                receiver=int(rng.integers(8))
                present=[s for s in range(8) if s!=receiver and mask[receiver,s]]
                absent=np.array([s for s in range(8) if not mask[receiver,s]])
                old=int(rng.choice(present));new=int(rng.choice(absent))
                mask[receiver,old]=0;mask[receiver,new]=1
                edit={"receiver":receiver,"removed_sender":old,"added_sender":new}
            check(mask.tobytes().hex()==proposal["mask_hex"],"proposal mask hex")
            key=mask.tobytes()
            if key in seen:
                check(proposal.get("reason")=="duplicate" and proposal.get("edit")==edit,"duplicate rejection")
                duplicates+=1;continue
            if not connected(mask):
                check(proposal.get("reason")=="missing_source_path" and proposal.get("edit")==edit,"path rejection")
                missing+=1;continue
            check(proposal.get("candidate")==evaluated,"candidate sequence")
            same(mask,archive["masks"][evaluated],"RNG proposed mask")
            row=record["candidates"][evaluated]
            check(row["candidate"]==evaluated and row["proposal"]==index and row["edit"]==edit
                  and row["previous_best_index"]==best,"candidate state before accept")
            accepted=scores[evaluated]<bestscore
            check(bool(row["accepted"])==accepted,"strict acceptance")
            seen.add(key)
            if accepted:
                incumbent=mask.copy();best=evaluated;bestscore=scores[evaluated]
            evaluated+=1
        check(evaluated==57 and duplicates==record["rejected_duplicate"] and missing==record["rejected_source_paths"],
              "proposal count semantics")
        check(len(record["proposals"])==record["proposal_count"]<=20000,"proposal ceiling")
        check(best==record["winner_index"]==int(archive["winner_index"])==int(np.argmin([bscore]+scores))-1,
              "baseline-first winner argmin")
        close(bestscore,record["winner_train_mse"],"search_winner_score")
        check(record["queries"]=={"forward_calls":57,"forward_episodes":7296,"head_fits":57},"per-search budget")
        check(record["incremental_cross_edge_forwards"]==912 and record["logical_search_payload_bytes"]==912*128*40*3*4,
              "modeled search payload")
        graphs[method]=incumbent
        ALL_SEARCH[seed,method]=(archive,record)
    # All final readout grids and first validation argmin, without solving anew.
    for graph in GRAPHS:
        a=arrays(FIT/f"{seed}_{graph}_fit.npz")
        c=arrays(FIT/f"{seed}_{graph}_candidate.npz")
        row=FIT_ROWS[seed,graph]
        same(c["mask"],graphs[graph],"final graph")
        same(c["penalty"],PENALTY,"penalty")
        for key, expected in [("train_q32",q),("validation_q32",qv),("train_y64",y),("validation_y64",yv)]:
            same(a[key],expected,key)
        center,scale=normalizer(a["train_features32"],q)
        same(c["center32"],center,"final center")
        same(c["scale32"],scale,"final scale")
        vd=design(a["validation_features32"],qv,center,scale)
        losses=[]
        for i,lam in enumerate(LAMBDAS):
            pred,_=check_head(a["train_features32"],q,y,center,scale,a["grid_weights32"][i],a["grid_weights64"][i],
                lam,a["grid_ranks"][i],a["grid_singular64"][i],a["grid_stationarity64"][i],graph+str(i))
            vpred=vd@a["grid_weights32"][i]
            same(vpred,a["grid_validation_prediction32"][i],"grid validation prediction")
            val=mse(vpred,yv);losses.append(val)
            close(val,a["grid_validation_mse64"][i],"grid_validation_loss")
            COUNTS["grid_candidates"]+=1
        selected=int(np.argmin(losses))
        check(selected==int(c["selected_index"])==row["selected_index"],"validation argmin")
        check(row["selected_lambda"]==LAMBDAS[selected],"selected lambda")
        same(c["weights32"],a["grid_weights32"][selected],"selected w32")
        same(c["weights64"],a["grid_weights64"][selected],"selected w64")
        close(row["validation_mse"],losses[selected],"selected validation")
        close(row["grid_validation_mse"],losses,"grid JSON")
        close(row["train_mse"],mse(design(a["train_features32"],q,center,scale)@c["weights32"],y),"selected train")
        if graph in ("random_search16","adaptive_swap16"):
            sr,record=ALL_SEARCH[seed,graph];winner=record["winner_index"]
            expected=sr["baseline_features32"] if winner<0 else sr["features32"][winner]
            same(a["train_features32"],expected,"search cache winner features")
        elif graph=="collector16":
            same(a["train_features32"],previous_baseline["baseline_features32"],"common cache features")
        for key, expected in information(c["mask"]).items():
            check(row[key]==expected,"final graph info "+key)
        if graph=="no_cross":
            check(a["grid_ranks"][0]==2,"no-cross zero-lambda exact row rank")
        forward_replay(seed,c["mask"],x,a["train_features32"],"final train")
        forward_replay(seed,c["mask"],xv,a["validation_features32"],"final validation")
        ALL_CANDIDATES[seed,graph]=c;ALL_FITS[seed,graph]=a
        COUNTS["validation_argmins"]+=1
    # The five declared information-isolation forward checks.
    gates=arrays(FIT/f"{seed}_gates.npz")
    for name in ("cut_b","no_cross"):
        same(gates[name+"_base32"],gates[name+"_negate_b32"],name+" B exclusion")
    same(gates["no_cross_base32"],gates["no_cross_negate_a32"],"no_cross A exclusion")
    if ARGS.tiny_forward:
        masks=BASE.masks()
        for name in ("cut_b","no_cross"):
            for signal,label in [(None,"base32"),(2,"negate_b32")]+([(0,"negate_a32")] if name=="no_cross" else []):
                xx=xv[:8].copy()
                if signal is not None:xx[:,:,signal]*=np.float32(-1)
                forward_replay(seed,masks[name],xx,gates[name+"_"+label],"information gate")

for index,seed in enumerate(SEEDS):
    for distribution,seeds,amplitude in [("id",IDS,1.),("ood",OODS,1.5)]:
        data=arrays(FRESH/f"{seed}_{distribution}_data.npz")
        xx,yy=GENERATE(seeds[index],1024)
        xx[:,:,[0,2]]*=amplitude;yy*=amplitude;xx=xx.astype(np.float32)
        same(data["x32"],xx,"fresh x generation")
        same(data["y64"],yy,"fresh y generation")
        same(data["q32"],xx[:,-1,4].copy(),"fresh query")
        COUNTS["fresh_dataset_bitwise_regenerations"]+=1
        errors={}
        for graph in GRAPHS:
            row=EVAL_ROWS[seed,distribution,graph]
            p=FRESH/row["artifact"]
            check(sha(p)==row["artifact_sha256"],"fresh artifact hash")
            a=arrays(p);c=ALL_CANDIDATES[seed,graph]
            same(a["y64"],yy,"fresh target")
            same(a["q32"],data["q32"],"fresh Q")
            d=design(a["sink32"],a["q32"],c["center32"],c["scale32"])
            prediction=d@c["weights32"]
            same(prediction,a["prediction32"],"fresh deployed prediction")
            error=(prediction.astype(np.float64)-yy)**2
            same(error,a["squared_error64"],"fresh squared error")
            close(row["mse"],float(error.mean()),"fresh MSE")
            verify_stats(row["mse_summary"],stats(error),"fresh interval")
            close(row["query_minus_mse"],float(error[a["q32"]<0].mean()),"conditional A")
            close(row["query_plus_mse"],float(error[a["q32"]>0].mean()),"conditional B")
            close(row["zero_predictor_mse"],float(np.mean(yy**2)),"zero baseline")
            for key,expected in information(c["mask"]).items():check(row[key]==expected,"fresh graph info")
            pred64=d.astype(np.float64)@c["weights64"]
            PRECISION.append({"seed":seed,"distribution":distribution,"graph":graph,
                 "deployed_mse":float(error.mean()),"same_design_precast_mse":mse(pred64,yy),
                 "maximum_prediction_gap":float(np.max(abs(pred64-prediction.astype(np.float64)))),
                 "selected_head_norm":float(np.linalg.norm(c["weights64"]))})
            errors[graph]=error
            forward_replay(seed,c["mask"],xx,a["sink32"],"fresh encoder")
            COUNTS["fresh_records"]+=1
        for reference in GRAPHS[:-1]:
            row=PAIRED[seed,distribution,"adaptive_swap16_minus_"+reference]
            verify_stats(row,stats(errors["adaptive_swap16"]-errors[reference]),"paired differences")
            COUNTS["paired_records"]+=1

check(BASE.COUNTS["head_fits"]==0,"independent verifier performed a task solve")
# Rehash sealed originals after replay; source/candidate count report records first pass only.
counts_before=COUNTS.copy()
source_checks()
COUNTS.update({k:counts_before[k] for k in ("source_hashes","candidate_hashes")})
means={}
for distribution in ("id","ood"):
    means[distribution]={graph:float(np.mean([EVAL_ROWS[seed,distribution,graph]["mse"] for seed in SEEDS])) for graph in GRAPHS}
result={"schema":"hepta.independent.adaptive-circuit-replay.v1","all_checks_passed":True,
        "fit_source_seal_sha256":sha(FIT/"SOURCE_SEAL.json"),
        "fit_candidates_seal_sha256":sha(FIT/"CANDIDATES_SEAL.json"),
        "fresh_evaluation_sha256":sha(FRESH/"EVALUATION.json"),
        "counts":COUNTS,"maximum_metric_deltas":MAXDELTA,
        "maximum_precast_stationarity":max(STATIONS),
        "search_fallbacks":[{"seed":seed,"method":method,"winner_index":r["winner_index"],
             "train_improvement":r["shared_baseline_train_mse"]-r["winner_train_mse"]}
             for (seed,method),r in SEARCH_ROWS.items()],
        "template_mean_mse":means,"precision_diagnostics":PRECISION,
        "tiny_forward_enabled":ARGS.tiny_forward,
        "wall_seconds":time.perf_counter()-START,"process_cpu_seconds":time.process_time()-CPU,
        "limitations":["Three fixed reservoir templates; no population claim across tasks or users.",
                       "No head is refitted by this independent verifier.",
                       "Tiny replay checks first eight episodes for every retained search/final/fresh graph, not every row's recurrence.",
                       "Logical communication counts are model estimates; no real network throughput was measured."]}
OUT.mkdir(parents=True,exist_ok=True)
(OUT/"INDEPENDENT_REPLAY.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps({"all_checks_passed":True,"counts":COUNTS,"wall_seconds":result["wall_seconds"],
                  "maximum_metric_delta":max(MAXDELTA.values()),"means":means},sort_keys=True))

