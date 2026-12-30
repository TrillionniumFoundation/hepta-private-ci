"""Aligned replay. The automatic pass is sealed before any references or low commands are read."""
from pathlib import Path
from collections import Counter
from clock import SELECT,DIR,track
from decode import records,prefixes,window,inside,near,observation,label
from evaluate import identity,pack
from empty import canonical,install
from selector import Model
from planner import Planner
from mask import history,with_dev,current
from fetch import sha,check
import argparse,hashlib,json

ARMS=("auto","auto_direct","static","static_direct","longest","explicit","high","human","stop")


def stamp():
    lock=(DIR/"FROZEN.json").read_bytes()
    for k,h in json.loads(lock).items():
        check(sha((DIR/k).read_bytes())==h,k)
    install()
    return sha(lock)


def automatic(root,split):
    rows=[]
    pred=hashlib.sha256()
    calls=Counter()
    for path,meta in prefixes(root,split):
        for raw in records(path,meta):
            goal,forest=track(raw)
            actor=Planner(goal)
            emitted=[]
            for tree in forest:
                frame,items=window(tree)
                indices=actor.step(frame,items)
                key=identity(goal,"",tree)
                row=(key,indices)
                pred.update(pack(row)+b"\n")
                emitted.append(row)
            rows.append(tuple(emitted))
            calls.update(weight_and_trace=actor.calls,receiver=actor.model.calls,frames=len(emitted))
    return tuple(rows),pred.hexdigest(),calls


def utility(j,p,boxes):
    if j<0:
        return 0
    return 1 if p is not None and inside(boxes[j],p) else -4


class Group:
    def __init__(self):
        self.n=Counter()
        self.r={k:Counter() for k in ARMS}
        self.align=Counter()

    def add(self,seq):
        if not seq:
            return
        clicked=any(p is not None for _,p,_,_ in seq)
        self.n.update(rows=len(seq),episodes=1,with_click=int(clicked),first_click=int(seq[0][1] is not None))
        for i,(pred,p,boxes,frame) in enumerate(seq):
            self.n.update(click=int(p is not None),nonclick=int(p is None),
                          reachable=int(p is not None and any(inside(b,p) for b in boxes)))
            aa=utility(pred["auto"],p,boxes)
            hh=utility(pred["human"],p,boxes)
            self.align.update(common_hit=int(aa==hh==1),auto_only_hit=int(aa==1 and hh!=1),
                              human_only_hit=int(hh==1 and aa!=1),same_click=int(aa!=0 and pred["auto"]==pred["human"]),
                              no_common_hit=int(aa!=1 and hh!=1),
                              receiver_rejected=int(pred["auto_direct"]>=0 and pred["auto"]<0),
                              receiver_changed=int(pred["auto"]>=0 and pred["auto_direct"]!=pred["auto"]),
                              policy_changed=int(pred["auto"]!=pred["static"]))
        for k in ARMS:
            c=Counter()
            consecutive=True
            for i,(pred,p,boxes,frame) in enumerate(seq):
                j=pred[k]
                v=utility(j,p,boxes)
                consecutive=consecutive and v==1
                c.update(hit=int(v==1),wrong=int(v<0 and p is not None),false_click=int(v<0 and p is None),
                         refusal=int(v==0),miss=int(v==0 and p is not None),utility=v,
                         near=int(v==1 and near(boxes[j],p,frame)),prefix=int(consecutive))
                if i==0:
                    c.update(first_hit=int(v==1),first_error=int(v<0),first_utility=v)
            bad=c["wrong"]+c["false_click"]
            c.update(error=bad,tasks_with_hit=int(c["hit"]>0),tasks_with_error=int(bad>0),
                     short_exact=int(clicked and not bad and not c["miss"]),
                     all_steps_hit=int(consecutive),prefix_two=int(c["prefix"]>=2))
            self.r[k].update(c)

    def output(self,old):
        check(self.n["rows"]==old["counts"]["rows"] and self.n["click"]==old["counts"]["clicks"],"same denominator")
        for k,t in (("human","main"),("high","high")):
            ref=old["arms"][t]
            act=self.r[k]
            check(all(act[f]==ref[f] for f in ("hit","near","wrong","error","false_click","miss","refusal")),"same arm")
            check(act["utility"]==ref["utility4"] and act["short_exact"]==ref["tasks_click_exact"],"same task")
        for k,c in self.r.items():
            check(c["hit"]+c["error"]+c["refusal"]==self.n["rows"],"counts")
            check(c["prefix"]<=c["hit"] and c["first_hit"]<=c["prefix"],"prefix")
            check(c["near"]<=c["hit"]<=self.n["reachable"],"geometry")
            check(c["utility"]==c["hit"]-4*c["error"],"cost")
        good=self.r["auto"]["utility"]>max(self.r[k]["utility"] for k in
                                           ("static","longest","explicit","high","stop","auto_direct","static_direct"))
        return dict(counts=self.n,arms=self.r,comparison=self.align,strict_gain=good)


def run(root,split):
    lock=stamp()
    rows,seal,calls=automatic(root,split)
    ref=json.loads((SELECT/("HOLDOUT" if split=="hold" else "DEVELOPMENT")).with_suffix(".json").read_bytes())
    seen=history(root)
    if split=="hold":
        with_dev(root,seen)
    idx=0
    r1=hashlib.sha256()
    r2=hashlib.sha256()
    groups={"all":Group(),"strict":Group()}
    receiver=Model()
    for path,meta in prefixes(root,split):
        for raw in records(path,meta):
            ep=canonical(raw,True)
            sid=current(ep)
            seq=[]
            for i,(key,pred) in enumerate(rows[idx]):
                r1.update(pack((key,pred))+b"\n")
                tree=ep[b"accessibility_trees"][i]
                check(key==identity(bytes(ep[b"goal"][0]).decode(),"",tree),"same causal view")
                if i==len(ep[b"actions"]):
                    continue
                goal,cmd,tree=observation(ep,i)
                f,items=window(tree)
                boxes=tuple(t.rect for t in items)
                human=receiver.predict(goal,cmd,f,items)
                r2.update(pack((identity(goal,cmd,tree),boxes,f,human))+b"\n")
                output=dict(zip(ARMS,pred+(human[2],human[0],-1),strict=True))
                seq.append((output,label(ep,i),boxes,f))
            check(len(seq)==len(ep[b"actions"]),"complete")
            groups["all"].add(seq)
            if not any(seen.reasons(sid)):
                groups["strict"].add(seq)
            idx+=1
    check(r1.hexdigest()==seal and idx==len(rows),"auto binding")
    check(r2.hexdigest()==ref["seal"],"exact previous human and high")
    return dict(lock=lock,source=split,material="seen",automatic_seal=seal,reference_seal=r2.hexdigest(),
                calls=calls,groups={k:g.output(ref["groups"][k]) for k,g in groups.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("split",choices=("dev","hold"))
    a=p.parse_args()
    print(json.dumps(run(a.root,a.split),indent=2))
