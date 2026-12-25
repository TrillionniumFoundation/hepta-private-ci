"""Training uses completed source tables. Present cohort only supplies A/B states."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from event_fit import ident
from menu_fit import FRESH,WAVES,load
from menu_walsh import Surface,propose
from offspring_rules import FIXED,load_table,pick,pin,propose as rank_proposals
from replay import HERE,digest,read,same

ORDERS=(1,2,4,8)
FILES=("MENU_PLAN.md","menu_inputs.json","menu_fit.py","menu_prefix.json","menu_walsh.py",
       "menu_rules.py","menu_score.py","offspring_all.json")


def pins():
    return {**pin(),**{p:digest(HERE/p) for p in FILES}}


def source_surface(b,c):
    return Surface(*[[F(r["bill"]) for r in data["candidates"]] for data in (b,c)])


def train(wave,archive,cache,precision=40):
    completed=[read("offspring_D.json")["sources"]]
    surfaces=[]
    degree=2
    for batch in ("E","F","G"):
        voted=read("offspring_"+batch+"_score.json")["feedback"]
        completed.append(voted)
        for name in voted:
            surfaces.append(source_surface(load_table(archive,name,"masks"),load_table(archive,name,"all")))
    for past in WAVES[:WAVES.index(wave)]:
        data=read("menu_"+past+"_score.json")
        same(data["code"],pins(),"prior method")
        completed.append(data["feedback"])
        degree=data["next"]
        for name,row in data["sources"].items():
            file=cache/(name+"_all.json")
            same(digest(file),row["ceiling"],"completed cohort")
            surfaces.append(source_surface(load(cache,name,"masks"),json.loads(file.read_bytes())))
    variants={k:propose(surfaces,k,precision) for k in (0,*ORDERS)}
    neighbors=[degree]+[j for j in ORDERS if abs(ORDERS.index(j)-ORDERS.index(degree))==1]
    rules=dict(inherit=variants[degree],fixed=dict(masks=FIXED),parent_add=variants[0],
               static=variants[2],all_terms=variants[8],reset=propose(surfaces[-6:],2,precision),
               old=rank_proposals(completed,1))
    for k in neighbors:
        rules["order"+str(k)]=variants[k]
    if wave!="H":
        prev=WAVES[WAVES.index(wave)-1]
        rules["previous"]=read("menu_"+prev+"_lock.json")["rules"]["inherit"]
    return rules,degree,neighbors,ident(completed)


def lock(wave,archive,cache):
    rules,k,neighbors,feedback=train(wave,archive,cache)
    choices={}
    for key,registry in FRESH.items():
        if registry["batch"]!=wave:
            continue
        table=load(cache,key,"masks")["candidates"]
        masks={name:pick(table,r["masks"]) for name,r in rules.items()}
        masks["grid"]=pick(table,range(256))
        delta={name:float(F(table[m]["bill"])-F(table[0]["bill"])) for name,m in masks.items()}
        if max(delta.values())>0:
            raise ValueError("B baseline dominated")
        choices[key]=dict(masks=masks,B_delta=delta,states={str(m):table[m]["states"] for m in set(masks.values())|{0}})
    same(len(choices),6,"held-out group")
    return dict(batch=wave,degree=k,compare=neighbors,rules=rules,completed=feedback,
                sources=choices,code=pins())


if __name__=="__main__":
    print(json.dumps(lock(sys.argv[1],*(Path(p).resolve() for p in sys.argv[2:])),sort_keys=True,indent=2))
