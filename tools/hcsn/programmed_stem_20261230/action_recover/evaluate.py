"""Two isolated passes. No screen or target text is exported."""
import argparse
from collections import Counter,defaultdict
import hashlib
import json
import tempfile
from basis import HERE,collect,within,marked
from holdout import masks,source
from partition import digest,pack,check,field
from policy import Model,ARMS
from run import action


def locked():
    lock=(HERE/"FROZEN.json").read_bytes()
    for key,sha in json.loads(lock).items():
        check(digest((HERE/key).read_bytes())==sha,"changed "+key)
    return digest(lock)


def identity(row):
    return digest(pack((row["episode_id"],field(row["messages"],"instruction"),
                        field(row["messages"],"screen_description"))))


class Stats:
    def __init__(self):
        self.count=Counter()
        self.recall=defaultdict(Counter)
        self.decisions={k:Counter() for k in ARMS}
        self.tasks=Counter()

    def update(self,ep,frame,boxes,outputs,kind,pt):
        self.count["n"]+=1
        self.count[kind]+=1
        if kind=="invalid":
            return
        old=[b for b,s in boxes if not s]
        new=[b for b,s in boxes]
        positive=kind=="click"
        self.count["old_boxes"]+=len(old)
        self.count["new_boxes"]+=len(new)
        self.count["old_used"]+=min(64,len(old))
        self.count["new_used"]+=min(64,len(new))
        self.count["old_empty"]+=int(not old)
        self.count["new_empty"]+=int(not new)
        if positive:
            for size,left,right in (("all",old,new),("cap64",old[:64],new[:64])):
                for radius in (0,2,5):
                    a=any(marked(b,pt,frame,radius) if radius else within(b,pt) for b in left)
                    b=any(marked(b,pt,frame,radius) if radius else within(b,pt) for b in right)
                    c=self.recall[size+"_"+str(radius)]
                    c["old"]+=int(a)
                    c["new"]+=int(b)
                    c["gained"]+=int(b and not a)
                    c["lost"]+=int(a and not b)
                    if size=="cap64" and radius==5:
                        self.tasks[ep]+=int(b)-int(a)
        for arm,index in zip(ARMS,outputs,strict=True):
            c=self.decisions[arm]
            if index<0:
                c["miss" if positive else "stayed"]+=1
            elif not positive:
                c["false_click"]+=1
            else:
                box,s=boxes[index]
                hit=within(box,pt)
                c["hit" if hit else "wrong"]+=1
                c["near"]+=int(marked(box,pt,frame,5))
                c["new_rect_hit"]+=int(hit and s==1)
                c["newly_reachable_hit"]+=int(hit and not any(within(b,pt) for b in old[:64]))

    def summary(self):
        arms={}
        for arm,c in self.decisions.items():
            data={k:c[k] for k in ("hit","near","wrong","miss","stayed","false_click",
                                    "new_rect_hit","newly_reachable_hit")}
            lost=c["wrong"]+c["false_click"]
            check(c["hit"]+lost+c["miss"]+c["stayed"]+self.count["invalid"]==self.count["n"],"denominator")
            data["refusals"]=c["miss"]+c["stayed"]
            data["utility4"]=c["hit"]-4*lost
            arms[arm]=data
        check(arms["main"]==arms["direct"],"same function")
        comparison={k:sum(f(d) for d in self.tasks.values()) for k,f in
                    (("positive",lambda x:x>0),("tie",lambda x:x==0),("negative",lambda x:x<0))}
        gain=sum(self.tasks.values())
        ok=arms["main"]["utility4"]>max(arms[k]["utility4"] for k in
                  ("stop","static_shape","static_title","static_command","old"))
        return dict(counts=self.count,recall=dict(self.recall),task_net=comparison,
                    near5_gain=gain,candidate_gain=gain>0,policy_gain=ok,arms=arms)


def run(test,new=None):
    stamp=locked()
    if new:
        groups,meta=masks(test,new)
    else:
        groups,meta={"seen":None},{}
    stats={k:Stats() for k in groups}
    seal=hashlib.sha256()
    model=Model()
    with tempfile.TemporaryFile(dir=HERE) as f:
        for row in source(new or test,bool(new)):
            view,items,labels=collect(row["messages"])
            clickable=[v for v in items if v[1]<=1]
            pred=model.predict(view,clickable,labels)
            seq=pack((identity(row),view.bounds,[(b,s) for b,s,_,_ in clickable],pred))+b"\n"
            seal.update(seq)
            f.write(seq)
        seal_digest=seal.hexdigest()
        f.seek(0)
        check(digest(f.read())==seal_digest,"changed observation")
        f.seek(0)
        for row in source(new or test,bool(new)):
            name,frame,boxes,pred=json.loads(f.readline())
            check(name==identity(row),"order")
            ep=row["episode_id"]
            try:
                cls,point,_=action(field(row["messages"],"assistant"))
                cls="click" if point is not None else "nonclick"
            except (ValueError,TypeError,AttributeError,KeyError):
                cls,point="invalid",None
            for label,episodes in groups.items():
                if episodes is None or ep in episodes:
                    stats[label].update(ep,frame,boxes,pred,cls,point)
        check(not f.read(1),"length")
    return dict(freeze=stamp,meta=meta,prediction_sha256=seal_digest,hia_calls=model.calls,
                groups={k:v.summary() for k,v in stats.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("test")
    p.add_argument("--new")
    a=p.parse_args()
    print(json.dumps(run(a.test,a.new),indent=2))
