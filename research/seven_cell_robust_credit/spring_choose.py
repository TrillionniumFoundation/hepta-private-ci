"""Fixed four-site exercise. All choices use only the first two periods."""
from collections import deque
from datetime import date
import json
from pathlib import Path
import sys

from delay_cycle import IMAGE, NAMES, check, engine, fingerprint, optimize, parse, tasks, wire
from delay_source import pin
from spring_source import SITES

HERE=Path(__file__).resolve().parent
S=1<<16
UNIT=4096
CONFIG=((28,16),None,(14,16),(14,4),(56,4),(56,16))
START=NAMES[:2]


def read(file):
    return json.loads((HERE/file).read_bytes())


def period(site,name,folder):
    if name=="train":
        n=site+"-2025C"
        file=folder/(n+".csv")
        meta=read("delay_c.json")[n]
        y,code=2025,"C"
    else:
        check(name in ("pre","test"))
        mark,code=("01","A") if name=="pre" else ("05","B")
        file=folder/(site+"-2026"+mark+".csv")
        index=read("spring_"+name+".json")
        check({p.name for p in folder.iterdir()}==set(index))
        meta=index[file.name]
        y=2026
    check(not folder.is_symlink() and not file.is_symlink() and pin(file.read_bytes(),site)==meta)
    data,summary=parse(file,site,y,code)
    if name=="pre":
        summary["complete"] &= len(data)>=10
    return data,summary


def fit(history):
    counts=[[1,2] for _ in range(48)]
    for _,xs,ys in history:
        for (_,g,x),y in zip(xs,ys,strict=True):
            counts[g][0]+=int(abs(x-y)>20)
            counts[g][1]+=1
    return [S*a//n for a,n in counts]


def visible(batch):
    return [(stamp,xs) for stamp,xs,_ in batch]


def predict(table,batch,setting):
    if not setting:
        return [[table[g] for _,g,_ in xs] for _,xs in batch]
    width,mass=setting
    calendar={}
    groups=[deque() for _ in range(48)]
    active=[0]*48
    out=[]
    for stamp,xs in batch:
        day=date.fromisoformat(stamp).toordinal()
        previous=calendar.pop(day-7,{})
        calendar={t:v for t,v in calendar.items() if t>day-7}
        calendar[day]={}
        today=[]
        for h,g,x in xs:
            check(h not in calendar[day])
            calendar[day][h]=x
            q=groups[g]
            while q and q[0][0]<=day-width:
                active[g]-=q.popleft()[1]
            if h in previous:
                scored=int(abs(x-previous[h])>20)
                q.append((day,scored))
                active[g]+=scored
            today.append((mass*table[g]+S*active[g])//(mass+len(q)))
        out.append(today)
    return out


def split(predictions):
    n=len(predictions)
    return [[x for day in predictions[n*i//10:n*(i+1)//10] for x in day] for i in range(10)]


def choose(trace,predicted,discrete=False):
    e=trace["external"]
    panel=trace["panel"]
    keep=[e,0]
    value=0
    original=min(trace["accepted"],key=lambda n:sum(panel[n]))
    distances={}
    for name in trace["accepted"]:
        if name==e:
            continue
        ds=[sum((x-y)**2 for x,y in zip(p,q,strict=True))
            for p,q in zip(predicted[e],predicted[name],strict=True)]
        distances[name]=ds
        for u in ([16] if discrete else range(1,17)):
            bounds=[16*u*(UNIT*(a-b)-(UNIT-1))+u*(16-u)*d
                    for a,b,d in zip(panel[e],panel[name],ds,strict=True)]
            score=sum(bounds)-max([0]+bounds)
            if score>value:
                keep=[name,u]
                value=score
    return dict(E=e,R=original,pair=keep,lower=value,distances=distances)


def search(module,start,b,predicted):
    blocks=tasks(b)
    def query(name,i):
        labels=[int(abs(x-y)>20)*S for _,xs,ys in blocks[i]
                for (_,_,x),y in zip(xs,ys,strict=True)]
        return sum((v-t)**2 for v,t in zip(predicted[name][i],labels,strict=True))//UNIT
    winner,trace=optimize(module,2026,start,query,"E")
    check(winner==trace["external"])
    h,j=[choose(trace,predicted,k) for k in (False,True)]
    check(h["lower"]>=j["lower"] and h["E"]==j["E"]==winner)
    visits=[i for _,indices,_ in trace["trace"] for i in indices]
    check(set(visits)==set(range(10)))
    lengths=[len(block) for block in predicted[winner]]
    return dict(trace=trace,H=h,J=j["pair"],J_lower=j["lower"],
                calls=len(visits),unique=sum(lengths),repeated=sum(lengths[i] for i in visits))


def freeze(source,pre,wheel):
    module=engine(wheel)
    rows={}
    for site in SITES:
        a,ma=period(site,"train",source)
        b,mb=period(site,"pre",pre)
        entry=rows[site]=dict(a=ma,b=mb,eligible=ma["complete"] and mb["complete"])
        if entry["eligible"]:
            before,after=fit(a),fit(a+b)
            p={n:split(predict(before,visible(b),s)) for n,s in zip(NAMES,CONFIG,strict=True)}
            entry.update(fit=fingerprint([before,after]),pre=fingerprint(p),
                         starts={start:search(module,start,b,p) for start in START})
    return dict(sites=rows,gepa=IMAGE,names=NAMES,config=CONFIG)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(freeze(*map(Path,sys.argv[1:]))))
