"""Shared independent-runner entry point for later sealed cohorts.

Only intake opens the full capture. The service loads the released prefix
and a provider for paid data. Each trial has a separate private ledger.
"""

import argparse
import os
import time

import numpy as np

import decision
import delivery_log
import fit_policy as fp
import guard
import holdout as h
import last_capture
import live_joint as live
import native_joint as native
import repeat_panel
import stage
import study as s


def select(panel,version):
    if panel=="repeat":
        populations=repeat_panel
        arms,lock=guard.sealed(version)
        source=guard
        names=["S","D","J2"]
        for row in arms.values():
            for a,b in (("G","D"),("S","E")):
                if any(x["support"]!=y["support"] for x,y in zip(row[a],row[b],strict=True)):
                    raise ValueError("unexpected distinct policy")
    elif panel=="last":
        import last_fit as source
        populations=last_capture
        arms,lock=source.sealed(version)
        names=["S","D"]
    else:
        raise ValueError("panel")
    provenance=dict(service=s.sha(__file__),fit=s.sha(source.__file__),cohort=s.sha(populations.__file__),
                    runtime=s.sha(live.__file__),dispatcher=s.sha(native.__file__),policies=version)
    return populations,arms,lock,names,provenance


def ingest(panel,version,admission):
    population,_,_,_,pins=select(panel,version)
    payload=live.prepare(population.OUT/"segments",population.verified(admission),version,admission)
    payload.update(pins=pins)
    print(h.save(population.OUT/"intake.json",payload),payload["requests"],flush=True)


def serve(panel,trial,version,source,run):
    started=time.perf_counter()
    cpu=time.process_time()
    population,arms,config,names,pins=select(panel,version)
    home=population.OUT
    path=home/"intake.json"
    if s.sha(path)!=source or trial not in (a+"_"+m for a in fp.PARENTS for m in names):
        raise ValueError("intake or trial")
    note=h.read(path)
    root=home/"segments"
    if (
        note["policy"]!=version or note["program"]!=s.sha(native.LOCK) or note["pins"]!=pins
        or note["runtime"]!=s.sha(live.__file__) or note["prefix"]!=s.sha(root/"prefix.npz")
        or note["failure"]!=live.FAIL or note["draw"]!=live.TOSS
        or note["admission"]!=s.sha(population.CERT)
    ):
        raise ValueError("manifest")
    where=home/"delivery"/trial
    where.mkdir(mode=0o700,parents=True,exist_ok=True)
    seed,mode=trial.split("_")
    target=s.model_path(fp.MODEL[seed],True)
    model=config["pins"]["models"][seed]
    anchor=s.digest(dict(source=source,trial=trial,pins=pins))
    g=live.Generator(root,s.ASSETS,target,model,"H","heads",mode,anchor,s.NATIVE,seed)
    if g.n!=note["requests"] or g.tag!=note["source"]:
        raise ValueError("prefix")
    book=live.Schedule(g,arms[seed][mode],config["dev"]["thresholds"])
    port=stage.Provider(root,g.tag,version)
    first=run=="fresh"
    dbpath=where/"requests.db"
    if first:
        live.create(dbpath,book,g.release)
    log=delivery_log.Log(dbpath,book,g.release)
    before=log.audit()
    n=g.n
    if run=="cold" and (before["outputs"]!=n or not (where/"commit.json").is_file()):
        raise ValueError("uncommitted")
    packets=[None]*n
    lengths=np.zeros(4,dtype=np.int64)
    reused=0
    for i in (reversed(range(n)) if run=="cold" else range(n)):
        item,files=log.final(i,g,port)
        packets[i]=decision.digest(*files).encode()
        lengths+=list(map(len,files))
        reused+=int(item=="reused")
    after=log.audit()
    failed,ingress=log.db.execute("SELECT SUM(value=1),SUM(length(data)) FROM readings").fetchone()
    failed,ingress=int(failed or 0),int(ingress or 0)
    terminal=log.db.execute("SELECT code FROM orders WHERE (code&3)=0").fetchall()
    edits=sum(((code>>4)&15).bit_count() for code, in terminal)
    ref=log.db.execute("SELECT COUNT(*) FROM readings WHERE seq=0 AND value>1").fetchone()[0]
    log.close()
    port.close()
    if (
        n!=after["outputs"] or after["readings"]+n!=after["orders"] or n!=len(terminal)
        or edits+after["readings"]!=after["paid"] or reused!=before["outputs"]
        or reused+g.renders!=n or port.attempts+before["readings"]!=after["readings"]
        or sum(g.reference_head.counts().values())!=g.calls or g.calls!=ref
        or sum(g.output_head.counts().values())!=g.output_calls
        or first and (g.output_calls!=sum(bool(code&16) for code, in terminal) or ingress!=port.bytes)
    ):
        raise ArithmeticError("accounting")
    result=dict(trial=trial,source=source,account=after,failed=failed,ingress=ingress,edits=edits,
                digest=decision.digest(*packets),files=4*n,bytes=lengths.tolist(),binding=log.binding,
                assignment=book.signature,reference=g.reference_head.counts())
    if run=="cold" and (
        result!=h.read(where/"commit.json") or before!=after or port.attempts or port.bytes or g.renders
    ):
        raise ArithmeticError("cold replay changed")
    main=h.save(where/"commit.json",result)
    receipt=dict(commit=main,run=run,reused=reused,reads=port.attempts,bytes=port.bytes,
                 rendered=g.renders,chosen=g.output_head.counts(),wall=time.perf_counter()-started,
                 cpu=time.process_time()-cpu)
    print(h.save(where/(run+".json"),receipt),trial,main,after["outputs"],g.renders,reused,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("panel",choices=("repeat","last"))
    p.add_argument("run",choices=("intake","fresh","cold","resume"))
    p.add_argument("version")
    p.add_argument("pin")
    p.add_argument("trial",nargs="?")
    x=p.parse_args()
    os.umask(0o077)
    if x.run=="intake":
        ingest(x.panel,x.version,x.pin)
    else:
        serve(x.panel,x.trial,x.version,x.pin,x.run)
