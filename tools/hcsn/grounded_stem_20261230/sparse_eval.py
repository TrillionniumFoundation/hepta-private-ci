"""End-to-end frozen graph transcription, cross-scope retention and withdrawal."""
import argparse
from pathlib import Path
import json
from hashlib import sha256
import numpy as np
from scipy.sparse.csgraph import connected_components
from . import sparse_field as field,sparse_observe as obs,sparse_office as office,alias_ceiling
from .scale_replay import require
HERE=field.af.HERE


def lock():
    top=HERE/"SPARSE_FROZEN.sha256"
    for file in [top,HERE/"ALIAS_FROZEN.sha256",HERE/"ALIAS_TRANSFER_FROZEN.sha256"]:
        for line in file.read_text().splitlines():
            h,rel=line.split()
            require(h==sha256((HERE/rel).read_bytes()).hexdigest(),"changed "+rel)
    return sha256(top.read_bytes()).hexdigest()


def evaluate(pred,target):
    n=len(target)
    require(pred.shape==target.shape and np.array_equal(pred,pred.T) and not pred.diagonal().any(),"shape")
    ok=(pred==target).all(1)
    active=target.any(1)
    def two(a):
        return ((a.astype(np.int64)@a)>0)&~(a|np.eye(n,dtype=bool))
    target2=two(target)
    e=np.random.default_rng(113715).integers(-100,101,(n,15))
    sums=(pred@e==target@e)
    return dict(queries=n,correct=int(ok.sum()),positive=int(active.sum()),positive_correct=int((ok&active).sum()),
                extra=int((pred&~target).sum())//2,missed=int((target&~pred).sum())//2,
                two_hop_sets=int((two(pred)==target2).all(1).sum()),two_hop_nonempty=int(target2.any(1).sum()),
                exact_payments=int(sums.sum()),payments=int(sums.size))


def transcribe(target):
    n=len(target)
    get,receipt=office.aggregate(target)
    edges,info=obs.recover(n,get)
    require(info["scalar_readings"]<=info["upper_bound"],"over budget")
    g=field.adj(edges)[:n,:n]
    require(np.array_equal(g,target),"learned graph mismatch")
    _,p=connected_components(target,directed=False)
    equiv=np.equal.outer(p,p)&~np.eye(n,dtype=bool)
    return edges,dict(office=receipt,adaptive=info,no_edit=evaluate(np.zeros_like(g),target),
            close_all_edges=evaluate(equiv,target),symbolic=evaluate(g,target),
            target_sha256=sha256(target.tobytes()).hexdigest(),max_degree=int(target.sum(axis=1).max()))


def experiment(weights,archive,census):
    top=lock()
    t,covered,old,points=alias_ceiling.data(archive)
    u,source=office.load(census)
    graphs=[t,u]
    m=field.Coupled(weights)
    require(m.zero=="87386b5237ba4ad1dddd4ccc5db4eb7b306cc5d8710107f001bd97feb37be056","wrong unedited model")
    editions=[]
    records={}
    scopes=[[],[]]
    prev=m.zero
    for i,name in enumerate(field.DOMAINS):
        edges,rec=transcribe(graphs[i])
        update=m.install(i,edges,prev)
        require(update["changed_f32"]==2*len(edges),"nonlocal write")
        scopes[i]=edges
        run,masks=m.check(scopes)
        for j in range(i+1):
            n=len(graphs[j])
            require(np.array_equal(masks[j][:n,:n],graphs[j]),"dense failure")
        prev=update["full_sha256"]
        editions.append(dict(scope=name,update=update,replay=run))
        n=len(graphs[i])
        rec["physical"]=evaluate(masks[i][:n,:n],graphs[i])
        records[name]=rec
    # Withdraw just one undirected assertion, check the entire output surface and restore it.
    prior=masks
    prior_word=scopes[0].copy()
    require(bool(prior_word),"empty first graph")
    scopes[0]=prior_word[1:]
    drop=m.install(0,scopes[0],prev)
    run,masks=m.check(scopes)
    affected=[int((a^b).sum()) for a,b in zip(prior,masks,strict=True)]
    require(affected==[2,0] and drop["changed_f32"]==2,"nonlocal withdrawal")
    back=m.install(0,prior_word,drop["full_sha256"])
    require(back["full_sha256"]==prev,"cannot reinstate both")
    # Revoke the second source, then the first. Return to a graph-empty template.
    no_county=m.install(1,[],prev)
    require(no_county["full_sha256"]==editions[0]["update"]["full_sha256"],"bad scope restoration")
    no_word=m.install(0,[],no_county["full_sha256"])
    require(no_word["full_sha256"]==m.zero,"cannot return to template")
    empty,blank=m.check([[],[]])
    require(not any(mask.any() for mask in blank),"retained relationship")
    acts={x["action"]["output_sha256"] for x in [empty,run]+[s["replay"] for s in editions]}
    require(len(acts)==1,"changed ACT evaluation")
    require(lock()==top,"lock")
    q=prior[0][:len(t),:len(t)]
    return dict(freeze=top,source=source,physical_parent=m.prior,empty=m.zero,structural_changes=m.touched,
             edge_weight=float(m.unit),experiments=records,editions=editions,
             wordnet_scored_rows=int((covered&(q==t).all(axis=1)).sum()),
             historical_ledger_absolute_error=int(np.abs(q@points-t@points)[covered].sum()),
             withdrawal=dict(drop=drop,affected=affected,check=run,reinstate=back,
                   revoke_second=no_county,revoke_first=no_word,empty_replay=empty),
             actual_device_actions=0,external_writes=0)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("weights",type=Path)
    p.add_argument("archive",type=Path)
    p.add_argument("census",type=Path)
    print(json.dumps(experiment(**vars(p.parse_args())),indent=2,sort_keys=True,allow_nan=False))
