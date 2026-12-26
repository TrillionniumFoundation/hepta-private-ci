"""Recheck the held-out files, authorize one local pointer and witness C."""

import argparse
import os

import numpy as np

import cohorts
import evaluate as ev
import holdout as h
import independent
import learn
import receiver
import score_rows
import study as s
import task_stream


CROSS=s.OUT/"comparison_check.json"


def signed_result(token,admission,exam,report):
    panel=h.read(ev.REPORT)
    book=h.read(ev.BOOK)
    if (
        s.sha(ev.REPORT)!=report or panel["exam"]!=exam or s.sha(ev.BOOK)!=exam
        or book["admission"]!=admission or book["profile"]!=token
        or panel["draw"]!=803411 or panel["repetitions"]!=32768 or panel["level"]!=.05/9
        or s.sha(s.ADMISSION)!=admission
    ):
        raise ValueError("evaluation chain")
    return panel,book


def cross(token,admission,exam,report):
    ev.sealed(token,admission,exam)
    panel,_=signed_result(token,admission,exam,report)
    raw=cohorts.open_bank(s.DATA,s.OUT,"B",admission)
    base=h.group(raw,s.ASSETS)
    actors=h.rg.c.GROUPS["final"]
    n=len(actors)
    draws=np.random.default_rng(803411).integers(n,size=(32768,n))
    multi=np.vstack([np.ones(n,dtype=int),np.column_stack([(draws==j).sum(1) for j in range(n)]),
                     1-np.eye(n,dtype=int)])
    key=np.array([16*actors.index(i) for i in base["actor"]])+base["root"]*4+base["signal"]
    counts=np.bincount(key,minlength=n*16).reshape(n,16)
    maxerr=0.
    tests={}
    for seed in s.PARENTS:
        tables,info=ev.table(seed,exam)
        if info!=panel["receipts"][seed]:
            raise ValueError("grade readback")
        estimands={}
        for k,data in tables.items():
            q=data["quality"][:,:4]
            if not np.array_equal(q[:,0],data["words"]==raw["labels"][:,[0,1,1]].reshape(-1)):
                raise ArithmeticError("labels")
            cost=np.broadcast_to([0.,1.,1.],(len(q)//3,3)).reshape(-1)
            z=(1-np.exp(-.5*q.sum(1)-2*q.min(1)+cost/32))/4
            utility=np.column_stack((z[::3],(z[1::3]+7*z[2::3])/8)).reshape(-1)
            mass=np.bincount(key,weights=utility,minlength=n*16).reshape(n,16)
            v=independent.recompute(mass,counts,multi)
            maxerr=max(maxerr,abs(float(v[0])-panel["results"][seed]["methods"][k]["J"]))
            estimands[k]=v
        tests[seed]={}
        for a,b in (("S","B"),("W","B"),("W","S")):
            contrast=estimands[a]-estimands[b]
            target=panel["results"][seed]["pairs"][a+"_"+b]
            i=contrast[1:32769]
            lo=independent.percentile(i,.05/9)
            if (lo>0)!=(target["lower"]>0):
                raise ArithmeticError("disposition disagreement")
            maxerr=max(
                maxerr,abs(float(contrast[0])-target["change"]),abs(lo-target["lower"]),
                abs(independent.percentile(i,.025)-target["interval"][0]),
                abs(independent.percentile(i,.975)-target["interval"][1]),
                abs(float(contrast[32769:].min())-target["deletion"][0]),
                abs(float(contrast[32769:].max())-target["deletion"][1]),
            )
            tests[seed][a+"_"+b]=lo
    if maxerr>1e-13:
        raise ArithmeticError("endpoints")
    summary=dict(
        exam=exam,outcomes=report,differences=9,recalculated=len(multi)*9,maximum=maxerr,
        tests=tests,implementation=s.sha(__file__),direct=s.sha(independent.__file__),
    )
    print(h.save(CROSS,summary),maxerr,flush=True)


def verdict(slot,token,admission,exam,report,proof):
    seed,kind=s.role(slot)
    panel,book=signed_result(token,admission,exam,report)
    validation=h.read(CROSS)
    if (
        s.sha(CROSS)!=proof or validation["exam"]!=exam or validation["outcomes"]!=report
        or validation["maximum"]>1e-13 or validation["implementation"]!=s.sha(__file__)
        or validation["direct"]!=s.sha(independent.__file__)
    ):
        raise ValueError("independent verification")
    target=book["rows"][seed][kind]
    if s.sha(s.folder(slot)/"training.json")!=target["training"]:
        raise ValueError("trained model")
    checks={k:d["lower"] for k,d in panel["results"][seed]["pairs"].items()}
    copied=validation["tests"][seed]
    if set(checks)!=set(copied) or any(
        abs(v-copied[k])>1e-13 or (v>0)!=(copied[k]>0) for k,v in checks.items()
    ):
        raise ArithmeticError("different decision")
    ok=checks["S_B"]>0 if kind=="S" else min(checks["W_B"],checks["W_S"])>0
    return dict(
        training=target["training"],candidate=target["candidate"],profile=token,
        results=report,verification=proof,exam=exam,tests=checks,accepted=ok,
    )


def vote(slot,token,admission,exam,report,proof):
    b=s.approved(token)
    body=verdict(slot,token,admission,exam,report,proof)
    mark=s.confirm(slot,"training",token,b)
    if mark["candidate"]!=body["candidate"]:
        raise ValueError("trained bundle")
    s.emit(slot,"evaluation",body,token,b)
    state=s.confirm(slot,"evaluation",token,b,audit=True)
    print(slot,state["head"],state["disposition"],state["awaiting"],flush=True)


def propose(slot,token,admission,exam,report,proof):
    b=s.approved(token)
    ok=verdict(slot,token,admission,exam,report,proof)["accepted"]
    f=s.folder(slot)
    state=s.confirm(slot,"evaluation",token,b)
    if ok:
        if state["awaiting"]!="proposal":
            raise ValueError("unqualified")
        training=h.read(f/"training.json")
        model=receiver.load(s.model_path(slot,True),training["model"])
        if s.components(model,training["model"])!=training["components"]:
            raise ValueError("staged bytes")
        body=dict(
            candidate=state["candidate"],evaluation=s.sha(f/"evaluation.json"),
            composition=training["components"]["composition"],exam=exam,
        )
        s.emit(slot,"proposal",body,token,b)
        state=s.confirm(slot,"proposal",token,b)
    elif state["disposition"]!="NoUpdate" or (f/"proposal.json").exists():
        raise ValueError("wrong rejection")
    if state["awaiting"]!="selection":
        raise ValueError("missing selection")
    print(slot,state["head"],state["disposition"],state["awaiting"],flush=True)


def select(slot,token,admission,exam,report,proof):
    b=s.approved(token)
    f=s.folder(slot)
    body=verdict(slot,token,admission,exam,report,proof)
    record=h.read(f/"evaluation.json")
    if body!={k:v for k,v in record.items() if k not in ("slot","stage","previous","observed")}:
        raise ValueError("changed decision")
    ok=body["accepted"]
    mark=s.confirm(slot,"proposal" if ok else "evaluation",token,b,audit=True)
    target=h.read(f/("training.json" if ok else "request.json"))
    model=receiver.load(s.model_path(slot,ok),target["model"])
    if (
        mark["awaiting"]!="selection" or mark["chosen"]!=mark["candidate" if ok else "parent"]
        or s.components(model,target["model"])!=target["components"]
    ):
        raise ValueError("requested selection")
    state=task_stream.zero(slot,target["model"],token,admission)
    payload=dict(
        adopt=ok,bundle=mark["chosen"],model=target["model"],evaluation=s.sha(f/"evaluation.json"),
        proposal=s.sha(f/"proposal.json") if ok else None,initializer=s.sha(task_stream.__file__),
        checkpoint=s.digest(state),consumption=state["source"],verification=proof,
    )
    key,_=s.emit(slot,"selection",payload,token,b)
    result=s.confirm(slot,"selection",token,b,audit=True)
    if result["awaiting"]!="next" or (result["plan"] is not None)!=ok:
        raise ValueError("unbound state")
    print(slot,key,ok,result["awaiting"],flush=True)


def finish(slot,token,admission,exam,report,proof):
    b=s.approved(token)
    state=s.confirm(slot,"selection",token,b,audit=True)
    vote=verdict(slot,token,admission,exam,report,proof)
    f=s.folder(slot)
    activation=h.read(f/"active.json")
    folder=f/"next_task"
    summary=h.read(folder/"commit.json")
    choice=h.read(f/"selection.json")
    if (
        choice["adopt"]!=vote["accepted"] or activation!=summary["active"]
        or activation["selection"]!=s.sha(f/"selection.json")
        or activation["checkpoint"]!=s.sha(folder/"checkpoint.json")
        or activation["bundle"]!=state["chosen"] or activation["plan"]!=state["plan"]
        or activation["model"]!=s.sha(s.model_path(slot,choice["adopt"]))
        or summary["input"]!=choice["consumption"]
    ):
        raise ValueError("active model readback")
    raw=cohorts.open_bank(s.DATA,s.OUT,"C",admission)
    _,seen,quality,sizes,text=learn.inspect_task(
        raw,folder,"C",slot,token,admission,activation["model"],
    )
    # Independently run the original binary64 model on only the realized history.
    model=receiver.load(s.model_path(slot,choice["adopt"]),activation["model"])
    norm=h.reference(s.ASSETS)[1]
    y=np.empty_like(text)
    for visible in (0,1):
        js=np.flatnonzero(seen==visible)
        for i in range(0,len(js),32):
            use=js[i:i+32]
            view=score_rows.evidence(raw,use//2,use%2,visible)
            y[use]=receiver.forward(model,"H",norm,view).logits.argmax(1)
    cold=h.read(folder/"cold.json")
    if (
        not np.array_equal(y,text) or cold["reused"]!=len(y) or cold["rendered"] or cold["reads"]
        or cold["receipt"]!=s.sha(folder/"commit.json") or cold["prior"]!=summary["account"]
    ):
        raise ValueError("cold readback")
    publication=dict(
        active=s.sha(f/"active.json"),checkpoint=s.sha(folder/"checkpoint.json"),
        committed=s.sha(folder/"commit.json"),readback=s.sha(folder/"cold.json"),
        actor="isolated-state",files=int(sizes.size),model=activation["model"],
        exact_answer=s.digest(h.stamp(dict(words=y))),quality=quality.mean(0).tolist(),
    )
    observation=dict(
        **activation,run="task-C",committed=publication["committed"],delivered=len(y),
        files=int(sizes.size),publication=h.save(f/"publication.json",publication),
    )
    s.emit(slot,"next",observation,token,b)
    end=s.confirm(slot,"next",token,b,audit=True)
    if end["disposition"]!="UsedByNextTask" or end["awaiting"] is not None:
        raise ArithmeticError("missing observation")
    print(slot,end["head"],end["disposition"],end["negative"],end["replays"],flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    cmds=dict(vote=vote,propose=propose,select=select,finish=finish)
    p.add_argument("op",choices=("cross",*cmds))
    for key in ("token","admission","exam","report"):
        p.add_argument(key)
    p.add_argument("proof",nargs="?")
    p.add_argument("slot",nargs="?",choices=s.SLOTS)
    a=p.parse_args()
    os.umask(0o077)
    args=(a.token,a.admission,a.exam,a.report)
    if a.op=="cross":
        cross(*args)
    else:
        cmds[a.op](a.slot,*args,a.proof)
