"""Capped semantic updates with reverse top-K preservation under unknown-image appends."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits

from study import (ARMS,HERE,SEEDS,document_codes,enc,gate,hash_order,lexical_active,npread,
                   proxy,semantic_hits,sha,subsample)


def profile(mat,eligible,threshold,kind,coeff):
    flags=np.broadcast_to(eligible,mat.shape).ravel()
    return gate(mat.ravel(),flags,threshold,kind,coeff).reshape(mat.shape)


def paired_strengths(data,req,target,vis,state,seed):
    docs,codes=document_codes(data["tok"],state["idf"],state["svd"])
    lex=(docs[target]@docs.T).toarray()
    rv=normalize(np.c_[vis[req],np.ones(len(req))]@state[f"reg{seed}"])
    paired=.50*lex+.35*(codes[target]@codes.T)+.15*(rv@codes.T)
    return {"lex":lex,"paired":paired},lexical_active(data["tok"],data["tok"][target])


def make_proxy_gates(model,k,data,seq,target,protected_keys,protected_txt,curve):
    from bilateral import directions_and_floors
    from groups import ViewUnion
    from views import views,key_bank
    k_all,_,docs=enc(model,data)
    mirror,_=key_bank(model.img,views(data["img"][seq])["horizontal"])
    center=torch.cat((k_all[seq],mirror)); owner=torch.arange(len(seq)).repeat(2)
    dist=torch.cdist(center,center,compute_mode="donot_use_mm_for_euclid_dist")
    dist.masked_fill_(owner[:,None]==owner[None,:],float("inf"))
    radii=torch.minimum(.49*dist.min(1).values,.95*torch.cdist(center,protected_keys,
                  compute_mode="donot_use_mm_for_euclid_dist").min(1).values)
    gate_i=ViewUnion(model.img.readout,center,radii,docs[target],curve,"equity")
    _,idx,rad=directions_and_floors(docs[target],protected_txt)
    return (gate_i.gates(k_all)*(rad>0)[idx]).numpy()


def setup(root,compact,stage,state):
    from deploy import load_bilateral
    from save_models import load_model
    bank=compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs/checkpoints.pt"
    coef=npread(compact/"compact_weights.npz")["curve"];curve=torch.from_numpy(coef)
    seal=json.loads((HERE/"calibration_seal.json").read_text())
    if stage=="fit":
        raw=npread(root/"working/train_dev.npz")
        assert sha(root/"working/train_dev.npz")==seal["training_archive"]
        order=hash_order(raw["image_ids"][:2048],"hcsn-semantic-fit-1130")
        fit=subsample(raw,order[:1024]);data=subsample(raw,order[1024:])
        seq=hash_order(data["ids"],"hcsn-semantic-proxy-1130")[:128]
        assert data["ids"][seq].tolist()==seal["proxy_ids"]
        target=np.array([np.flatnonzero(data["owner"]==i)[np.argmin(data["capids"][data["owner"]==i])] for i in seq])
    else:
        p1=npread(root/"working/cohort.npz");p2=npread(root/"working/external_512.npz")
        assert sha(root/"working/cohort.npz")==json.loads((root/"working/price-17/seal.json").read_text())["binding"]["cohort_sha256"]
        assert sha(root/"working/external_512.npz")==json.loads((root/"direct/external_source.json").read_text())["prepared_sha"]
        g1=subsample(p1,np.arange(2304,len(p1["images"])));g2=subsample(p2,np.arange(len(p2["images"])))
        data={"img":torch.cat((g1["img"],g2["img"])),**{k:np.concatenate((g1[k],g2[k])) for k in ("ids","tok","capids")},
              "owner":np.r_[g1["owner"],len(g1["ids"])+g2["owner"]]}
        supplied=json.loads((compact/"view_results.json").read_text())["rows"]
        assert not set(data["ids"])&set(seal["split_training_image_ids"]+seal["calibration_image_ids"])
    for seed in SEEDS:
        parent=load_model(bank,"price",seed)
        if stage=="fit":
            kp,vp,tp=enc(parent,fit)
            vis,base=proxy(parent,data,seq,target,kp,tp,curve)
            gates=make_proxy_gates(parent,kp,data,seq,target,kp,tp,curve)
            original=None
        else:
            use=supplied[str(seed)]
            seq=np.array([data["ids"].tolist().index(i) for i in use["ordered_image_ids"]])
            target=np.array([data["capids"].tolist().index(i) for i in use["target_caption_ids"]])
            k,vi,tt=enc(parent,data);vis=vi.numpy();original=(vi@tt.T).numpy()
            net=load_bilateral(seed); _,im,tx=enc(net,data);base=(im@tx.T).numpy()
            read=net.img.readout; eligible=(read.assignment@read.enabled.float())>0
            gates=(read.cells.gates(k)*eligible).numpy()
        assert (np.sum(gates>0,axis=1)<=1).all()
        sources,allowed=paired_strengths(data,seq,target,vis,state,seed)
        yield seed,data,seq,target,base,gates,sources,allowed,coef,original


def active_context(base,gates,seq,target,owner,K):
    active=np.flatnonzero(gates.max(1)>0)
    inp=base[active].astype(float)
    tau=np.partition(base[seq],-K,axis=0)[-K].astype(float)
    old_idx=np.setdiff1d(np.arange(len(base)),seq)
    # fixed prior incumbent faces all candidates in every comparison.
    return {"idx":active,"base":inp,"assignment":gates[active].argmax(1),
            "weight":gates[active].max(1).astype(float),"headroom":np.maximum(tau-inp,0),
            "guard":np.nextafter(tau.astype(np.float32),np.float32(-np.inf)).astype(float),
            "old":old_idx,"old_active":np.isin(active,old_idx),"old_arg":inp.argmax(1),
            "query_base":base[seq].astype(float),"lookup":{v:i for i,v in enumerate(active)}}


def written(ctx,qgate,lam):
    factor=lam*ctx["weight"][:,None]*qgate[ctx["assignment"]]
    room=ctx["headroom"]
    d=.99*room*(-np.expm1(-factor/np.where(room>0,room,1.)))
    return np.where(room>0, np.minimum(ctx["base"]+d,ctx["guard"][None,:]),ctx["base"])


def row_results(ctx,s,seq,target,owner):
    rows=ctx["query_base"].copy()
    for j,i in enumerate(seq):
        if i in ctx["lookup"]: rows[j]=s[ctx["lookup"][i]]
    hits=semantic_hits(rows,seq,target,owner)
    ref=rows[np.arange(len(rows)),target].copy()
    rows[np.arange(len(rows)),target]=-np.inf
    return {"strict":int((ref>rows.max(1)).sum()),"other_r5":float(hits.mean()),
            "old_image_flips":int(np.sum((s.argmax(1)!=ctx["old_arg"])&ctx["old_active"])),
            "per_image":hits.tolist()}


def reverse_diagnostics(base,s,ctx,seq,target,owner,original,K):
    out=base.astype(float);out[ctx["idx"]]=s
    old=~np.isin(owner,seq)
    v=np.partition(base,-K,axis=0)[-K]
    boundary=base>=v
    new=(out>=v)
    changed=base!=out
    # This tests the complete tie group at the actual K-th boundary, not an argmax id.
    violation=np.any((new!=boundary)|(boundary&changed),axis=0)
    float_out=out.astype(np.float32)
    fp_viol=np.any(((float_out>=v)!=boundary)|(boundary&(float_out!=base)),axis=0)
    rest=np.setdiff1d(np.arange(len(base)),seq)
    return {"old_caption_count":int(old.sum()),"old_reverse_top1_flips":int((out.argmax(0)[old]!=base.argmax(0)[old]).sum()),
            "all_caption_topK_score_or_tie_set_changes":int(violation.sum()),"K":K,
            "float32_topK_score_or_tie_set_changes":int(fp_viol.sum()),
            "old_image_parent_vs_method_flips":int((out[rest].argmax(1)!=original[rest].argmax(1)).sum()),
            "additional_old_image_count":len(rest),"additional_old_images_inside_support":int(ctx["old_active"].sum()),
            "reverse_old_top5_set_changes_vs_bilateral":int(np.any(
            (np.sort(np.argpartition(out[:,old],-5,axis=0)[-5:],axis=0)!=
             np.sort(np.argpartition(base[:,old],-5,axis=0)[-5:],axis=0)),axis=0).sum()),
            "affected_score_entries":int(changed.sum())}


def main():
    ap=argparse.ArgumentParser();ap.add_argument("stage",choices=("fit","eval"));ap.add_argument("root",type=Path);ap.add_argument("compact",type=Path)
    opt=ap.parse_args();root=opt.root.resolve();compact=opt.compact.resolve()
    sys.path.insert(0,str(compact));sys.path.insert(0,str(compact.parents[1]/"hcsn_prospective_walls_20261130/coco_pairs"))
    state=npread(HERE/"semantic_state.npz"); result={}
    source=HERE/"local_calibration_seal.json"
    baseline_seal=json.loads((HERE/"calibration_seal.json").read_text())
    assert sha(HERE/"semantic_state.npz")==baseline_seal["semantic_state_sha"]
    if opt.stage=="eval":
        fixed=json.loads(source.read_text())
        assert fixed["source_sha"]==sha(Path(__file__)) and fixed["parent_seal"]==sha(HERE/"calibration_seal.json")
    torch.set_num_threads(1)
    for seed,d,seq,target,base,gates,st,allow,coef,parent in setup(root,compact,opt.stage,state):
        rows={};chosen={};owner=d["owner"]
        for K in (1,5):
            ctx=active_context(base,gates,seq,target,owner,K)
            start=row_results(ctx,ctx["base"],seq,target,owner)
            rows["bilateral"]=start
            for kind in ARMS:
                label=f"{kind}_k{K}"
                if opt.stage=="fit":
                    options=[]
                    for nm,mat in st.items():
                        for quant in (.5,.8,.95,.99):
                            th=float(np.quantile(mat[:,allow],quant))
                            qg=profile(mat,allow,th,kind,coef)
                            for lam in (0.,.025,.075,.15,.30):
                                s=written(ctx,qg,lam)
                                met=row_results(ctx,s,seq,target,owner);met.pop("per_image")
                                if met["strict"]>=start["strict"] and met["old_image_flips"]<=.05*len(ctx["old"]):
                                    options.append({"family":kind,"strength":nm,"threshold":th,"quantile":quant,"amp":lam,"cal":met})
                    chosen[label]=max(options,key=lambda o:(o["cal"]["other_r5"],-o["cal"]["old_image_flips"],-o["amp"]))
                else:
                    f=fixed["seeds"][str(seed)]["chosen"][label]
                    qg=profile(st[f["strength"]],allow,f["threshold"],kind,coef);s=written(ctx,qg,f["amp"])
                    rows[label]=dict(**row_results(ctx,s,seq,target,owner),**reverse_diagnostics(base,s,ctx,seq,target,owner,parent,K))
            if opt.stage=="eval":
                # The oracle knows which captions belong to each specific enrolled image.
                qg=(owner[None,:]==seq[:,None])&allow[None,:]
                s=written(ctx,qg,.30)
                rows[f"oracle_k{K}"]=dict(**row_results(ctx,s,seq,target,owner),**reverse_diagnostics(base,s,ctx,seq,target,owner,parent,K))
        result[str(seed)]={"chosen":chosen,"rows":rows}
        print(seed,opt.stage,[(k,round((v["cal"] if opt.stage=="fit" else v)["other_r5"],3)) for k,v in (chosen if opt.stage=="fit" else rows).items()],flush=True)
    info={"source_sha":sha(Path(__file__)),"parent_seal":sha(HERE/"calibration_seal.json"),
          "protocol_sha":sha(HERE/"LOCAL_PROTOCOL.md"),"seeds":result}
    if opt.stage=="fit": source.write_text(json.dumps(info,indent=2,allow_nan=False)+"\n")
    else:
        info["local_calibration_sha"]=sha(source)
        rng=np.random.default_rng(20261130); draws=rng.integers(0,len(seq),size=(20000,len(seq)))
        summary={}
        for key in next(iter(result.values()))["rows"]:
            rr=[r["rows"][key] for r in result.values()]
            a=np.stack([r["per_image"] for r in rr])
            b=np.stack([r["rows"]["bilateral"]["per_image"] for r in result.values()])
            dd=(a-b).mean(0)
            summary[key]={"r5":float(a.mean()),"paired_delta":float(dd.mean()),
                          "paired95":np.quantile(dd[draws].mean(1),[.025,.975]).tolist(),
                          "strict_sum":sum(r["strict"] for r in rr),
                          "old_image_flips":sum(r["old_image_flips"] for r in rr)}
        info["summary"]=summary
        (HERE/"local_held_results.json").write_text(json.dumps(info,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    with torch.inference_mode(),threadpool_limits(limits=1):main()
