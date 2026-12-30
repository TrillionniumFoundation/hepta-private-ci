"""Disjoint development catalogue, current frame only, seal before answers."""
from library import *
from source16 import load,gate
from evaluate import pack,identity
from empty import install
import argparse,hashlib


def lock():
    install()
    b=(HERE/"FROZEN.json").read_bytes()
    for n,h in json.loads(b).items():
        check(sha((HERE/n).read_bytes())==h,n)
    return sha(b)


def predict(root,lib,split):
    model=Reader(lib)
    outputs=[]
    full=hashlib.sha256()
    plain=hashlib.sha256()
    for raw in load(root,split):
        goal,tree=frame0(raw)
        f,boxes,out,x=model.predict(goal,tree)
        key=identity(goal,"",tree)
        full.update(pack((key,f,boxes,out,x))+b"\n")
        plain.update(pack((key,f,boxes,tuple(o for k,o in zip(ARMS,out) if k!="supervised"),x))+b"\n")
        outputs.append((key,f,boxes,out,x))
    return outputs,full.hexdigest(),plain.hexdigest(),model.calls


class Scores:
    def __init__(self):
        self.count=Counter()
        self.arms={k:Counter() for k in ARMS}

    def add(self,a,frame,boxes,out,x):
        kind=a["action_type"]
        self.count.update(tasks=1,home=int(x[3]),named=int(x[0]),current_match=int(x[8]),
                          grounded=int(x[4]),supported=int(x[6]))
        self.count[kind]+=1
        for k,(t,v) in zip(ARMS,out,strict=True):
            c=self.arms[k]
            hit=raw=False
            if t=="open_app" and kind==t:
                hit=agree(v,a["app_name"])
                raw=(v==a["app_name"])
            if t=="click" and kind==t:
                point=(a["x"],a["y"])
                hit=inside(boxes[v],point)
                raw=near(boxes[v],point,frame)
            yes=t!="stay"
            c.update(proposals=int(yes),refusal=int(not yes),hit=int(hit),exact=int(raw),
                     utility=int(hit)-4*int(yes and not hit),strict_utility=int(raw)-4*int(yes and not raw),
                     launch=int(t=="open_app"),press=int(t=="click"),press_hit=int(t=="click" and hit),
                     wrong_type=int(yes and t!=kind),wrong_argument=int(t==kind and yes and not hit),
                     error=int(yes and not hit))

    def summarize(self):
        check(self.arms["primary"]==self.arms["integer"],"control")
        for k,v in self.arms.items():
            check(v["hit"]+v["error"]==v["proposals"]==self.count["tasks"]-v["refusal"],"count")
            check(v["utility"]==v["hit"]-4*v["error"],"reward")
        best=max(self.arms[k]["utility"] for k in ("stop","home","language","direct_state","different","registered","catalogue"))
        return dict(counts=self.count,arms=self.arms,direct_max=best,above_direct=self.arms["primary"]["utility"]>best)


def run(root,split,dev=False):
    stamp="development" if dev else lock()
    check(not dev or split=="old","boundary")
    if split=="new":
        gate()
    unlabeled,seen=build(root,False)
    _,_,anon,calls=predict(root,unlabeled,split)
    lib,seen=build(root,True)
    check(seen.counts()["ids"]==10563,"base")
    if split=="new":
        extend_seen(root,seen)
    outputs,seal,unlab,calls=predict(root,lib,split)
    check(anon==unlab,"label dependence")
    reverse=hashlib.sha256()
    group={k:Scores() for k in ("all","strict","new_application","strict_home","strict_other")}
    exclusions=Counter()
    for rec,(key,f,boxes,out,x) in zip(load(root,split),outputs,strict=True):
        goal,tree=frame0(rec)
        check(key==identity(goal,"",tree),"binding")
        reverse.update(pack((key,f,boxes,out,x))+b"\n")
        ep=canonical(rec,True)
        overlap=seen.reasons(task(ep))
        exclusions.update(episodes=1,id=int(overlap[0]),exact=int(overlap[1]),normalized=int(overlap[2]),
                           removed=int(any(overlap)),empty=int(not ep[b"actions"]))
        if not ep[b"actions"]:
            continue
        first=json.loads(bytes(ep[b"actions"][0]))
        args=first,f,boxes,out,x
        group["all"].add(*args)
        if not any(overlap):
            group["strict"].add(*args)
            group["strict_home" if x[3] else "strict_other"].add(*args)
            if x[0] and not(x[4] or x[6]):
                group["new_application"].add(*args)
    check(reverse.hexdigest()==seal,"same predictions")
    return dict(evaluation=split,stamp=stamp,reference=seen.counts(),library=lib.counts(),unlabeled=unlabeled.counts(),
                calls=calls,seal=seal,unlabeled_seal=unlab,exclusions=exclusions,
                **{k:g.summarize() for k,g in group.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("split",choices=("old","new"))
    a=p.parse_args()
    print(json.dumps(run(a.root,a.split),indent=2))
