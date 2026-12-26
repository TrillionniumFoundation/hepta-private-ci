"""Matched real neural proposals. Only the archived training split labels enter fitting."""
import argparse
import io
import json
import os
from pathlib import Path
import time
import zipfile
from math import fsum, log, exp
os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import numpy as np
import torch
from analyze import EVAL, TRAIN, COST, measure, law, paired, summary
from lazy_check import load_model
from prepare import AFTER, BANK_JSON, bound, sha, dump, write
from risk_value import ARMS, evaluate, differentiable
from saved import check, counts, panel, read_tree, position
from worker import SOURCE


def pack(bundle):
    import joint_recording as rr
    from backtrack_inputs import words
    return b"".join(words(t) for _,t in rr.full_parameters(*bundle))


def clone(bundle):
    import input_model
    import joint_recording as rr
    return input_model.after_model(rr.full_parameters(*bundle),bundle[0].engine)


def scores(tree, targets):
    from neural_media_model import soft_quality
    q = torch.stack([soft_quality(x.mode,x.raw,targets[x.mode]).to(torch.float64)
                     for x in tree.outputs])
    ids = [None]*73
    for leaf in tree.terminals:
        i = position(leaf.path)
        check(ids[i] is None, "duplicate")
        ids[i] = leaf.payload_indices
    values = q[torch.tensor(ids,dtype=torch.int64)]
    return values.sum(1)/8+values.amin(dim=1)/2-q.new_tensor(COST)


def train(initial, features, targets, mode):
    import stateful_recursive as recursive
    from joint_recording import full_parameters
    start = time.monotonic()
    model,body,proj = bundle = clone(initial)
    named = dict(model.named_optimizer_tensors(body,proj))
    check(len(named)==18 and sum(t.numel() for t in named.values())==825228,"active size")
    params = list(named.values())
    opt = torch.optim.Adam(params,lr=.0003,betas=(.9,.999),eps=1e-8,weight_decay=0,foreach=False)
    mask = torch.ones(4)
    history, grads = [],{name:0. for name in named}
    peer_v,peer_g,embed_max = 0.,0.,np.zeros(4)
    for iteration in range(6):
        opt.zero_grad(set_to_none=True)
        terms = []
        for i in TRAIN:
            x = features[i].detach().clone().requires_grad_(True)
            t = recursive.generate_two_step(model,x,mask,body,proj)
            r = scores(t,targets[i])
            logits = [a for _,a in t.policy_logits]
            if mode!="budget" and iteration==0:
                v,w = differentiable(torch,logits,r,mode,peer=True)
                peer_v = max(peer_v,abs((v-w).item()))
                diff = torch.autograd.grad(v-w, [*params,x], retain_graph=True)
                peer_g = max(peer_g,max(a.abs().max().item() for a in diff))
                check(peer_v<=1e-12 and peer_g<=1e-6,"nested/flat mismatch")
            else:
                v = differentiable(torch,logits,r,mode)
            loss = -v if mode=="neutral" else torch.exp(-v)
            terms.append(loss.item())
            loss.backward()
            embed_max = np.maximum(embed_max,x.grad.detach().double().norm(dim=1).numpy())
            del t,x,r,v,loss,logits
        denominator = len(TRAIN) if mode=="neutral" else fsum(terms)
        for name,tensor in named.items():
            check(tensor.grad is not None and torch.isfinite(tensor.grad).all().item(),"missing gradient")
            tensor.grad.div_(denominator)
            grads[name] = max(grads[name],tensor.grad.double().norm().item())
        norm = float(torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True))
        opt.step()
        with torch.no_grad():
            for key,tensor in named.items():
                limit = 1. if key.startswith("phase.U_") or key=="projection.weight" else 4.
                tensor.clamp_(-limit,limit)
        history.append(dict(utility_before=-fsum(terms)/8 if mode=="neutral" else -log(fsum(terms)/8),
                            preclip_norm=norm))
        print(mode,iteration+1,history[-1],flush=True)
    delta = {}
    for (n,t),(m,v) in zip(full_parameters(*initial),full_parameters(*bundle),strict=True):
        check(n==m,"identity")
        diff = (t.detach()-v.detach()).double()
        if n in named:
            delta[n] = int(torch.count_nonzero(diff))
        else:
            check(torch.count_nonzero(diff).item()==0,"unused flow")
    return bundle,dict(sha256=sha(pack(bundle)),seconds=time.monotonic()-start,
                       steps=history,max_block_gradient_norm=grads,changed=delta,
                       max_feature_gradient=embed_max.tolist(),flat_checks=0 if mode=="budget" else 8,
                       flat_value_error=peer_v,flat_max_gradient_error=peer_g)


def roll(batch,cases):
    result = {}
    for mode in ("initial",*ARMS):
        rows = [batch[mode,i] for i in cases]
        ordinary = [r["actual"] for r in rows]
        dyn = -log(fsum(exp(-r["budget"]) for r in rows)/len(cases))
        result[mode] = dict(actual=summary(ordinary),budget=dyn,
                            neutral=fsum(r["neutral"] for r in rows)/len(cases),
                            immediate=summary([r["emit"] for r in rows]))
    contrasts = {}
    for a,b in (("initial","neutral"),("initial","fixed"),("initial","budget"),
                ("neutral","fixed"),("neutral","budget"),("fixed","budget")):
        u,v = ([batch[m,i] for i in cases] for m in (a,b))
        stats = paired([r["actual"] for r in u],[r["actual"] for r in v])
        stats.update(budget_delta=result[b]["budget"]-result[a]["budget"],
                     budget_wins=sum(s["budget"]>r["budget"] for r,s in zip(u,v)),
                     budget_losses=sum(s["budget"]<r["budget"] for r,s in zip(u,v)),
                     changed_actors=sum(j!=k for r,s in zip(u,v) for j,k in zip(r["law"],s["law"])),
                     changed_payloads=[sum(j!=k for r,s in zip(u,v)
                           for j,k in zip(r["media"][m],s["media"][m])) for m in range(4)])
        contrasts[b+"_minus_"+a] = stats
    return dict(arms=result,comparisons=contrasts)


def run(case,bank,offline,out,original=None):
    os.umask(0o077)
    out.mkdir(mode=0o700)
    start = time.monotonic()
    initial,features,guard = load_model(case,out,original)
    import neural_media_codecs as codec
    import stateful_actual as act
    import stateful_actual_records as rec
    from stateful_recursive import FixedPathPrices
    check(sha(pack(initial))==AFTER,"input checkpoint")
    data = zipfile.ZipFile(case/"inputs/panel.zip")
    packets = json.loads(bound(data.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    check([p["split"] for p in packets]==["eval"]*8+["train"]*8,"split")
    def read_targets(i):
        return tuple(bound(data.read(p["name"]),p["sha256"]) for p in packets[i]["targets"])
    y = {i:tuple(codec.decode(m,p) for m,p in enumerate(read_targets(i))) for i in TRAIN}
    fit,trees = {},{}
    for arm in ARMS:
        bundle,fit[arm] = train(initial,features,y,arm)
        guard()
        raw = pack(bundle)
        write(out/(arm+".words"),raw)
        registry = {}
        for i,obs in enumerate(features):
            t = act.generate_actual_two_step(bundle[0],obs,torch.ones(4),bundle[1],bundle[2],
                                             source_profile_sha256=SOURCE,shared_public=registry)
            trees[arm,i] = t
            with zipfile.ZipFile(out/f"{arm}_{i:02d}.zip","x") as f:
                rec.write_generation(t,lambda n,b:f.writestr(zipfile.ZipInfo(n),b))
        check(pack(bundle)==raw,"mutation")
    guard()
    check(len(trees)==48,"forward boundary")
    done = time.monotonic()-start
    idx = json.loads((offline/"index.json").read_bytes())
    full = zipfile.ZipFile(io.BytesIO(bound((offline/"panel.zip").read_bytes(),idx["archive"]["sha256"])))
    check(json.loads(full.read("run.json"))["arms"]["11"]["checkpoint"]==AFTER,"control")
    items, targets = panel(bank)
    fees = FixedPathPrices(.125,8/256,(4/256,8/256,8/256,16/256),1/256,
                           "research fee","one charge per delivered trajectory")
    batch,diags = {},[]
    for arm in ("initial",*ARMS):
        for i,item in enumerate(items):
            if arm=="initial":
                raw = full.read(f"11_{i:02d}.zip")
                score = json.loads(full.read(f"11_{i:02d}.json"))
            else:
                t = trees[arm,i]
                score = rec.evaluation_record(t,rec.score_actual_tree(t,read_targets(i),fees))
                write(out/f"{arm}_{i:02d}.json",dump(score))
                raw = (out/f"{arm}_{i:02d}.zip").read_bytes()
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                rows = read_tree(z.read,score,item,targets,i)
                g = json.loads(z.read("GENERATION.json"))
            k = [counts(p) for p in g["policy_nodes"]]
            p = np.array(k)/16
            r = [float(v["gross"][i])-COST[j] for j,v in enumerate(rows)]
            b = dict(actual=measure(rows,i,law(rows)),emit=measure(rows,i,{0:1.}),law=k,
                     media=[[v["sha256"] for v in g["payloads"] if v["mode_index"]==j] for j in range(4)])
            for obj in ARMS:
                b[obj],d = evaluate(p,r,obj)
                diags.extend(d)
            check(abs(b["fixed"]-b["actual"]["ce"])<1e-12 and
                  abs(b["neutral"]-b["actual"]["gross"]+b["actual"]["fee"])<1e-12,"recursion")
            batch[arm,i] = b
    return dict(checkpoint=AFTER,fit=fit,trained_trees=48,reference_trees=16,training_passes=144,
                first_evaluation_read_after_s=done,elapsed_seconds=time.monotonic()-start,
                martingale=dict(solves=len(diags),**{k:(min if k=="min_eigen" else max)(
                    r[k] for r in diags) for k in diags[0]}),
                evaluation=roll(batch,EVAL),train=roll(batch,TRAIN))


if __name__=="__main__":
    p = argparse.ArgumentParser()
    for k in ("case","bank","offline","out","result"):
        p.add_argument(k,type=Path)
    p.add_argument("--original",type=Path)
    a = p.parse_args()
    result = run(a.case,a.bank,a.offline,a.out,a.original)
    with a.result.open("x") as f:
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False),file=f)
