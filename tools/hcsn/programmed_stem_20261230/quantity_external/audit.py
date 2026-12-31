"""Second pass: compare every retained item against old and retained texts, no keys."""
from collections import Counter
from fractions import Fraction
import json,sys,ast,re
from pathlib import Path

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from protocol import lock,sources,paths,verified,read_blob,display,need,sha,pack
from assembly import rows,question
from history import restore
from rules import feature,family,eligible,numbers


def pairs(old,keep):
    old_features=[feature(q) for q in old]
    new_features=[feature(q) for q in keep]
    known=set(y for _,y in old_features if y)
    for _,ns in new_features:
        if ns:need(ns not in known,"sequence collision")
        if ns:known.add(ns)
    summary={}
    for i in range(3):
        grams=[]
        raw=set()
        rates=[]
        for j,(fields,_) in enumerate(old_features+new_features):
            text=fields[i]
            view=set(zip(text,text[1:],text[2:]))
            if j>=len(old):
                need(text not in raw,"text collision")
                for other in grams:
                    short,long=sorted((len(view),len(other)))
                    if short*5<long*3:continue
                    top=len(view&other)
                    bottom=len(view|other)
                    if not bottom:continue
                    need(5*top<4*bottom,"near collision")
                    if 5*top>=3*bottom:rates.append(Fraction(top,bottom))
            raw.add(text)
            grams.append(view)
        summary[("literal","number_mask","renamed")[i]]=dict(
            count_at_least_60pct=len(rates),largest_if_at_least_60pct=str(max(rates)) if rates else None)
    return summary


def audit(work,task):
    private,area=paths(work,task)
    meta=json.loads((private/"receipt.json").read_bytes())
    need(meta["plan"]==lock(work,task))
    keep=json.loads(verified(private/"questions.json",meta["questions"]))
    links=json.loads(verified(private/"map.json",meta["mapping"]))
    need(len(keep)==len(links)==meta["n"])
    need(keep==sorted(keep,key=lambda q:sha(b"independent.zh.order.1\0"+q.encode())))
    catalog={s["config"]:rows(work,s,read_blob(private,s)) for s in sources(task)}
    locations=set()
    for text,row in zip(keep,links,strict=True):
        loc=row["source"],row["index"]
        need(loc not in locations)
        locations.add(loc)
        obj=catalog[loc[0]][loc[1]]
        need(question(obj)==text and not eligible(text))
        need(family(text)==row["family"])
        if task=="primary":need(numbers({x:obj[x] for x in "ABCD"}))
    history,_=restore(work)
    probes=sorted({v.value for src in ('rules.py','smoke.py') for v in ast.walk(ast.parse((D/src).read_bytes()))
            if isinstance(v,ast.Constant) and type(v.value) is str and len(v.value)>=8
            and re.search('[一-龥]',v.value) and re.search('[0-9]',v.value)})
    history.extend(probes)
    if task=="challenge":
        host,_=paths(work,"primary")
        for record in sources("primary"):
            history.extend(r["question"] for r in rows(work,record,read_blob(host,record)))
    need(len(history)==meta["historical"]+meta["additional"]+meta["canaries"])
    return dict(task=task,old=len(history),retained=len(keep),source_reads=len(locations),matches=pairs(history,keep),
                across=len(history)*len(keep),internal=len(keep)*(len(keep)-1)//2)


if __name__=="__main__":
    _,w,t=sys.argv
    print(display(audit(Path(w).resolve(),t)).decode(),end="")
