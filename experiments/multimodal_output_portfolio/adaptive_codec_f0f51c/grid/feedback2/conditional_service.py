"""Exercise the prefix-dependent rule in new ledgers with the original media contract.

The service loop follows panel_server.serve. Bind the new controller in the
release identity and in its own receipts. Do not rewrite any sealed trial.
"""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np

import decision
import delivery_log
import fit_policy as fp
import holdout as h
import last_capture as pop
import last_grade
import live_joint as live
import native_joint as native
import panel_server as ps
import panel_verify
import stage
import study as s
import tariff


OLD="b51f40e1c01bc3cc9e4bee54bfb05282bed78cbe264acd3ccba54b27d09c8808"
SCORES="87ba86152e818a12d24591f434ce97cdf188345d1873ceb902d7afc6fae8de24"
FIT="7f0707aebfe12b4ef9ae74dd0fff51552a2a2468b0efc5b124c1bf52d24f1a45"
HOME=pop.OUT/"conditional"


def prepare():
    recipe=Path(__file__).resolve().with_name("conditional_fit_v1.json")
    fit=h.read(recipe)
    note=h.read(pop.OUT/"intake.json")
    if (s.sha(recipe)!=FIT or s.sha(pop.OUT/"intake.json")!=OLD
        or fit["tail_x"]!=[1,0,1,0,1] or fit["tail_x"]!=fit["best_q"]["x"]):
        raise ValueError("controller")
    version=note["policy"]
    _,original,config,_,base=ps.select("last",version)
    root=pop.OUT/"segments"
    if (base!=note["pins"] or note["runtime"]!=s.sha(live.__file__)
        or note["program"]!=s.sha(native.LOCK) or note["prefix"]!=s.sha(root/"prefix.npz")
        or note["failure"]!=live.FAIL or note["draw"]!=live.TOSS
        or note["admission"]!=s.sha(pop.CERT)):
        raise ValueError("media contract")
    arms={}
    for seed in fp.PARENTS:
        rules=deepcopy(original[seed]["D"])
        for j in (1,2,3):
            if rules[j]["support"]!=original[seed]["S"][j]["support"]:
                raise ArithmeticError("initial group")
        first=rules[0]["support"]
        if len(first)!=1 or first[0]["tickets"]!=1<<48 or first[0]["actions"][0]!=[1,4,4,1,1]:
            raise ValueError("rule support")
        first[0]["actions"][1:]=[[0,4],[0,4],[0,4]]
        arms[seed]={"K":rules}
    pins=dict(original=base,fit=FIT,ingress=OLD,policy=s.digest(arms),service=s.sha(__file__),
              assessor=s.sha(panel_verify.__file__),score=SCORES)
    return note,config,arms,pins


def serve(seed,where,run,source):
    started=time.perf_counter()
    cpu=time.process_time()
    note,config,arms,pins=prepare()
    if source!=s.digest(pins):
        raise ValueError("release")
    root=pop.OUT/"segments"
    version=note["policy"]
    mode="K"
    trial=seed+"_"+mode
    where=where/"delivery"/trial
    where.mkdir(mode=0o700,parents=True,exist_ok=True)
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



def verify(seed):
    note,_,arms,pins=prepare()
    source=s.digest(pins)
    HOME.mkdir(mode=0o700,exist_ok=True)
    dest=HOME/(seed+".json")
    if dest.exists():
        if h.read(dest)["pins"]!=pins or h.read(dest)["seed"]!=seed:
            raise ValueError("existing receipt mismatch")
        print(s.sha(dest),seed,"preserved")
        return
    data=h.read(last_grade.REPORT)
    if (s.sha(last_grade.REPORT)!=SCORES or data["source"]!=s.sha(last_grade.__file__)
        or data["admission"]!=note["admission"] or data["plans"]!=note["policy"]):
        raise ValueError("file scores")
    args=data["plans"],data["admission"]
    base,b=last_grade.load("reference",*args)
    arm,a=last_grade.load(seed,*args)
    if a!=data["references"][seed] or b!=data["references"]["reference"]:
        raise ValueError("score identity")
    switch=tariff.shape(base,{"D":arms[seed]["K"],"S":ps.select("last",args[0])[1][seed]["S"]})
    if not np.array_equal(switch,(base["root"]==0)&(base["band"]==0)) or switch.sum()!=340:
        raise ValueError("threshold")
    trial=seed+"_K"
    raw=pop.verified(args[1])
    allowed=np.random.default_rng(live.FAIL).integers(8,size=(len(switch),2))!=0
    with tempfile.TemporaryDirectory(prefix="conditional-",dir=HOME) as tmp:
        where=Path(tmp)
        folder=where/"delivery"/trial
        for phase in ("fresh","cold"):
            cp=subprocess.run([sys.executable,"-B",__file__,phase,seed,tmp,source],
                              capture_output=True,timeout=720)
            if cp.returncode or cp.stderr or cp.stdout.decode().split()[:2]!=[s.sha(folder/(phase+".json")),trial]:
                raise RuntimeError((phase,cp.returncode,cp.stderr.decode(errors="replace")[-1024:]))
        result=panel_verify.verify(where,trial,base,arm,raw,arms,source,allowed)
        receipts={k:h.read(folder/(k+".json")) for k in ("commit","fresh","cold")}
        doc=dict(seed=seed,pins=pins,checked=result,receipts=receipts,active=int(switch.sum()))
        stamp=h.save(dest,doc)
        if h.read(dest)!=doc or s.sha(dest)!=stamp:
            raise ArithmeticError("save")
        print(stamp,seed,result["requests"],result["error"],flush=True)


def collect():
    _,_,_,pins=prepare()
    data={}
    for seed in fp.PARENTS:
        row=h.read(HOME/(seed+".json"))
        check=row["checked"]
        if (row["pins"]!=pins or row["seed"]!=seed or check["error"]>1.e-13
            or check["paid"]!=check["edits"]+check["bought"] or check["requests"]!=check["reused"]
            or row["receipts"]["commit"]["source"]!=s.digest(pins)):
            raise ValueError("trial receipts")
        for k,t in (("first","fresh"),("cold","cold"),("commit","commit")):
            if s.digest(row["receipts"][t])!=check[k]:
                raise ValueError("digest")
        data[seed]=row
    totals={key:sum(r["checked"][key] for r in data.values()) for key in (
        "paid","edits","bought","failed","files","requests","reused","ingress","bytes","cpu","cold_cpu")}
    print(h.save(pop.OUT/"conditional_live.json",dict(results=data,totals=totals)))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=("verify","fresh","cold","collect"))
    p.add_argument("seed",nargs="?",choices=fp.PARENTS)
    p.add_argument("temp",type=Path,nargs="?")
    p.add_argument("source",nargs="?")
    x=p.parse_args()
    os.umask(0o077)
    if x.phase=="collect":
        collect()
    elif x.phase=="verify":
        verify(x.seed)
    else:
        if x.temp.resolve().parent!=HOME.resolve() or not x.temp.name.startswith("conditional-"):
            raise ValueError("ledger location")
        serve(x.seed,x.temp,x.phase,x.source)
