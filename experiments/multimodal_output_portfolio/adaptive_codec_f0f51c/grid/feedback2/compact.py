"""Verify one private delivery ledger at a time, preserving compact receipts only.

The worker starts in the original research directory. Only the scratch output
root is redirected. Intake, program, models, policies and media stay pinned.
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import confirm_repeat
import holdout as h
import last_capture
import last_grade
import panel_server as ps
import panel_verify
import repeat_panel
import study as s


def cohort(name):
    if name=="last":
        return last_capture,last_grade
    if name=="repeat":
        return repeat_panel,confirm_repeat
    raise ValueError("panel")


def spawn(where,panel,phase,trial,pin,ingress):
    command=[sys.executable,"-B",__file__,panel,phase,trial,pin,ingress,str(where)]
    proc=subprocess.run(command,timeout=900,capture_output=True)
    if proc.returncode or proc.stderr:
        raise RuntimeError((phase,trial,proc.returncode,proc.stderr.decode(errors="replace")[-1380:]))
    path=where/"delivery"/trial/(phase+".json")
    if proc.stdout.decode().split()[:2]!=[s.sha(path),trial]:
        raise ValueError("service receipt")


def verify(panel,seed,report,ingress):
    population,grade=cohort(panel)
    home=population.OUT
    record=h.read(grade.REPORT)
    note=h.read(home/"intake.json")
    if (s.sha(grade.REPORT)!=report or record["source"]!=s.sha(grade.__file__)
        or s.sha(home/"intake.json")!=ingress or record["admission"]!=note["admission"]):
        raise ValueError("data lock")
    pin=record["plans"]
    _,policies,_,names,pins=ps.select(panel,pin)
    if pins!=note["pins"] or seed not in policies:
        raise ValueError("model lock")
    args=pin,record["admission"]
    base,ref=grade.load("reference",*args)
    arm,model=grade.load(seed,*args)
    if ref!=record["references"]["reference"] or model!=record["references"][seed]:
        raise ValueError("file table")
    raw=population.verified(args[1])
    allowed=np.random.default_rng(ps.live.FAIL).integers(8,size=(len(base["root"]),2))!=0
    versions=dict(checker=s.sha(panel_verify.__file__),runtime=s.sha(ps.__file__),
                  source=s.sha(__file__),intake=ingress,report=report)
    for mode in names:
        trial=seed+"_"+mode
        destination=home/"receipts"/(trial+".json")
        if destination.exists():
            old=h.read(destination)
            if old["trial"]!=trial or old["versions"]!=versions:
                raise ValueError("receipt conflict")
            print("preserved",trial,s.sha(destination),flush=True)
            continue
        with tempfile.TemporaryDirectory(prefix="grid-panel-",dir=home) as tmp:
            where=Path(tmp)
            (where/"segments").symlink_to((home/"segments").resolve(),target_is_directory=True)
            (where/"intake.json").symlink_to((home/"intake.json").resolve())
            for phase in ("fresh","cold"):
                spawn(where,panel,phase,trial,pin,ingress)
            result=panel_verify.verify(where,trial,base,arm,raw,policies,ingress,allowed)
            folder=where/"delivery"/trial
            details={k:h.read(folder/(k+".json")) for k in ("commit","fresh","cold")}
            if panel=="repeat":
                prior=h.read(home/"confirmed.json")["results"][trial]
                # Timings and their receipts may differ. Compare content, orders and payment.
                for k in prior.keys()-{"cold","first","cpu","cold_cpu"}:
                    if result[k]!=prior[k]:
                        raise ArithmeticError(("prior delivery",k))
            item=dict(versions=versions,trial=trial,checked=result,receipts=details)
            stamp=h.save(destination,item)
            if h.read(destination)!=item or stamp!=s.sha(destination):
                raise ArithmeticError("archive")
            print("verified",trial,stamp,flush=True)


def summarize(panel,report,ingress):
    population,grade=cohort(panel)
    home=population.OUT
    if s.sha(grade.REPORT)!=report or s.sha(home/"intake.json")!=ingress:
        raise ValueError("inputs")
    _,plans,_,names,_=ps.select(panel,h.read(grade.REPORT)["plans"])
    trials={}
    results={}
    for seed in (("17HS",) if panel=="repeat" else ps.fp.PARENTS):
        for mode in names:
            trial=seed+"_"+mode
            item=h.read(home/"receipts"/(trial+".json"))
            v=item["versions"]
            if (v["source"]!=s.sha(__file__) or v["checker"]!=s.sha(panel_verify.__file__)
                or v["runtime"]!=s.sha(ps.__file__) or v["report"]!=report or v["intake"]!=ingress
                or item["trial"]!=trial or seed not in plans):
                raise ValueError("runtime record")
            a=item["checked"]
            for key,name in (("commit","commit"),("first","fresh"),("cold","cold")):
                if a[key]!=s.digest(item["receipts"][name]):
                    raise ValueError("receipt")
            if a["error"]>1.e-13 or a["reused"]!=a["requests"] or a["paid"]!=a["bought"]+a["edits"]:
                raise ArithmeticError("validation")
            results[trial]=a
            trials[trial]=item
    total={k:sum(t[k] for t in results.values()) for k in (
        "paid","bought","failed","ingress","edits","early_success","files","requests","bytes",
        "reused","cpu","cold_cpu"
    )}
    for key in ("word","reference"):
        total[key]={k:sum(t[key][k] for t in results.values())
                    for k in ("certified","undecided","range_miss")}
    print(h.save(home/"compact.json",dict(panel=panel,totals=total,results=trials)),flush=True)


if __name__=="__main__":
    os.umask(0o077)
    p=argparse.ArgumentParser()
    p.add_argument("panel",choices=("last","repeat"))
    p.add_argument("task",choices=("fresh","cold","verify","summary"))
    p.add_argument("trial")
    p.add_argument("version")
    p.add_argument("ingress")
    p.add_argument("where",nargs="?",type=Path)
    x=p.parse_args()
    if x.task=="verify":
        verify(x.panel,x.trial,x.version,x.ingress)
    elif x.task=="summary":
        summarize(x.panel,x.version,x.ingress)
    else:
        population,_=cohort(x.panel)
        home=population.OUT
        if (x.where is None or (x.where/"segments").resolve()!=(home/"segments").resolve()
            or (x.where/"intake.json").resolve()!=(home/"intake.json").resolve()):
            raise ValueError("scratch directory")
        # All input pins are defined before redirecting this child process's ledger output.
        population.OUT=x.where
        ps.serve(x.panel,x.trial,x.version,x.ingress,x.task)
