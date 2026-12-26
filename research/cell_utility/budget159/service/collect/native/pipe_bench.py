"""Replay already available input on 15 blocking pipes, with one optional deletion."""
import json
import os
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns as now
from .bank import Bank
from .bench import build,digest,reference,pack,LOC
from ..protocol import GROUPS,M,Round,HERE,check
from ...trial.train import dump


def python(group,streams,drop):
    control=Round(group)
    def read():
        for j,fd in enumerate(streams):
            msg=os.read(fd,8)
            control.receive(j,msg)
    read()
    advance=control.seal()
    if advance:
        read()
    old=control.decide()
    before=control.use(old)
    if drop<M:
        control.revoke(drop)
        after=control.use(control.decide())
    else:
        after=before
    return advance,before,after,old,control


def native(group,streams,drop,execute):
    ctrl=Bank(group,execute)
    def stage():
        for j,fd in enumerate(streams):
            ctrl.read(j,fd)
        return ctrl.close_phase()
    msg=stage()
    advance=bool(msg[3])
    if advance:
        ctrl.resume(msg)
        msg=stage()
    before=ctrl.use(msg)
    after=ctrl.use(ctrl.remove(drop)) if drop<M else before
    return advance,before,after,msg,ctrl


def validate(answer,group,row,drop):
    advance,before,after,old,control=answer
    arms=row["arms"]
    check(advance==row["advance"] and before==arms["primary"])
    check(after==arms["without_"+str(drop) if drop<M else "primary"])
    if isinstance(control,Bank):
        buf=pack(group,row["frames"],drop,int(advance))
        check(buf==control.buffer and reference(buf)==control.output.raw)
    if drop<M:
        try:
            control.use(old)
        except ValueError:
            return
        raise ValueError("withdrawal did not invalidate previous decision")


def compare(data,calls):
    pipes=[os.pipe() for _ in range(M)]
    streams=[p[0] for p in pipes]
    try:
        cases=[(g,j) for g in GROUPS for j in range(M+1)]
        keys=["python","c","hia"]
        full={k:[] for k in keys}
        rows={k:[] for k in keys}
        base={k:[] for k in keys}
        for r in range(15):
            total=dict.fromkeys(keys,0)
            keep=dict.fromkeys(keys,0)
            for i,(group,drop) in enumerate(cases):
                row=data[group]
                payloads=[bytes.fromhex("".join(a)) for a in row["frames"]]
                j=(r+i)%3
                for key in keys[j:]+keys[:j]:
                    for (_,fd),raw in zip(pipes,payloads,strict=True):
                        check(os.write(fd,raw)==len(raw))
                    t=now()
                    result=(python(group,streams,drop) if key=="python" else
                            native(group,streams,drop,calls[key]))
                    elapsed=now()-t
                    validate(result,group,row,drop)
                    if r>=3:
                        rows[key].append(elapsed)
                    total[key]+=elapsed
                    if drop==M:
                        keep[key]+=elapsed
                    del result
            if r>=3:
                for k in keys:
                    full[k].append(total[k]/len(cases))
                    base[k].append(keep[k]/len(GROUPS))
        return dict(all_ns=full,unchanged_ns=base,
                    rows_ns=rows,
                    paired={k:[median(b-a for a,b in zip(rows["hia"],rows[k],strict=True)),
                               sum(b>a for a,b in zip(rows["hia"],rows[k],strict=True)),
                               median(rows[k]),sorted(rows[k])[547]]
                            for k in keys},
                    medians={k:[median(full[k]),median(base[k])] for k in keys})
    finally:
        for a,b in pipes:
            os.close(a)
            os.close(b)


def run(target):
    raw=(HERE/"history.json").read_bytes()
    parity=json.loads((LOC/"parity.json").read_bytes())
    check(digest(raw)==parity["history"])
    with TemporaryDirectory() as tmp:
        ids,t,calls,_=build(Path(tmp))
        check(ids==parity["build"])
        result=compare(json.loads(raw),calls)
        result.update(build_ns=t,history=parity["history"],hia=ids["hia"]["digest"],
                      bank=digest((LOC/"bank.py").read_bytes()),cases_per_arm=720)
        dump(target,result)
        print(result["medians"])


if __name__=="__main__":
    run(Path(sys.argv[1]))
