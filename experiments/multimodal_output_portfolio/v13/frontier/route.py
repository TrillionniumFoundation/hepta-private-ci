"""Learn a small feasible policy class from training-only continuation tables."""
import argparse
from collections import Counter
import json
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.datasets import load_digits
import torch

from frontier import (BUDGET, ETA, LABEL_FEE, PRICE, example, fingerprint,
                      initialize, label_terms, load_original, media_errors, media_moment)
from enumerate_control import matrix


def ce(moment):
    return -math.log(float(np.mean(moment))) / ETA


@torch.no_grad()
def features(api, model, public, seed):
    # No target or future innovation appears in this signature.
    direction = int(public["tokens"][0,0] == ord("r"))
    state = model.encode(public)
    shared,_ = model.advance(state,"shared",public,
                             core_generator=torch.Generator().manual_seed(seed))
    return direction, state.context[0].numpy(), shared.shared[0].numpy()


def bins(obs, centroids, stage):
    return np.array([2*item[0]+int(np.argmin(
        ((centroids[item[0]]-item[stage])**2).sum(1))) for item in obs])


def fit(api, model, rows, seed):
    paths, costs, loss, _, _, _ = matrix(api,model,rows,seed)
    moments = np.exp(ETA * (loss + PRICE*costs))
    observations = [features(api,model,p,seed+10*i) for i,(p,t,_) in enumerate(rows)]
    teachers = {}
    fixed = int(moments.mean(0).argmin())
    for name, stage in (("initial",1), ("after_shared",2)):
        centers = np.array([[np.mean([obs[stage] for obs,(_,t,_) in zip(observations,rows,strict=True)
                                      if obs[0]==r and int(t["text"][1])==d],axis=0)
                             for d in range(2)] for r in range(2)])
        assignment = bins(observations,centers,stage)
        ids = [int(moments[assignment==g].mean(0).argmin()) if np.any(assignment==g)
               else fixed for g in range(4)]
        teachers[name] = (stage,centers,ids)
    return paths,fixed,teachers


@torch.no_grad()
def render(api, model, public, seed, path):
    """Single-example ordinary forward and byte codec, no gradient replay."""
    rng = torch.Generator().manual_seed(seed)
    budget = api.budget.ServiceBudget(BUDGET).charge("encode")
    state = model.encode(public)
    for action in path.split():
        ctrl = api.control.ControlContext(budget.remaining,BUDGET,horizon=4)
        idx = api.model.ACTIONS.index(action)
        if not model.action_mask(state,ctrl,budget.mask())[0,idx]:
            raise ValueError("Illegal continuation")
        budget = budget.charge(action)
        state,_ = model.advance(state,action,public,core_generator=rng)
    if not state.stopped:
        raise ValueError("Missing STOP")
    budget = budget.charge("delivery")
    sampled,_,_ = model.sample(state,torch.Generator().manual_seed(seed+2))
    q = api.codec.quantize_sample({k:v[0].numpy() for k,v in sampled.items()})
    with TemporaryDirectory() as tmp:
        media,hashes = api.codec.write_observation(q,Path(tmp)/"media")
    return media, hashes, state, budget


@torch.no_grad()
def actual(api, model, public, target, seed, path):
    media, hashes, state, budget = render(api,model,public,seed,path)
    y = {k:torch.from_numpy(media[k].astype(float)) / (32767 if k=="audio" else 255)
         for k in ("image","audio","video")}
    errors = media_errors(y,target)
    m = media_moment(errors)
    factor,fixed,_,_ = label_terms(model.outputs(state),target,budget.spent)
    wrong = int((torch.from_numpy(media["text"])!=target["text"]).sum())
    return {"marginal":float(m*factor),"emitted":float(m*fixed)*math.exp(ETA*LABEL_FEE*wrong),
            "both_right":wrong==0, "hashes":hashes, **{k:float(v) for k,v in errors.items()}}


def settlement(api, model, rows, seed, fit_result):
    paths, fixed, teachers = fit_result
    obs = [features(api,model,p,seed+10*i) for i,(p,_,_) in enumerate(rows)]
    plans = {"fixed":np.full(len(rows),fixed),"immediate":np.full(len(rows),paths.index("shared stop"))}
    for name,(stage,centers,ids) in teachers.items():
        plans[name] = np.array(ids)[bins(obs,centers,stage)]
    # Freeze all choices before computing any test losses.
    plan_sha = fingerprint({k:arr.tolist() for k,arr in plans.items()})
    alternatives, costs, loss, law, _, _ = matrix(api,model,rows,seed)
    if paths != alternatives:
        raise ValueError("Feasibility changed between splits")
    risk = np.exp(ETA * (loss + PRICE*costs))
    output = {"samples":len(rows),"choices_sha256":plan_sha, "actor_ce":ce((risk*law).sum(1)),
              "clairvoyant_ce":ce(risk.min(1)),"best_fixed_posthoc_ce":ce(risk.mean(0).min()),
              "best_fixed_posthoc":paths[int(risk.mean(0).argmin())]}
    cache = {}
    for name,indices in plans.items():
        records = []
        for i,(j,(p,t,_)) in enumerate(zip(indices,rows,strict=True)):
            if (i,j) not in cache:
                cache[i,j] = actual(api,model,p,t,seed+10*i,paths[j])
            records.append(cache[i,j])
        difference = np.abs(risk[np.arange(len(rows)),indices] - [r["marginal"] for r in records])
        if difference.max()>1e-10:
            raise ArithmeticError("Batched table disagrees with single-example codec")
        output[name] = {"paths":dict(Counter(paths[i] for i in indices)),
                        "max_batch_codec_error":float(difference.max()),
                        "marginal_ce":ce([r["marginal"] for r in records]),
                        "emitted_ce":ce([r["emitted"] for r in records]),
                        "episode_sha256":fingerprint(records),
                        "credits":float(costs[indices].mean()),
                        "pair_matches":sum(r["both_right"] for r in records),
                        "errors":{k:float(np.mean([r[k] for r in records]))
                                  for k in ("image","audio","video")}}
    output["distinct_codec_bundles_executed"] = len(cache)
    output["raw_zero_filled_input_mse"] = {
        k:float(np.mean([float((p[k][0]-t[k]).square().mean()) for p,t,_ in rows]))
        for k in ("image","audio","video")}
    output["silence_mse"] = float(np.mean([float(t["audio"].square().mean()) for _,t,_ in rows]))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--fsdd",required=True,type=Path)
    parser.add_argument("--checkpoint",required=True,type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with TemporaryDirectory() as tmp:
        api = load_original(args.source,Path(tmp)/"original")
        model = initialize(api)
        model.load_state_dict(torch.load(args.checkpoint,map_location="cpu",weights_only=True))
        digits = load_digits()
        train = [example(args.fsdd,digits,i) for i in range(96)]
        fitted = fit(api,model,train,230000)
        choices = {k:[fitted[0][i] for i in row[2]] for k,row in fitted[2].items()}
        print("training-only routes",choices,file=sys.stderr,flush=True)
        result = {"model_sha256":api.digest(model.state_dict()), "fit_samples":len(train),
                  "fit_seed":230000,"fixed":fitted[0][fitted[1]],"route_table":choices}
        source_ids = [r[2] for r in train]
        for label,count,fresh,seed in (("fresh_recordings",40,True,940000),
                                       ("held_speakers",20,False,910000)):
            test = [example(args.fsdd,digits,i,True,fresh=fresh) for i in range(count)]
            source_ids.extend(r[2] for r in test)
            for column in zip(*source_ids,strict=True):
                if len(column) != len(set(column)):
                    raise ValueError("Repeated input across train / evaluation")
            result[label] = settlement(api,model,test,seed,fitted)
        result["input_sha256"] = fingerprint(source_ids)
        print(json.dumps(result,indent=2,allow_nan=False,sort_keys=True))
