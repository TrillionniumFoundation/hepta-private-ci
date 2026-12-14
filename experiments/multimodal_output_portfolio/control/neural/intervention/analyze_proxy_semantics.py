#!/usr/bin/env python3
"""Post-hoc finite-template quality/semantic diagnostic, NumPy only."""
import argparse, hashlib, itertools, json, math, pathlib, time
import numpy as np

RESULT_SHA = "7943a92e405e43d8d62f0c6489a36e09fda1b1c739cb7406ef544b4d8f894a8a"
MARGIN = 1e-6

def digest(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()

def dictionary():
    f = np.array(list(itertools.product(range(4), repeat=3)))
    a, b, c = f.T
    amplitude, phase = .4 + .15*c, b/4
    tokens = np.stack([a,b,c,(a+b+c)%8],axis=1)
    text = np.eye(8,dtype=np.float32)[tokens].reshape(64,32)
    t = np.arange(32)/32
    audio = amplitude[:,None]*np.sin(2*np.pi*((a[:,None]+1)*t+phase[:,None]))
    y,x = np.mgrid[-1:1:6j,-1:1:6j]
    cx,cy = (a-1.5)/2,(b-1.5)/2
    image = amplitude[:,None,None]*np.exp(-((x-cx[:,None,None])**2+(y-cy[:,None,None])**2)/.25)
    video = np.stack([amplitude[:,None,None]*np.exp(-((x-cx[:,None,None]-.15*k*(c[:,None,None]-1.5))**2+(y-cy[:,None,None])**2)/.25) for k in range(3)],axis=1)
    vals = [text,audio,image.reshape(64,-1),video.reshape(64,-1)]
    return f,tokens,[q.astype(np.float32).astype(np.float64) for q in vals]

def log_softmax(z):
    v = z-z.max(axis=-1,keepdims=True)
    return v-np.log(np.exp(v).sum(axis=-1,keepdims=True))

def utility(loss):
    q = np.exp(-loss)
    return .55*q.mean(axis=-1)+.45*q.prod(axis=-1)

def decode(pred,tokens,templates):
    lp = log_softmax(pred[0].reshape(-1,4,8))
    scores = [-sum(lp[:,j,tokens[:,j]] for j in range(4))/4]
    scores += [np.mean((pred[m][:,None]-templates[m][None])**2,axis=-1) for m in range(1,4)]
    return np.stack([s.argmin(axis=1) for s in scores],axis=1)

def losses(pred,target):
    lp = log_softmax(pred[0].reshape(-1,4,8))
    ids = target[0].reshape(-1,4,8).argmax(axis=-1)
    ce = -np.take_along_axis(lp,ids[...,None],axis=-1).squeeze(-1).mean(axis=1)/math.log(8)
    return np.stack([ce]+[((pred[m]-target[m])**2).mean(axis=1)/(1. if m==1 else .25) for m in range(1,4)],axis=1)

def summarize(u,l,factor,truth):
    matches = factor == truth[...,None]
    q = np.exp(-l)
    gradients = .55/4*q + .45*q.prod(axis=-1,keepdims=True)
    shares = gradients/gradients.sum(axis=-1,keepdims=True)
    flat_u, flat_n = u.reshape(-1),matches.sum(axis=-1).reshape(-1)
    cov = np.mean((flat_u-flat_u.mean())*(flat_n-flat_n.mean()))
    denom = float(flat_u.std()*flat_n.std())
    return dict(mean_utility=float(u.mean()),mean_loss=l.reshape(-1,4).mean(axis=0).tolist(),
                factor_accuracy=matches.reshape(-1,4).mean(axis=0).tolist(),
                mean_correct_modalities=float(matches.sum(axis=-1).mean()),
                all_four_correct=float(matches.all(axis=-1).mean()),
                all_four_agree=float((factor==factor[...,:1]).all(axis=-1).mean()),
                mean_loss_gradient_share=shares.reshape(-1,4).mean(axis=0).tolist(),
                utility_correct_modality_pearson=None if denom==0 else float(cov/denom))

def main(args):
    started = time.perf_counter()
    folder,out = pathlib.Path(args.input),pathlib.Path(args.output)
    if out.exists(): raise ValueError("output must not already exist")
    raw = folder/"result.json"
    if digest(raw)!=RESULT_SHA: raise ValueError("result identity mismatch")
    result=json.loads(raw.read_text())
    table=folder/"request_tables.npz"
    if digest(table)!=result["tables_sha256"]: raise ValueError("table identity mismatch")
    factors,tokens,templates=dictionary()
    prior_mask = ~((factors[:,0]==3)&(factors[:,1]==3))
    assert int(prior_mask.sum())==60
    marg=templates[0][prior_mask].mean(axis=0).reshape(4,8)
    marg=np.maximum(marg,1e-12); marg/=marg.sum(axis=1,keepdims=True)
    constants=[np.log(marg).reshape(1,32)]+[v[prior_mask].mean(axis=0,keepdims=True) for v in templates[1:]]
    hamming=(tokens[:,None]!=tokens[None]).sum(axis=-1)
    hamming[np.eye(64,dtype=bool)]=100
    minimum_hamming=int(hamming.min())
    assert minimum_hamming==2
    thresholds=np.full((64,4),minimum_hamming*math.log(2)/(4*math.log(8)))
    nearest=[]
    for m in range(1,4):
        distance=((templates[m][:,None]-templates[m][None])**2).sum(axis=-1)
        np.fill_diagonal(distance,np.inf)
        near=distance.argmin(axis=1); nearest.append(near)
        thresholds[:,m]=distance[np.arange(64),near]/(4*templates[m].shape[1]*(1. if m==1 else .25))
    assert bool((thresholds>0).all())
    witness=[np.log(.9*templates[0]+.1/8)]
    witness += [.75*templates[m]+.25*templates[m][nearest[m-1]] for m in range(1,4)]
    witness_loss=losses(witness,templates); witness_ids=decode(witness,tokens,templates)
    assert bool((witness_loss<thresholds-MARGIN).all())
    assert bool((witness_ids==np.arange(64)[:,None]).all())
    certificate_count=np.zeros(4,dtype=np.int64); disagreements=np.zeros(4,dtype=np.int64)
    max_utility_error=0.; max_surrogate_bound_error=0.; rows=[]; baselines={}
    with np.load(table,allow_pickle=False) as arrays:
        for split in ("iid","ood"):
            truth=arrays[split+"_target_factor"].astype(int)
            target=[arrays[f"{split}_target_{m}"].astype(float) for m in range(4)]
            for m in range(4): assert np.array_equal(target[m],templates[m][truth])
            pp=[np.broadcast_to(v,(len(truth),v.shape[1])) for v in constants]
            loss=losses(pp,target); u=utility(loss); decoded=decode(pp,tokens,templates)
            baselines[split]=summarize(u,loss,decoded,truth)
            baselines[split].update(requests=len(truth),predicted_factors=decoded[0].tolist(),present_factor_ids=sorted(set(truth.tolist())))
            baseline_u=u
            for run in result["runs"]:
                for context in ("initial_only","latest"):
                    stem=f'{run["seed"]}_{run["mode"]}_{run["training_arm"]}_{split}_{context}'
                    loss=arrays[stem+"_loss"].astype(float)
                    u=arrays[stem+"_utility"].astype(float)
                    decoded=arrays[stem+"_factor"].astype(int)
                    assert loss.shape==(21,len(truth),4) and u.shape==(21,len(truth)) and decoded.shape==loss.shape
                    calculated=utility(loss)
                    err=float(np.abs(calculated-u).max()); max_utility_error=max(max_utility_error,err)
                    assert err<=2e-6
                    q=np.exp(-loss); lower=np.maximum(0,(calculated-.4125)/.5875)
                    excess=float(np.maximum(0,lower-q.min(axis=-1)).max())
                    max_surrogate_bound_error=max(max_surrogate_bound_error,excess)
                    assert excess<=1e-12
                    certified=loss<thresholds[truth][None]-MARGIN
                    correct=decoded==truth[None,:,None]
                    certificate_count+=certified.sum(axis=(0,1))
                    disagreements+=(certified&~correct).sum(axis=(0,1))
                    record=dict(seed=run["seed"],mode=run["mode"],training_arm=run["training_arm"],context=context,split=split)
                    record["all_paths"]=summarize(u,loss,decoded,truth)
                    record["stop"]=summarize(u[0],loss[0],decoded[0],truth)
                    record["stop"]["utility_minus_constant"]=float((u[0]-baseline_u).mean())
                    record["stop"]["fraction_utility_above_constant"]=float((u[0]>baseline_u).mean())
                    record["paths"]=[]
                    for k,path in enumerate(result["paths"]):
                        s=summarize(u[k],loss[k],decoded[k],truth)
                        s.update(path=path,utility_minus_constant=float((u[k]-baseline_u).mean()))
                        record["paths"].append(s)
                    best=u.argmax(axis=0); counts=correct.sum(axis=-1)
                    record["retrospective_no_cost_utility_oracle"]=dict(
                        scope="Uses true labels, not a deployable baseline.",
                        utility=float(u.max(axis=0).mean()),
                        utility_minus_constant=float((u.max(axis=0)-baseline_u).mean()),
                        mean_correct_modalities=float(counts[best,np.arange(len(truth))].mean()),
                        mean_maximum_correct_modalities=float(counts.max(axis=0).mean()),
                        fraction_less_correct_than_some_path=float((counts[best,np.arange(len(truth))]<counts.max(axis=0)).mean()))
                    rows.append(record)
    assert not bool(disagreements.any())
    threshold_grid=np.array([0.,.25,.5,1.])
    sharp_u=.4125+.5875*threshold_grid
    sharp_err=float(np.abs(np.maximum(0,(sharp_u-.4125)/.5875)-threshold_grid).max())
    report=dict(schema="synthetic-proxy-semantic-calibration-v1",complete=True,posthoc_descriptive=True,
        source_sha256=digest(__file__),protocol_sha256=digest(args.protocol),input_result_sha256=RESULT_SHA,
        input_tables_sha256=digest(table),inputs_unchanged=True,seconds=time.perf_counter()-started,
        baseline=dict(training_support_count=60,text_floor=1e-12,logit_and_continuous_predictions=[x[0].tolist() for x in constants],splits=baselines),
        semantic_sufficient_conditions=dict(minimum_text_hamming=minimum_hamming,loss_thresholds=thresholds.tolist(),
            margin=MARGIN,synthetic_positive_modalities=int(witness_ids.size),certified_modalities=certificate_count.tolist(),
            certificate_disagreements=disagreements.tolist(),scope="Known template semantics only; retained float32 losses, diagnostic not outward rounding."),
        utility_checks=dict(maximum_recomputation_error=max_utility_error,
            maximum_lower_bound_excess=max_surrogate_bound_error,sharp_bound_witness_error=sharp_err,
            one_loss_one_three_zero=float(utility(np.array([1.,0.,0.,0.]))),
            four_losses_quarter=float(utility(np.full(4,.25)))),
        row_count=len(rows),rows=rows,
        scope="No policy selection or model updates. Paths and contexts share requests; descriptive values are not independent replication.")
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    brief={k:report[k] for k in ("schema","complete","source_sha256","protocol_sha256","input_result_sha256","seconds","utility_checks","row_count")}
    brief["baseline"]=baselines
    brief["semantic_sufficient_conditions"]={k:report["semantic_sufficient_conditions"][k] for k in ("minimum_text_hamming","margin","synthetic_positive_modalities","certified_modalities","certificate_disagreements")}
    brief["groups"]=[]
    for mode,arm,context,split in itertools.product(("hepta","ordinary"),("initial_only","latest"),("initial_only","latest"),("iid","ood")):
        group=[r for r in rows if (r["mode"],r["training_arm"],r["context"],r["split"])==(mode,arm,context,split)]
        brief["groups"].append(dict(mode=mode,training_arm=arm,context=context,split=split,models=len(group),
            mean_stop_utility_minus_constant=float(np.mean([r["stop"]["utility_minus_constant"] for r in group])),
            positive_stop_models=sum(r["stop"]["utility_minus_constant"]>0 for r in group),
            mean_utility_oracle_minus_constant=float(np.mean([r["retrospective_no_cost_utility_oracle"]["utility_minus_constant"] for r in group])),
            mean_stop_factor_accuracy=np.mean([r["stop"]["factor_accuracy"] for r in group],axis=0).tolist(),
            mean_gradient_share=np.mean([r["all_paths"]["mean_loss_gradient_share"] for r in group],axis=0).tolist(),
            mean_utility_oracle_semantic_regret_fraction=float(np.mean([r["retrospective_no_cost_utility_oracle"]["fraction_less_correct_than_some_path"] for r in group]))))
    brief.update(analysis_path=str(out),analysis_bytes=out.stat().st_size,analysis_sha256=digest(out))
    summary=out.with_name(out.stem+"_summary.json")
    summary.write_text(json.dumps(brief,indent=2,allow_nan=False)+"\n")
    print(json.dumps(brief,indent=2,allow_nan=False))
    return 0

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("input","output","protocol"): parser.add_argument("--"+name,required=True)
    raise SystemExit(main(parser.parse_args()))
