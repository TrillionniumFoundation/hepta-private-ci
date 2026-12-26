"""Frozen training-only inhibitory graph and threshold ablation."""
import json
from pathlib import Path
import sys

import numpy as np

from hia_online.check import require
from hia_online.joint import native_joint
from hia_online.study_pair import score
from hia_online.study_joint import moments
from moments import native
from prefix import DOMAINS,Q,read,root,split,task_root
from transfer_domain.freeze import TEACHERS,empty_audit,project
from transfer_domain.score import read_target
from transfer_domain.visibility import agent_view
from ..study import outcome,paired

HERE = Path(__file__).parent
VARIANTS = ("trace","ring","learned","home","ring_home","learned_home")


def rows(eps,d,t):
    episodes,y,keys = [],[],[]
    for ep in agent_view(eps):
        seq = list(project(ep,empty_audit()))
        if seq:
            k = task_root(d,ep["task_id"])
            episodes.append(dict(scope=root(["neuro-joint-v1",k,t,ep["trial"]]),
                                 features=[x for x,_ in seq]))
            y.extend(a for _,a in seq)
            keys.extend([k]*len(seq))
    return episodes,y,keys


def source(archive):
    episodes,y = [],[]
    for d in DOMAINS:
        for t in TEACHERS:
            ids,eps = read(archive,d,t)
            allowed = set(split(ids)[0])
            keep = [e for e in eps if task_root(d,e["task_id"]) in allowed and
                    e["reward_info"]["reward"]==1]
            seq,labels,_ = rows(keep,d,t)
            episodes.extend(seq)
            y.extend(labels)
    require(len(y)==7725,"training rows")
    return episodes,np.array(y)


def edge_map(seq):
    common = np.zeros((64,64),dtype=np.int64)
    for e in seq:
        z = np.array(e["features"])
        common += z[1:].T@z[:-1]
    np.fill_diagonal(common,0)
    return [int(m.argmax()) if m.max() else None for m in common]


def recurrence(seq,edges,mode):
    # Integer inputs in binary64. All internal divisions before rint are powers of two.
    lengths = np.array([len(e["features"]) for e in seq])
    ux = np.asarray([row for e in seq for row in e["features"]])
    starts = np.cumsum(lengths)-lengths
    out = np.zeros_like(ux)
    count = np.zeros(len(out),dtype=np.int64)
    old,previous,rate,threshold = np.zeros((4,len(seq),64))
    adaptive = mode.endswith("home")
    link = [64 if v is None else (j+63)%64 if mode.startswith("ring") else v
            for j,v in enumerate(edges)]
    for i in range(max(lengths)):
        idx = np.where(lengths>i)[0]
        positions = starts[idx]+i
        x = ux[positions]*float(Q//2)
        old[idx] = np.rint(old[idx]/2)+x
        penalty = 0
        if mode.startswith(("learned","ring")):
            penalty = np.rint(np.c_[previous[idx],np.zeros(len(idx))][:,link]/2)
        a = old[idx]-penalty-threshold[idx]
        selected = np.argsort(-a,axis=1,kind="stable")[:,:12]
        active = np.zeros_like(a)
        np.put_along_axis(active,selected,np.take_along_axis(a,selected,axis=1),axis=1)
        active = np.maximum(active,0)
        count[positions] = (np.rint(x*active/Q).sum(axis=1)>4*Q).astype(np.int64)
        previous[idx] = out[positions] = active
        if adaptive:
            rate[idx] = np.rint(rate[idx]*.75)+(active>0)*(Q//4)
            temp = threshold[idx]+np.rint((rate[idx]-12*Q/64)/4)
            count[positions] += ((temp<0)|(temp>Q)).sum(axis=1)
            threshold[idx] = np.clip(temp,0,Q)
    return out,count


def new_first(seq):
    result = []
    for e in seq:
        prev = np.zeros(64,dtype=np.int64)
        for row in e["features"]:
            mask = np.asarray(row)
            order = np.argsort(-(mask*(2-prev)),kind="stable")[:12]
            z = np.zeros_like(prev)
            z[order] = mask[order]
            result.append(z)
            prev = mask
    return np.asarray(result)


def activation(binary,seq,edges):
    data = native(binary,dict(encoder=root("visible-64-v1"),episodes=seq,sources=edges))
    raw = np.asarray([x for e in seq for x in e["features"]])
    signals = dict(raw=raw,priority=new_first(seq))
    audit = {}
    for mode in VARIANTS:
        receipt = data[mode]
        expected,p = recurrence(seq,edges,mode)
        actual = np.asarray(receipt["activations"])
        require(np.array_equal(expected,actual) and np.array_equal(p,receipt["projections"]),
                "recurrence "+mode)
        require(len(seq)==len(receipt["terminal"]),"terminal")
        signals[mode] = (actual>0).astype(np.int64)
        audit[mode] = dict(config=receipt["config"],terminal=root(receipt["terminal"]),
                           projection_count=int(p.sum()))
    profile = {k:dict(active=int(a.sum()),changed_from_trace=int(np.any(a!=signals["trace"],axis=1).sum()))
               for k,a in signals.items()}
    return {k:np.c_[a,np.ones(len(a),dtype=np.int64)] for k,a in signals.items()},dict(
           rows=len(raw),episodes=len(seq),profile=profile,receipt=audit)


def compare(keys,y,correct):
    names = ("raw","trace","home","ring_home","priority","learned","ring")
    mapping = {"trace":correct["learned_home"],**{"vs_"+k:correct[k] for k in names}}
    v = paired(keys,y,mapping)["variants"]
    cmp = {k:v["vs_"+k] for k in names}
    primary = names[:5]
    passed = all(cmp[k][m]["trace_minus"]>=0 for k in primary for m in ("hit","balanced"))
    passed = passed and cmp["ring_home"]["balanced"]["interval"][0]>0
    return dict(learned_home=v["trace"],controls=cmp,passed=bool(passed))


def run(chain,toolchain,compiler,archive,folder,bin_dir):
    seq,y = source(archive)
    edges = edge_map(seq)
    variants,audit = activation(bin_dir/"adaptive",seq,edges)
    groups = {k:moments(x,np.eye(2,dtype=np.int64)[y]) for k,x in variants.items()}
    groups["pooled"] = groups.pop("raw")
    heads,info = native_joint(chain,toolchain,compiler,groups)
    heads["raw"] = heads.pop("pooled")
    matched = sum(int(v==(i+63)%64) for i,v in enumerate(edges))
    output = dict(solver=info,edges=sum(v is not None for v in edges),edge_inventory=root(edges),
                  shared_edges=matched,training=audit,panels={})
    prior = json.loads((HERE.parent/"results.json").read_bytes())
    for teacher in ("o4","gpt"):
        eps,_ = read_target(folder,teacher)
        seq,labels,keys = rows(eps,"telecom",teacher)
        labels = np.asarray(labels)
        views,checks = activation(bin_dir/"adaptive",seq,edges)
        stats = {k:score(bin_dir/"replay",x,labels,heads[k].T) for k,x in views.items()}
        for k in ("raw","trace"):
            require(stats[k]==prior["panels"][teacher]["score"][k]["none"],"baseline "+k)
        correct = {k:outcome(x,labels,heads[k]) for k,x in views.items()}
        output["panels"][teacher] = dict(stats=stats,audit=checks,comparison=compare(keys,labels,correct))
    output["passes"] = all(p["comparison"]["passed"] for p in output["panels"].values())
    return output


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
