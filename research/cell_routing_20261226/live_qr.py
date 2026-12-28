"""Audit each public observation batch without an incremental state or inverse.

Only public task parsing, E5 feature coordinates and serialization are shared.
Solve regularized least squares as an augmented rectangular system each time.
"""
from collections import Counter
from hashlib import sha256
import sys
import numpy as np

from massive_data import N,ROOT,checked,dataset
from massive_panel import body,digest,require
from massive_prior import external

PINS={
    "s":"e473b7a710cf8e184593f6085684c29a4ca13b2fa69465efd05ce4079dacd27c",
    "q":"5a32999c4987ec26df01f406f5103e695bc31c926c0463ba53a6d877eb4240cb",
    "m":"8141e6b0989bee27eb3928d25ad5a803679fddfe02466bd0f2d03cd627b6b1ca",
    "complete":"73e0a7724e3dfba049d3ef179944843b571b4df15fca84c652459c22c47ad27a",
    "check":"60896f5c5011bc589a97d26d0f9e19c0c63bf85acb5694cae5a1a4fd8a0732a8",
}


def solve(x,codes,mask,prior,scale):
    indices=np.flatnonzero(mask)
    y=np.eye(prior.shape[1])[codes[indices]]
    a=np.vstack([x[indices],scale*np.eye(x.shape[1])])
    b=np.vstack([y,scale*prior])
    q,r=np.linalg.qr(a,mode="reduced")
    return np.linalg.solve(r,q.T@b)


def decide(x,weights,domains):
    route,leaf=(x@m-np.arange(m.shape[1])*1.e-10 for m in weights)
    direct=leaf.argmax(axis=1)
    allowed=route.argmax(axis=1)[:,None]==domains
    split=np.where(allowed,leaf,-np.inf).argmax(axis=1)
    return np.column_stack((direct,split))


def account(before,accepted,bit):
    require(type(bit) is int and bit in (1,2,4) and before.shape==accepted.shape
            and accepted.dtype==bool and not np.any(before&bit),"repeated source")
    return before|(accepted.astype(int)*bit),((before==0)&accepted).astype(int)


def audit(files):
    task,bank=dataset()
    inputs=external(task)
    x=inputs.x[:N]
    y=task.action[:N].astype(int)
    domains=task.owner[y]
    codes=np.stack((domains,y))
    slots=np.zeros((2,N),int)
    heads=(np.zeros((64,18)),2*inputs.p)
    queues=np.stack([np.flatnonzero(task.peer[:N]==j) for j in range(4)]).T
    require(queues.shape==(178,4) and N==712,"four peer queues")
    complete=files["complete"]
    check=files["check"]
    require(digest(complete)==check["record"] and complete["rounds"]==534,"completion")
    head="e9990c1a90d47e4170cb88350965836c14cd40c2567584ee5821d55c2857a0dc"
    require(complete["schema"]=="public-offline-q4-observation-v1" and
            len(check["sources"])==len(complete["results"])==3,"scope")
    reports=[]
    for j,k in enumerate("sqm"):
        source=files[k]
        require(source["parent"]==head and source["source"]==k and
                source["version"]==complete["schema"],"handoff")
        stats=Counter()
        hits=np.zeros((4,2),int)
        forwards=np.zeros(3,int)
        edits=np.zeros(2,int)
        transcript=sha256()
        order=[]
        duration=0
        for pos,(rows,item) in enumerate(zip(queues,source["records"],strict=True)):
            ns,pred,events,calls=item
            require(sorted(t[0] for t in events)==sorted(rows) and type(ns) is int and ns>0,
                    "event coverage")
            # Before seeing current observations, solve both models using prior approvals only.
            w=[solve(x,target,support,base,c) for target,support,base,c in
               zip(codes,slots,heads,(2.,8.),strict=True)]
            actions=decide(x[rows],w,task.owner)
            require(body(actions.tolist())==body(pred),"frozen predictions")
            hits+=actions==y[rows,None]
            record=dict(schema=source["version"],position=j*178+pos,source=k,
                        parent=head,rows=rows.tolist(),events=events,predictions=pred,
                        observation_ns=ns,calls=calls,peak=4)
            head=digest(record)
            single=0
            for i,service,choice in events:
                require(int(bank[k].choices[i,1])==choice and int(task.owner[choice])==service,
                        "observed action")
                single+=int(np.count_nonzero(task.owner==service)==1)
                route=service==int(domains[i])
                success=choice==int(y[i])
                accepted=np.array([route,success])
                slots[:,i],inc=account(slots[:,i],accepted,1<<j)
                edits+=inc
                outcome="complete" if success else "prefix" if route else "reject"
                stats[outcome]+=1
                transcript.update(body([i,*pred[int(task.peer[i])],service,choice,
                                        route,success,outcome,*inc.tolist()])+b"\n")
                order.append(i)
            require(calls==[4,4-single,single],"forward count")
            forwards+=calls
            duration+=ns
        row=complete["results"][j]
        require(source["head"]==head and row["order"]==order and row["key"]==k and
                row["events"]==transcript.hexdigest() and row["status"]==stats and
                row["edits"]==edits.tolist() and row["hits"]==hits.tolist() and
                row["forwards"]==forwards.tolist() and duration==row["observation_ns"],"summary")
        reports.append(dict(key=k,accepted=[stats["complete"]+stats["prefix"],stats["complete"]],
                            edits=edits.tolist(),support=(slots!=0).sum(axis=1).tolist(),
                            hits=hits.sum(axis=0).tolist(),forwards=int(forwards[:2].sum())))
        separate=check["sources"][j]
        require(separate["teacher"]==k and separate["events"]==row["events"] and
                separate["calls"]==row["forwards"] and separate["status"]==stats and
                separate["observation_ns"]==duration and 0<=separate["dual"]<1e-10 and
                all(separate[key]==reports[-1][key] for key in ("edits","support","hits")),
                "device check")
    require(head==complete["head"]==check["round_head"],"end")
    require(complete["states"]==[digest([s.tolist(),np.where(s,t,-1).tolist()])
                                 for s,t in zip(slots,codes,strict=True)],"final approval sets")
    active=7
    removal=[]
    for who,row in zip((2,1,4),complete["revoked"],strict=True):
        counts=[[int(np.count_nonzero(a&who)),int(np.count_nonzero(a==who))] for a in slots]
        require(row[:2]==[who,counts] and row[3]>0,"withdrawal counts")
        active^=who
        slots&=active
        removal.append([active,(slots!=0).sum(axis=1).tolist()])
    require(removal==check["removed"] and not slots.any(),"withdrawal")
    return dict(rows=reports,removed=removal,prefix_solves=2*len(queues)*len(reports),
                predictions=2*len(reports)*N,
                terminal=head,model_forwards=sum(r["forwards"] for r in reports))


def inputs():
    return {k:checked(ROOT/("live_session_"+k+".json"),v) for k,v in PINS.items()}


if __name__=="__main__":
    sys.stdout.buffer.write(body(audit(inputs()))+b"\n")
