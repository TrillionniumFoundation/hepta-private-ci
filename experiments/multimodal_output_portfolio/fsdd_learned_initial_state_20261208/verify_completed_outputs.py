"""Reconstruct every code mixture on all 1,071 text labels and decode original media."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import torch


def check(v, msg):
    if not v:
        raise ValueError(msg)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def indexed(folder):
    entries=read(folder/"ALL_FILES.json")
    rows=entries["files"]
    check(entries["excludes_only_itself"] is True and len(rows)==len({r["path"] for r in rows}),"Index population")
    expected={r["path"]:(r["bytes"],r["sha256"]) for r in rows}
    found={}
    for tree,dirs,files in os.walk(folder,followlinks=False,onerror=lambda e: (_ for _ in ()).throw(e)):
        for name in dirs:check(not (Path(tree)/name).is_symlink(),"Link")
        for name in files:
            p=Path(tree)/name;check(not p.is_symlink() and p.is_file(),"Nonregular file")
            if p!=folder/"ALL_FILES.json":
                found[p.relative_to(folder).as_posix()]=(p.stat().st_size,sha(p))
    check(found==expected,"Original phase file bytes or population")
    return {"files_including_index":len(found)+1,"bytes_including_index":sum(a for a,b in found.values())+(folder/"ALL_FILES.json").stat().st_size,
            "original_index_sha256":sha(folder/"ALL_FILES.json"),"complete_sha256":sha(folder/"COMPLETE.json")}


def load(p):
    return torch.load(p,weights_only=True,map_location="cpu")


def soft(z):
    w=np.exp(z-z.max(-1,keepdims=True));return w/w.sum(-1,keepdims=True)


def verify(args):
    torch.set_num_threads(1);torch.set_num_interop_threads(1)
    observed={}
    for i in ("TEMPLATES",*(f"CACHE-{i}" for i in range(4)),"FIT"):
        observed[i]=indexed(args.study/i)
    stages=("initial","warm_ce","final_ce","final_proper")
    fit=args.study/"FIT";result=read(fit/"COMPLETE.json")
    check(result["protocol_sha256"]=="8e9573f2a5b9ecb40362093e1cd125fbd580f95cc4cf671d2a80795fb0a9429d","Profile")
    check(sha(args.codec)=="fbf7c0b0561d6cd0c38e606f3475b40f526e629dc8a17e1e7a02e090c512ca33","Registered codec")
    spec=importlib.util.spec_from_file_location("v2_recorded_codec",args.codec);codec=importlib.util.module_from_spec(spec);spec.loader.exec_module(codec)
    with np.load(args.study/"TEMPLATES/ACOUSTIC_TEMPLATES.npz") as d:
        x=d["features"].reshape(420,1024).astype(np.longdouble)/16;tpl=d["template_logits"].astype(np.longdouble);labels=d["labels"]
        nearest=d["nearest"]
    cases=read(args.study/"TEMPLATES/CASES.json")
    check(len(cases)==420 and set(x["split"] for x in cases[320:])=={"evaluation"},"Input cases")
    banks=np.concatenate([load(args.study/f"CACHE-{i}/FEATURES.pt").numpy() for i in range(4)],axis=0).astype(np.longdouble)
    check(banks.shape==(420,11,2,64),"Original bank population")
    aggregate={};media_count=0;worst=0.;cache_count=0
    for j in range(4):
        seen={(r["index"],r["code"],r["core_replicate"]) for r in read(args.study/f"CACHE-{j}/TRANSITIONS.json")}
        check(seen=={(i,c,r) for i in range(105*j,105*j+105) for c in range(-1,10) for r in (0,1)},"Original branch coverage")
        cache_count+=len(seen)
    for arm,grid in result["results"].items():
        path=fit/arm
        external=arm=="external_dtw_reference"
        state=(None if external else load(path/"CHECKPOINTS.pt"))
        if not external:
            check(len(read(path/"UPDATE_LOG.json"))==160 and set(state)==set(stages),"Update/checkpoint population")
        for stage,summary in grid.items():
            original=read(path/f"{stage}.json")
            check(original["statistics"]==summary and len(original["rows"])==100,"Original endpoint")
            if not external:
                params={k:v.numpy().astype(np.longdouble) for k,v in state[stage].items()}
                fixed_original=arm=="original_frozen_encoder"
                probs=np.ones((420,1)) if fixed_original else soft(tpl+x@params["gate_w"]+params["gate_b"])
                fb=banks[:,0:1] if fixed_original else banks[:,1:]
                logits=fb@params["head_w"].T+params["head_b"]
                a,b=soft(logits[:,:,:,:63]),soft(logits[:,:,:,63:])
            else: probs=soft(tpl)
            qvalues=[];hits=[];empirical_mixture_penalties=[];actual=greedy=0
            for n,case in enumerate(cases):
                label=int(labels[n])*17;counts=1 if external else 2
                if external:
                    v=np.zeros(1071,dtype=np.longdouble);v[np.arange(10)*17]=probs[n]
                    law=[v,v]
                else:
                    law=[]
                    for r in range(2):
                        joint=np.einsum("k,ki,kj->ij",probs[n],a[n,:,r],b[n,:,r]).reshape(-1)
                        law.append(joint)
                check(all(np.abs(v.sum()-1)<1e-13 for v in law),"Full native text law")
                p=(law[0][label]+law[1][label])/2
                q=(5-2*p+np.dot(law[0],law[1]))/6
                hits.append(p);qvalues.append(q)
                empirical_mixture_penalties.append(np.sum((law[0]-law[1])**2)/24)
                if n<320:continue
                row=original["rows"][n-320];check(row["git_blob"]==case["git_blob"] and row["digit"]==case["digit"],"Case")
                predicted=int(np.argmax(law[0]+law[1]));pair=[predicted//17,predicted%17]
                check(row["mixture_greedy"]==pair,"Complete alphabet mixture argmax")
                worst=max(worst,float(abs(row["paired_q"]-q)),float(abs(row["target_probability"]-p)))
                check(worst<3e-11,"Individual full-enumeration q or hit error")
                files=path/stage/case["git_blob"]
                obs,hashes=codec.read_observation(files)
                check(row["media_sha256"]==hashes and set(codec.FILES.values())=={f.name for f in files.iterdir()},"Original decoded media")
                lab=obs["text"].reshape(-1).tolist();check(row["delivered"]==lab,"Actual labels")
                media_count+=4;actual+=lab==[case["digit"],0];greedy+=pair==[case["digit"],0]
            avg=float(np.mean(qvalues[320:]));h=float(np.mean(hits[320:]))
            check(abs(avg-summary["mean_q"])<3e-11 and abs(h-summary["mean_target_probability"])<3e-11
                  and abs(1/avg-summary["H_plugin"])<3e-11 and summary["sampled_correct"]==actual and summary["mixture_greedy_correct"]==greedy,
                  "End-to-end aggregate")
            if not external:check(abs(np.mean(qvalues[:320])-summary["train_q"])<3e-11,"Training q")
            aggregate[arm+"_"+stage]={"q":avg,"H_plugin":1/avg,"target_p":h,"heldout_empirical_two_core_q_minus_cross_q":float(np.mean(empirical_mixture_penalties[320:])),
                  "sampled_correct":actual,"mixture_greedy_correct":greedy}
    check(media_count==5200 and len(aggregate)==13 and cache_count==9240,"Complete study")
    return {"protocol_sha256":result["protocol_sha256"],"original_phases":observed,"all_1071_label_joint_distributions_verified":10920,
            "native_endpoints":12,"template_endpoints":1,"independent_complete_heldout_bundle_decodes":1300,"media_artifacts":media_count,
            "original_hepta_cache_transitions_admitted":cache_count,"maximum_heldout_q_or_hit_absolute_error":worst,"all_endpoints":aggregate,
            "one_nearest_correct":int(np.sum(nearest[320:]==labels[320:])),
            "new_physical_core_transitions":0,"new_deliveries":0,"new_optimizer_steps":0,"new_provider_calls":0,
            "verification_source_sha256":sha(Path(__file__))}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("study",type=Path);p.add_argument("codec",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();r=verify(a)
    with a.output.open("x") as f:json.dump(r,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
    print(json.dumps(r,sort_keys=True))
