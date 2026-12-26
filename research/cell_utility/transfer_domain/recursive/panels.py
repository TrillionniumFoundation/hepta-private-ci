"""Locked routing on different assistant implementations and workflow archives."""
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy.sparse import csr_matrix

from neuro_joint.peers.gossip.transfer.policy import archive as mini
from prefix import DOMAINS,root,split
from ..adapt import WORKFLOW
from ..freeze import empty_audit,matrix,project
from ..score import read_target,decide,readout
from ..switch import FILES
from ..visibility import aligned,agent_view
from .fit import controls,require
from .integer import exact,gates,path
from .study import collect,evidence
from .exact_study import metrics

HERE = Path(__file__).parent
ARM = ("source","integer","soft","membership","span","known")


def others(repository,folder):
    panels = {}
    for name in (*DOMAINS,"telecom"):
        keys,batches = mini(repository,name)
        hold = split(keys)[1]
        x,ids = [],[]
        for k in hold:
            eps = [batches[k,j] for j in range(4)]
            for ep in agent_view(eps):
                pairs = list(project(ep,empty_audit()))
                x.extend(pairs)
                ids.extend([k]*len(pairs))
        z,y = matrix(x)
        require(set(ids)==set(hold),"mini coverage")
        panels[name+"-mini"] = name,(z,y[:,1],np.array(ids))
    allowed = set(panels["telecom-mini"][1][2])
    for mode,pins in {"default":WORKFLOW,**FILES}.items():
        for who in ("gpt","o4"):
            episodes,_ = read_target(folder,who,pins,"_telecom-workflow_"+mode+"_")
            view,y,ids,_ = aligned(episodes)
            keep = np.isin(ids,list(allowed))
            require(set(ids[keep])==allowed,"missing task")
            panels[who+"-"+mode] = "telecom",(view["agent"][keep],y[keep],ids[keep])
    require(len(panels)==11,"incomplete matrix")
    return panels


def effect(diff,draw):
    if np.all(diff==diff[0]):
        bounds = [float(diff[0])]*4
    else:
        tail = .025/11
        bounds = np.quantile(diff[draw].mean(axis=1),[tail,.025,.975,1-tail]).tolist()
    return dict(mean=float(diff.mean()),ci=bounds[1:3],adjusted=[bounds[0],bounds[3]])


def assess(x,y,ids,domain,labels,draw,parent,soft,hard,anchor,m,sparse):
    flags = gates(x,domain=="telecom",anchor,m)
    branch = (sparse@x.T!=0).any(axis=0)
    require(np.array_equal(branch,flags["span"]),"sparse drift")
    u,v = x@parent,x@soft
    choices = dict(source=u,integer=x@hard,soft=v)
    choices.update({k:np.where(mask[:,None],v,u) for k,mask in flags.items()})
    a = np.empty_like(u)
    a[branch] = x[branch]@soft
    a[~branch] = x[~branch]@parent
    require(np.array_equal(a,choices["span"]),"selection changed scores")
    scores = {}
    ref = metrics(u,y,ids)
    for arm in ARM:
        z = choices[arm]
        data = metrics(z,y,ids)
        d = data-ref
        b,h = effect(d[:,0],draw),effect(d[:,1],draw)
        def passes(key):
            if domain in DOMAINS:
                return b[key][1]<=.005 and h["mean"]>=-.005
            return b[key][1]<0 and h["mean"]>=0
        scores[arm] = dict(evidence(data),brier_delta=b,hit_delta=h,passed=passes("ci"),
                    adjusted_pass=passes("adjusted"),changes=int((decide(z)!=decide(u)).sum()),
                    routes=int(flags[arm].sum()) if arm in flags else None)
    require(labels==sorted(set(ids)),"paired roster")
    return dict(domain=domain,roster=root(labels),tasks=len(labels),steps=len(y),scores=scores)


def timing(x,m,sparse,old,adapt):
    ns = {k:[] for k in ("dense","sparse","source")}
    rng = np.random.default_rng(24122674)
    for _ in range(8):
        for kind in rng.permutation(list(ns)).tolist():
            start = time.perf_counter_ns()
            if kind=="source":
                z = x@old
            else:
                branch = ((x@m!=0).any(axis=1) if kind=="dense" else
                          (sparse@x.T!=0).any(axis=0))
                z = np.empty((len(x),2),dtype=np.int64)
                z[branch] = x[branch]@adapt
                z[~branch] = x[~branch]@old
            ns[kind].append(time.perf_counter_ns()-start)
    return {k:v[1:] for k,v in ns.items()}


def run(archive,folder,binary,repo):
    raw,p0,chunks,prior,_ = collect(archive,folder)
    m,den = exact(raw)
    heads,span = controls(raw,p0,chunks)
    soft = heads["soft"][-1]
    anchor = raw.astype(np.int64)
    exact_heads,_ = path(anchor,p0,chunks,m,anchor[:1])
    integer = exact_heads[-1]
    registered = root([p0.tolist(),soft.tolist(),integer.tolist(),m.tolist()])
    require(max(den)==1 and m.shape==(65,20),"basis drift")
    sparse = csr_matrix(m.T)
    legacy = json.loads((HERE/"integer_results.json").read_bytes())
    prior_reports = {}
    rng = np.random.default_rng(24122674)
    draws = {}
    rosters = {}
    def score(panel,domain):
        x,y,ids = panel
        labels = sorted(set(ids))
        if domain not in draws:
            draws[domain] = rng.integers(0,len(labels),(12000,len(labels)))
            rosters[domain] = labels
        return assess(x,y,ids,domain,rosters[domain],draws[domain],p0,soft,integer,anchor,m,sparse)
    for name,panel in prior.items():
        domain = name if name in DOMAINS else "telecom"
        r = score(panel,domain)
        for k in ARM:
            past = legacy["summary"][name]["scores"][k]
            require(all(r["scores"][k][v]==past[v] for v in ("hit","brier","tie")),"prior drift")
        prior_reports[name] = r
    shifted = others(repo,folder)
    new = {k:score(v,d) for k,(d,v) in shifted.items()}
    x = np.vstack([v[0] for _,v in shifted.values()])
    unique = np.unique(x,axis=0)
    for w in (p0,soft,integer):
        require(np.array_equal(readout(binary,[w.T.tolist()],unique),unique@w),"native scores")
    old = {row.tobytes() for d,(z,y,ids) in shifted.values() if d in DOMAINS for row in z}
    target = {row.tobytes() for d,(z,y,ids) in shifted.values() if d not in DOMAINS for row in z}
    both = old&target
    common = np.array([row.tobytes() in both for row in unique])
    overlap = unique[common]
    same = overlap@p0
    edited = overlap@soft
    shared = dict(original=len(old),transfer=len(target),both=len(same),
                  changes=int((decide(same)!=decide(edited)).sum()),
                  different_scores=int((same!=edited).any(axis=1).sum()))
    counts = {k:{field:sum(int(a["scores"][k][field]) for a in new.values())
                 for field in ("passed","adjusted_pass")} for k in ARM}
    return dict(registered=registered,previous=prior_reports,panels=new,counts=counts,
                primary=counts["span"]["passed"]==11,overlap=shared,rows=len(x),distinct=len(unique),
                bytes=dict(dense=m.nbytes,csr=sum(t.nbytes for t in
                    (sparse.indices,sparse.indptr,sparse.data))),timing=timing(x,m,sparse,p0,soft))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
