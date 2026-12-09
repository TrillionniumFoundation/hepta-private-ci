"""Rebuild route Grams by independent first-step groups and evaluate leave-two-groups-out selection."""
from itertools import combinations
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import torch

from fit_retained_policy_mixture_v2 import solve, sha, check, load, write


def vector(obs):
    return np.concatenate([(obs[n].ravel().astype(float)/s)/np.sqrt(obs[n].size)
                           for n,s in (("image",255.),("audio",32767.),("video",255.))])


def main(a):
    sys.path.insert(0,str(a.base))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.observable_codec_v3 import read_observation
    prior=load(a.replay/"RESULT.json")
    check(sha(a.replay/"RESULT.json")=="e38a08e5620efacdc193b8874ed280d09a76f649c5e3176c7b28a4b1b54ae443","original replay")
    check(sha(a.replay/"LEAF_IDENTITIES.json")==prior["leaf_identity_sha256"],"leaf registry")
    expected={(r["block"],r["arm"],tuple(r["address"])):r["generation_sha256"] for r in load(a.replay/"LEAF_IDENTITIES.json")}
    protocol=load(a.protocol)
    metrics=[]
    duplicates=0
    for public in prior["per_visible_input"]:
        leaves={}
        for b in public["blocks"]:
            root=a.study/f"BLOCK-{b:02d}"/"RAW"
            check(sha(root/"COMPLETE_TREE.json")==protocol["blocks"][b]["complete_tree_sha256"],"original block")
            provenance=load(root/"COMPLETE_TREE.json")["files"]
            def admit(p):
                rec=provenance[str(p.relative_to(root))]
                check(p.stat().st_size==rec["bytes"] and sha(p)==rec["sha256"],"original member "+p.name)
                return p
            for arm,mode in enumerate(prior["arms"]):
                folder=root/("recursive_value-"+mode)
                lookup={}
                for p in (folder/"native"/"QUERIES").glob("*-leaf/GENERATION.pt"):
                    lookup.setdefault(provenance[str(p.relative_to(root))]["sha256"],[]).append(p)
                for f in folder.glob("event-*.json"):
                    e=load(admit(f))
                    if e.get("role")!="offline-conditional-evaluation":continue
                    row=e["data"];addr=tuple(row["address"]);h=expected[(b,mode,addr)]
                    check(row["public_id"]==public["public_id"] and row["native_generation_packet_sha256"]==h,"bound address")
                    ps=lookup[h]
                    hashes=[]
                    for p in ps:
                        hashes.append(tuple(sha(admit(v)) for v in sorted((p.parent/"MEDIA").iterdir())))
                    check(all(v==hashes[0] for v in hashes),"ambiguous different media for one packet")
                    duplicates+=len(ps)-1
                    orig=torch.load(admit(ps[0]),map_location="cpu",weights_only=True)
                    obs,_=read_observation(ps[0].parent/"MEDIA")
                    z=[v.numpy().astype(float) for v in orig["text_probabilities"]]
                    key=(b,addr[2],arm,addr[3])
                    check(key not in leaves,"duplicate physical address")
                    leaves[key]=(vector(obs),z[0]/z[0].sum(),z[1]/z[1].sum(),row["conditional_kernel"])
        order=sorted(leaves); n=len(public["blocks"])*4
        check(len(order)==16*n,"exact 4 actions x 4 leaves for each independent prefix group")
        Z,A,B,v=(np.stack(x) for x in zip(*(leaves[k] for k in order),strict=True))
        hv=v.reshape(n,4,4).mean(-1)
        dist=np.maximum(0,(Z*Z).sum(1)[:,None]+(Z*Z).sum(1)[None,:]-2*(Z@Z.T))
        p=A@A.T;r=B@B.T
        K=np.zeros_like(dist)
        for s in (.1,.3,1.):
            e=np.exp(-1/(2*s*s))
            K+=np.exp(-dist/(2*s*s))*(p+e*(1-p))*(r+e*(1-r))/3
        cross=K.reshape(n,4,4,n,4,4).mean(axis=(2,5)).transpose(0,2,1,3)
        grams=cross.mean(axis=(0,1))
        origG=np.array(public["G"]); dh=float(np.max(np.abs(hv.mean(0)-public["h"])))
        dg=float(np.max(np.abs(grams-origG)))
        check(max(dg,dh)<2e-13,"independent Gram or target expectation")
        selfavg=np.mean([cross[i,i] for i in range(n)],axis=0)
        U=(n*grams-selfavg)/(n-1)
        penalty=grams-U
        check(np.linalg.eigvalsh(penalty).min()>-1e-12,"V minus U PSD variance identity")
        popt=np.array(public["best_feasible_mixture"]["weights"])
        uq=float((5+popt@U@popt-2*popt@hv.mean(0))/6)
        folds=[]
        for l,r in combinations(range(n),2):
            train=[i for i in range(n) if i not in (l,r)]
            trainG=cross[np.ix_(train,train)].mean(axis=(0,1)); trainh=hv[train].mean(0)
            sol=solve(trainG,trainh)
            mix=np.array(sol["weights"])
            one=int(((5+trainG.diagonal()-2*trainh)/6).argmin())
            def val(w):
                return float((5-w@(hv[l]+hv[r])+w@cross[l,r]@w)/6)
            folds.append({"held_out_prefix_groups":[l,r],"train_mixture":mix.tolist(),"train_dual_gap":sol["numerical_gap"],
                          "selected_single":one,"held_out_mix_q":val(mix),"held_out_selected_single_q":val(np.eye(4)[one]),
                          "held_out_reference_fixed_text_image_q":val(np.eye(4)[0])})
        metrics.append({"blocks":public["blocks"],"mass":public["mass"],"public_id":public["public_id"],"independent_root_groups":n,
                        "original_V_gram_error":dg,"original_h_error":dh,"U_gram":U.tolist(),"V_minus_U_eigenvalues":np.linalg.eigvalsh(penalty).tolist(),
                        "original_fitted_mixture_same_data_U_q":uq,"original_fitted_mixture_V_q":public["best_feasible_mixture"]["q"],
                        "fold_means":{key:float(np.mean([w[key] for w in folds])) for key in
                          ("held_out_mix_q","held_out_selected_single_q","held_out_reference_fixed_text_image_q")},"folds":folds})
    out={"conditional_groups":metrics,"averages_weighted_by_original_public_draws":
         {k:float(sum(v["mass"]*v["fold_means"][k] for v in metrics)) for k in metrics[0]["fold_means"]},
         "fold_count":sum(len(v["folds"]) for v in metrics),"repeated_generation_sha_addresses_in_same_arm_lookup":duplicates,
         "source_sha256":sha(Path(__file__)),"zero_new_model_calls":True,"zero_new_sampling":True,
         "scope":"Exploratory exhaustive leave-two-independent-prefix-groups-out reuse. Folds overlap and are not replicates; four original public draws and three distinct public classes. Training selects a PSD V-statistic mixture; held-out pair uses cross-group criterion. All numbers remain conditional on the sampled finite development population."}
    write(a.out,out)
    print(out["averages_weighted_by_original_public_draws"],out["fold_count"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("base","study","replay","protocol","out"):p.add_argument("--"+k,type=Path,required=True)
    main(p.parse_args())
