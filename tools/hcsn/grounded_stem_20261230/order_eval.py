"""Predict first, audit the recovered graph, then update physical query-order coefficients."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import numpy as np
from . import order_editor as o, sparse_observe as obs
from .scale_replay import require

HERE=o.f.af.HERE


def lock():
    h=HERE/"ORDER_FROZEN.sha256"
    for path in (h,HERE/"SPARSE_FROZEN.sha256",HERE/"ALIAS_FROZEN.sha256"):
        for line in path.read_text().splitlines():
            expected,name=line.split()
            require(sha256((HERE/name).read_bytes()).hexdigest()==expected,"changed "+name)
    return sha256(h.read_bytes()).hexdigest()


def subjects(source):
    ref=json.loads((HERE/"sparse_results.json").read_bytes())["source"]
    raw=source.read_bytes()
    require(sha256(raw).hexdigest()==ref["reference_sha256"],"Census")
    seen=set()
    edges=set()
    origin=None
    for line in raw.splitlines():
        if not line.strip():
            continue
        _,u,_,v=[q.strip().strip(b'"') for q in line.split(b"|")]
        if b"GEOID" in u.upper():
            continue
        origin=u or origin
        require(origin.isdigit() and (not v or v.isdigit()),"malformed")
        seen.add(origin)
        if v:
            seen.add(v)
            if v!=origin:
                edges.add((origin,v))
    vertices=sorted(seen)
    require(len(vertices)==3235 and sha256(b"".join(vertices[:256])).hexdigest()==ref["selected_sha256"],
            "partition")
    for j in range(256,len(vertices),64):
        ids=vertices[j:j+64]
        t=np.array([[(u,v) in edges for v in ids] for u in ids])
        require(np.array_equal(t,t.T) and not t.diagonal().any(),"county graph")
        yield t,sha256(b"".join(ids)).hexdigest()


def primary(t,table):
    n=len(t)
    external=t@obs.basis(n)
    degrees=external[:,0].tolist()
    group=o.context(degrees)
    pick=o.decision(table[group].tolist())
    used=[]
    def measure(i,k):
        value=int(external[i-1,k])
        used.append([i,k,value])
        return value
    got,cost,touched=o.solve(degrees,measure,o.POLICIES[pick])
    require(cost==len(used),"missing question")
    # Freeze the chosen controller output and recovered graph before comparison.
    seal=sha256(json.dumps([pick,sorted(got),used]).encode()).hexdigest()
    wanted=frozenset((int(i)+1,int(j)+1) for i,j in zip(*np.nonzero(np.triu(t))))
    require(got==wanted,"incorrect topology")
    replay=o.replay(n,got)
    require((cost,touched)==tuple(replay[pick]),"shadow mismatch")
    return dict(n=n,edges=len(got),context=group,pick=pick,readings=cost,rows=touched,
                source_values=n*6,seal=seal,replay=replay.tolist())


def init(root,patch):
    m=o.f.Coupled(root)
    ref=json.loads((HERE/"sparse_export_results.json").read_bytes())
    require(sha256(patch.read_bytes()).hexdigest()==ref["file_sha256"],"patch")
    p=np.load(patch,allow_pickle=False)
    m.w[o.f.OUT][p["row"],p["col"]]=p["value"]
    require(m.digest()==ref["full_sha256"],"wrong ancestor")
    pairs=[]
    for i in range(2):
        q=np.triu(m.bank(i)!=0)
        pairs.append([(int(u),int(v)) for u,v in zip(*np.nonzero(q))])
    c=o.Controller(m)
    require(c.digest=="09e412f5df0b6fd3966f20b2134d96221b313e810995edd7b866deb9ff0a2157",
            "wrong controller")
    return c,pairs


def compare(log):
    d={}
    n=sum(x["n"] for x in log)
    for key in ("online","frozen15","global","reset","best_per_case",*o.POLICIES,"newton"):
        series=[]
        hits=0
        for x in log:
            if key=="online":
                pick=x["pick"]
            elif key=="frozen15":
                pick=x["frozen"]
            elif key=="global":
                pick=x["global_prior"]
            elif key=="reset":
                pick=0
            elif key=="newton":
                pick=o.K
            elif key=="best_per_case":
                pick=min(range(o.K),key=lambda j:x["replay"][j][0])
            else:
                pick=o.POLICIES.index(key)
            series.append(x["replay"][pick][0])
            hits+=x["replay"][pick][1]
        d[key]=dict(extra=sum(series),including_degrees=n+sum(series),rows=hits,
                    better=sum(x["readings"]<q for x,q in zip(log,series)),
                    worse=sum(x["readings"]>q for x,q in zip(log,series)))
    return d


def experiment(weights,patch,census):
    pinned=lock()
    c,pairs=init(weights,patch)
    t,err=c.read()
    frozen=t.copy()
    unconditioned=np.zeros(o.K,int)
    log=[]
    updated_count=0
    for i,(g,s) in enumerate(subjects(census)):
        record=primary(g,t)
        k=record["context"]
        if i==15:
            frozen=t.copy()
        record["domain"]=s
        record["frozen"]=o.decision((t[k] if i<15 else frozen[k]).tolist())
        record["global_prior"]=o.decision(unconditioned.tolist())
        feedback=[a[0] for a in record["replay"][:o.K]]
        unconditioned+=np.array(feedback)-min(feedback)
        proposal=o.update(t,k,feedback)
        t,receipt=c.apply(proposal,t)
        record["physical"]=receipt
        updated_count+=int(receipt["changed"]>0)
        log.append(record)
    require(len(log)==47 and sum(x["n"] for x in log)==2979,"sample count")
    end=c.m.digest()
    protected=c.m.check(pairs)[0]
    physical=t.copy()
    blank=np.zeros_like(t)
    c.apply(blank,t)
    require(c.m.digest()==c.digest,"lost rollback")
    t,check=c.apply(physical,blank)
    require(c.m.digest()==end,"lost replay")
    c.apply(blank,t)
    require(c.m.digest()==c.digest,"final reset")
    require(lock()==pinned,"source drift")
    tests=compare(log[15:])
    best=min(tests[x]["extra"] for x in o.POLICIES)
    cost=tests["online"]["extra"]
    return dict(freeze=pinned,physical_parent=c.digest,template_changes=c.touched,edited=end,
                table=physical.tolist(),factor=float(c.factor),warm15=frozen.tolist(),updates=updated_count,
                replay=check,retention=protected,rows=log,all_trials=compare(log),last32=tests,
                gates=dict(beat_reset=cost<tests["reset"]["extra"],beat_frozen=cost<tests["frozen15"]["extra"],
                           beat_best_fixed=cost<best,all_topologies_exact=True,restored=True),
                device_actions=0,external_side_effects=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("weights","patch","census"):
        p.add_argument(k,type=Path)
    print(json.dumps(experiment(**vars(p.parse_args())),sort_keys=True,indent=2,allow_nan=False))
