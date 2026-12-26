"""Serve one four-file path per request using frozen HIA decisions, then reopen cold."""

import argparse
import os
from pathlib import Path
import time

import numpy as np

import decision
import delivery_log
import live_io
import stage
import holdout as h


def orders():
    return [(k,"market") for k in h.SLOTS]+[
        (str(s)+"HP",mode) for s in h.SEEDS for mode in ("stop","half","full")
    ]+[("17HP","observe")]


def select(policy,who,action):
    if (who,action) not in orders():
        raise ValueError("outside schedule")
    if action in ("full","observe"):
        return "heads",policy["plans"][who]["rule"][action]
    if action=="market":
        return "market",policy["plans"][who]["market"]["allocation"]
    counts=policy["counts"]
    n=sum(counts)
    mat=np.zeros((4,9),dtype=np.int64)
    mat[:,0]=counts
    if action=="half":
        # Independent root totals of a uniform global subset. Within-root ranks are
        # shuffled by Schedule using the original assignment seed.
        g=np.random.default_rng(np.random.SeedSequence(h.PLAN_SEED,spawn_key=(1,)))
        mat[:,1]=g.multivariate_hypergeometric(counts,n//2)
        mat[:,0]-=mat[:,1]
    return "market",dict(counts=counts,budget=n//2,tickets=[2**32],histograms=[mat.tolist()])


def binding(workspace,token):
    p=workspace/"service_source.json"
    if h.rg.sha(p)!=token:
        raise ValueError("staging receipt")
    meta=h.read(p)
    if (
        meta["policy"]!=h.rg.sha(workspace/"policies.json")
        or meta["prefix"]!=h.rg.sha(workspace/"ingest/prefix.npz")
        or meta["source"]!=h.rg.sha(Path(stage.__file__))
        or meta["pulse"]!=h.FAIL_SEED
    ):
        raise ValueError("different release")
    return meta


def open_service(home,assets,workspace,native,who,action,token,fresh=False):
    seal=h.locked(home,workspace)
    meta=binding(workspace,token)
    policy=h.validate_plan(workspace)
    family,plan=select(policy,who,action)
    if policy["protocol"]!=seal:
        raise ValueError("wrong version")
    model=h.read(home/"models.json")["models"][who]
    root=workspace/"ingest"
    svc=live_io.Generator(root,assets,h.weights(home,assets,who),model,who[-2],family)
    if (
        svc.tag!=meta["stamp"] or meta["rows"]!=svc.n
        or h.stamp({"root":svc.roots,"draft":svc.draft})!=h.read(workspace/"counts.json")["digests"]
    ):
        raise ValueError("different cohort")
    directory=native/("native1" if family=="market" else "option1")
    schedule=decision.Schedule(family,directory,plan,svc.roots,h.PLAN_SEED)
    out=workspace/"served"/(who+"_"+action)
    out.mkdir(parents=True,mode=0o700,exist_ok=True)
    log=delivery_log.Log(out/"delivery.db",schedule,svc.release,new=fresh)
    port=stage.Provider(root,svc.tag,meta["policy"])
    return out,svc,log,port


def serve(home,assets,workspace,native,who,action,token,run):
    t0=time.perf_counter()
    c0=time.process_time()
    dest,svc,log,port=open_service(home,assets,workspace,native,who,action,token,run=="fresh")
    cold=run=="cold"
    output=dest/("cold.json" if cold else "delivery.json")
    if output.exists():
        raise FileExistsError(output)
    sig=h.rg.sha(Path(__file__))
    before=log.audit()
    if cold and before["outputs"]!=svc.n:
        raise ValueError("incomplete first delivery")
    counts={"delivered":0,"reused":0}
    pieces=[None]*svc.n
    size=np.zeros(4,dtype=np.int64)
    started=time.perf_counter()
    for i in (reversed(range(svc.n)) if cold else range(svc.n)):
        label,files=log.final(i,svc,port)
        counts[label]+=1
        size+=np.array(list(map(len,files)))
        pieces[i]=decision.digest(*files)
    elapsed=time.perf_counter()-started
    stats=log.audit()
    failed=log.db.execute("SELECT COUNT(*) FROM readings WHERE value=1").fetchone()[0]
    logical=log.db.execute("SELECT coalesce(SUM(length(data)),0) FROM readings").fetchone()[0]
    log.close()
    port.close()
    if (
        stats["outputs"]!=svc.n or stats["account"]!=svc.n
        or counts["reused"]!=before["outputs"] or counts["delivered"]!=svc.renders
        or stats["readings"]-before["readings"]!=port.attempts
        or (run=="fresh" and port.bytes!=logical)
        or h.rg.sha(Path(__file__))!=sig
    ):
        raise ArithmeticError("delivery totals")
    result=dict(
        service=sig,binding=log.binding,slot=who,action=action,source=token,
        accounting=stats,failed=failed,ingress=logical,bytes=size.tolist(),
        digest=decision.digest(*[t.encode() for t in pieces]),
    )
    if cold:
        previous=h.read(dest/"delivery.json")
        if (
            previous["result"]!=result or before!=stats
            or svc.renders or port.bytes or port.attempts
        ):
            raise ArithmeticError("cold restart")
    note=dict(
        result=result,run=run,counts=counts,start=before,seconds=elapsed,
        wall_seconds=time.perf_counter()-t0,cpu_seconds=time.process_time()-c0,
        reads=port.attempts,generated=svc.renders,provider_bytes=port.bytes,
    )
    print(h.save(output,note),who,action,run,stats,round(elapsed,2),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for label in ("home","assets","workspace","native"):
        p.add_argument(label,type=Path)
    p.add_argument("who",choices=h.SLOTS)
    p.add_argument("action",choices=("market","stop","half","full","observe"))
    p.add_argument("token")
    p.add_argument("run",choices=("fresh","resume","cold"))
    os.umask(0o077)
    serve(**vars(p.parse_args()))
