"""Four-expert online learning with archived service masks. Freeze first, then score."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np

from circuit_recount import BIDS
from feedback_readout import Readout
from feedback_train import Train
from feedback_experts import EXPERTS,ORIGIN,ORDER_SEED,SCALE,records,targets
from feedback_steps import alternatives,choice
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_trial import arrays,SOURCE

POLICIES=("local","shared","omit")
KINDS=("hia","full","bp")
ARMS=tuple(k+"_"+p for k in KINDS for p in POLICIES)
FIXED=(*EXPERTS,"plurality","weighted")
KEYS=(*FIXED,*ARMS,"any")
VERSIONS=tuple((arm,j) for arm in ARMS
               for j in range(1 if arm.endswith("_shared") else 10))


def summary(rows):
    def total(block):
        n=sum(r[0]>=0 for r in block)
        base={key:sum(r[0]==r[1][key] and r[0]>=0 for r in block) for key in KEYS}
        pairs={}
        for name in ARMS+("plurality","weighted"):
            got=[]
            for prev in ("adaptive","bp","weighted","bp_"+name.split("_")[-1] if name in ARMS else "plurality"):
                win=loss=0
                for label,a in block:
                    if label>=0:
                        win+=int(a[name]==label and a[prev]!=label)
                        loss+=int(a[name]!=label and a[prev]==label)
                got.append((prev,win,loss))
            pairs[name]=got
        return dict(n=len(block),known=n,other=sum(y==-2 for y,a in block),
                    unknown=sum(y==-1 for y,a in block),correct=base,pairs=pairs)
    groups=[total(b) for b in rows]
    panel=total([r for block in rows for r in block])
    strict={k:sum(r["correct"][k]>max(r["correct"][m] for m in ("adaptive","bp"))
                  for r in groups) for k in KEYS}
    return dict(services=groups,total=panel,wins_both=strict)


def evaluate(data,labels,reader,editor,start):
    online=start is None
    models={(arm,j):ORIGIN if online else bytes.fromhex(start[arm][j]) for arm,j in VERSIONS}
    rows=[[] for _ in range(10)]
    edits=[0]*10
    histories={p:sha256() for p in ARMS}
    stats={p:Counter() for p in ARMS}
    stream=sha256()

    def advance(arm,j,X,goals):
        kind,policy=arm.split("_")
        previous=models[arm,j]
        pred=reader.evaluate(previous,X)
        if kind=="hia":
            before,receipt,nxt=editor.advance(previous,X,goals)
            require(before==pred,"readouts")
            gain=[move[2] for move in receipt]
        else:
            nxt,gain=alternatives(kind,previous,pred,goals)
        after=reader.evaluate(nxt,X)
        require(all((g-z)**2-(g-y)**2==d and d>=0 for g,z,y,d in
                    zip(goals,pred["logits"],after["logits"],gain,strict=True)),"numeric transition")
        histories[arm].update(bytes([j])+nxt)
        stats[arm].update(calls=1,columns=sum(d>0 for d in gain),decrease=sum(gain))
        models[arm,j]=nxt

    for i,j,X,act,vote,weighted in data:
        answers=dict(zip(EXPERTS,act,strict=True))
        answers["plurality"],answers["weighted"]=vote,weighted
        for arm in ARMS:
            current=models[arm,0 if arm.endswith("_shared") else j]
            answers[arm]=choice(reader.evaluate(current,X),act)
            stream.update(current)
        # The action stream is committed before reading the current row's target.
        stream.update(body([i,j,X,answers]))
        label=int(labels[i,j])
        answers["any"]=label if label>=0 and label in act else -3
        rows[j].append((label,answers))
        goals=targets(act,label)
        if online and goals is not None:
            require(label>=0,"unexpected update")
            edits[j]+=1
            for kind in KINDS:
                advance(kind+"_shared",0,X,goals)
                advance(kind+"_local",j,X,goals)
                for other in range(10):
                    if other!=j:
                        advance(kind+"_omit",other,X,goals)
    encoded={arm:[models[a,j].hex() for a,j in VERSIONS if a==arm] for arm in ARMS}
    if online:
        for kind in KINDS:
            require(stats[kind+"_local"]["calls"]==stats[kind+"_shared"]["calls"]==sum(edits)
                    and stats[kind+"_omit"]["calls"]==9*sum(edits),"update accounting")
    else:
        require(start==encoded and sum(edits)==0,"test mutation")
    report=summary(rows)
    report.update(stream=stream.hexdigest(),training_events=edits)
    if online:
        report.update(models=encoded,stats=stats,transitions={k:h.hexdigest() for k,h in histories.items()})
    return report


def main(folder,bid_source,menu_source,hm_read,hm_train,stage,*rest):
    menus=checked(Path(menu_source)/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(Path(bid_source)/"circuit_bid.json",BIDS)
    editor=Train(hm_train)
    reader=Readout(hm_read)
    train=arrays(Path(folder),"freeze")
    data,labels,stamp=records(train,menus,bid,True)
    report=evaluate(data,labels,reader,editor,None)
    frozen=dict(source=SOURCE,bid=BIDS,menus=FROZEN,scale=SCALE,order=ORDER_SEED,features=stamp,
                read=reader.image,train=editor.image,report=report)
    if stage=="freeze" and len(rest)==0:
        return frozen
    require(stage=="score" and len(rest)==2,"mode")
    expected=checked(Path(rest[0]),rest[1])
    require(body(frozen)==body(expected),"different development replay")
    test=arrays(Path(folder),"score")
    require(test["keep"].all(),"test rows")
    data,labels,stamp=records(test,menus,bid,False)
    assessment=evaluate(data,labels,reader,editor,expected["report"]["models"])
    totals=assessment["total"]
    require(totals["correct"]["adaptive"]==963 and totals["correct"]["bp"]==956
            and totals["n"]==1003 and totals["other"]==14 and totals["unknown"]==6,"baseline")
    return dict(frozen=rest[1],features=stamp,report=assessment)


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(*sys.argv[1:]))+b"\n")
