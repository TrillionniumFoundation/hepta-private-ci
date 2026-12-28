"""Decompose the historical content change by fixed final support, never for prediction."""
from collections import Counter
from hashlib import sha256
from math import fsum,log2
from pathlib import Path
import json
import sys

from hazard_trial import eighth,partition,read,sixth
from massive_panel import LANG,body,digest,require
from utf8_content import Prefix,STOP,encode,train
from utf8_content_archive import check


def archive(paths):
    pack=json.loads(check())
    _,data=read(paths[0])
    panels=dict(first=data["test"],sixth=sixth(paths[1]),eighth=eighth(paths[2]))
    history=[r for v in partition(data["train"],178) for r in v]
    require(digest(history)==pack["training"] and
            all(digest([r[4] for r in x])==pack["panels"][k] for k,x in panels.items()),"same inputs")
    return pack,data,panels


def heads(sample,pack):
    out=[]
    for n in (22,178):
        values=encode([w for part in partition(sample,n) for w in part])
        t=train(values)
        require(sha256(t.raw()).hexdigest()==pack["sizes"][str(n)]["table"],"native training")
        out.append(t)
    return out


def score(t,slot,y):
    num,den=t.factors(slot,y)
    if slot[0]==0:
        den-=t.factors(slot,STOP)[0]
    return log2(den/num)


def split(models,words):
    _,last=models
    costs=[[[],[]] for j in range(3)]
    cases=Counter()
    for w in words:
        p=Prefix()
        for y in w.encode():
            slot=p.slot()
            seen=last.rows[slot][y]>0
            anywhere=last.rows[slot[0],-1][y]>0
            k=2 if seen else 1 if anywhere else 0
            for t,d in zip(models,costs[k],strict=True):
                d.append(score(t,slot,y))
            cases[k]+=1
            p.append(y)
    n=cases.total()
    values=[]
    for k,(early,late) in enumerate(costs):
        a,b=fsum(early),fsum(late)
        values.append(dict(count=cases[k],initial=a,final=b,change_per_byte=(b-a)/n))
    return dict(bytes=n,strata=values)


def run(paths):
    pack,data,panels=archive(paths)
    models=heads(data["train"],pack)
    out={}
    for name,items in panels.items():
        groups={"seen":[r[4] for r in items if r[1]<4],"transfer":[r[4] for r in items if r[1]>=4]}
        groups.update({lang:[r[4] for r in items if r[1]==j] for j,lang in enumerate(LANG)})
        out[name]={}
        for key,words in groups.items():
            row=split(models,words)
            for n,label in (("22","initial"),("178","final")):
                p=pack["sizes"][n]["panels"][name]
                x=(p["languages"] if key in LANG else p)[key]
                require(row["bytes"]==x["bytes"] and
                        abs(fsum(r[label] for r in row["strata"])/row["bytes"]-
                            x["content"]["native"]["bits_per_event"])<1.e-12,"historical loss")
            out[name][key]=row
    return dict(groups=["absent_state","absent_bucket","present"],panels=out)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(list(map(Path,sys.argv[1:]))))+b"\n")
