"""Check all endpoint statistics using only saved arrays and integer data."""
import argparse
from pathlib import Path
from collections import defaultdict,Counter
from math import log
import hashlib
import json
import numpy as np

HERE = Path(__file__).resolve().parent


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def validate(observed, computed):
    assert set(observed)==set(computed),(set(observed),set(computed))
    for key in observed:
        if isinstance(computed[key],dict):
            validate(observed[key],computed[key])
        else:
            assert abs(observed[key]-computed[key])<1e-11,(key,observed[key],computed[key])


def bounds(groups,labels):
    n=0
    pair_count=0
    cap=0
    loss=0.
    for group in groups:
        freq=Counter(labels[group])
        cap+=max(freq.values())
        n+=len(group)
        pair_count+=sum(v*(len(group)-v) for v in freq.values())
        loss+=sum(v*log(len(group)/v) for v in freq.values())
    return dict(samples=n,groups=len(groups),max_correct=cap,max_accuracy=cap/n,
                min_mean_ce=loss/n,disagreeing_label_pairs=pair_count//2)


def groups(raw,labels,obs):
    output={}
    for tag,columns in (("both",[0,1,14,15]),("last",[14,15]),("first",[0,1])):
        sets=defaultdict(list)
        for i,a in enumerate(raw):
            sets[tuple(a[columns])].append(i)
        amb=[r for r in sets.values() if len(set(labels[r]))>1]
        validate(obs[tag],dict(all=bounds(list(sets.values()),labels),conflict=bounds(amb,labels)))
        output[tag]=amb
    return output


def verify_one(labels,base,transformed,partitions):
    def confidence(logits):
        return 1./np.exp(logits-logits.max(1)[:,None]).sum(1)
    confidence_diff=confidence(base)-confidence(transformed)
    pred=base.argmax(1)
    after=transformed.argmax(1)
    match=pred==labels
    ties=int((abs(confidence_diff)<=1e-12).sum())
    wins=int((confidence_diff>1e-12).sum())
    measured=dict(n=len(labels),correct=int(match.sum()),top1_changed=int((pred!=after).sum()),
                  orientation_correct=wins,orientation_ties=ties,
                  orientation_rate=(wins+.5*ties)/len(labels),
                  reversed_interior_correct=int((after==labels).sum()))
    for key,sets in partitions.items():
        total=0
        majority_beaten=0
        pairs=0
        ce=0.
        count=0
        for group in sets:
            hits=Counter(labels[group][match[group]])
            count+=sum(hits.values())
            total+=len(group)
            majority_beaten+=int(sum(hits.values())>max(Counter(labels[group]).values()))
            pairs+=sum(v*(sum(hits.values())-v) for v in hits.values())
            m=base[group]
            ce+=np.log(np.exp(m-m[np.arange(len(group)),labels[group],None]).sum(1)).sum()
        measured[key]=dict(n=total,correct=count,accuracy=count/total,mean_ce=float(ce/total),
                           exceeds_group_cap=majority_beaten,recovered_diff_label_pairs=pairs//2)
    return measured


def check(folder,data,baseline,hx):
    import audit
    x,y,split=audit.load_data(data)
    raw=np.rint((x+1)*50).astype(np.uint8).reshape(-1,16)
    result=audit.read(folder/"RESULT.json")
    assert sha(folder/"REVERSED.npz")==result["reversed_sha256"]
    assert sha(HERE/"ENDPOINT_MANIFEST.json")==result["manifest"]
    for file,h in audit.read(HERE/"ENDPOINT_MANIFEST.json")["files"].items():
        assert sha(HERE/file)==h
    sets={}
    output={}
    count=0
    for idx,part in enumerate(("validation","public"),1):
        obs=result["parts"][part]
        sets[part]=groups(raw[split==idx],y[split==idx],obs["limits"])
        output[part]=dict(limits=obs["limits"],models={})
    with np.load(folder/"REVERSED.npz",allow_pickle=False) as reverse:
        for prior,t in ((baseline,"base"),(hx,"hx")):
            assert sha(prior/"RESULT.json")==result["prior"][t]
            assert sha(prior/"SCORES.npz")==audit.read(prior/"RESULT.json")["evidence"]["SCORES.npz"]
            with np.load(prior/"SCORES.npz",allow_pickle=False) as previous:
                for k in previous.files:
                    if not k.endswith("_updates"):
                        continue
                    name=k.removesuffix("_updates")
                    z=previous[k]
                    for idx,part in enumerate(("validation","public"),1):
                        d=verify_one(y[split==idx],z[split==idx],reverse[name+"_"+part],sets[part])
                        record=result["parts"][part]["models"][name]
                        validate(record,d)
                        count+=1
                        arm=name.split("_")[0]
                        row=output[part]["models"].setdefault(arm,dict(orientation=[],top1_changed=[],
                                    reversed_correct=[],conflict_correct=[],conflict_ce=[],
                                    conflict_pairs=[],majority_beaten=[]))
                        for out,key in (("orientation","orientation_rate"),("top1_changed","top1_changed"),
                                        ("reversed_correct","reversed_interior_correct")):
                            row[out].append(d[key])
                        for out,key in (("conflict_correct","correct"),("conflict_ce","mean_ce"),
                                        ("conflict_pairs","recovered_diff_label_pairs"),("majority_beaten","exceeds_group_cap")):
                            row[out].append(d["both"][key])
    assert count==66 and all(len(o["models"])==11 for o in output.values())
    return dict(result_sha256=sha(folder/"RESULT.json"),model_partitions=count,
                checks=output,passed=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("folder","data","baseline","hx"):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    print(json.dumps(check(args.folder,args.data,args.baseline,args.hx),indent=2,allow_nan=False))

