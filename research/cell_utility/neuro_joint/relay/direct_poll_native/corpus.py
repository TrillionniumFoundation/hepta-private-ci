"""Rebuild only already-frozen active controller inputs."""
from fractions import Fraction as F
from hashlib import sha256
import json
from prefix import root
from ..direct_repeated.study import data,check,IDS
from ..direct_poll_edge.series import prepare,pair
from ..direct_poll_edge.bridge import summarize
from ..direct_tick_fold.codec import unpack
from .interface import HERE,stamp,elapsed


RATES = (F(6,11),F(17,33),F(25,44))


def rational(row):
    bounds = []
    for i in IDS:
        c,s,p = row[3*i:3*i+3]
        total = 1+c+p
        bounds.append(((RATES[i]+s)/total,(RATES[i]+s+p)/total))
    teacher = max(IDS,key=lambda i:bounds[i][0])
    if all(i==teacher or (bounds[i][1],-i)<(bounds[teacher][0],-teacher) for i in IDS):
        return teacher
    return 3+max((i for i in IDS if row[3*i+2]),key=lambda i:bounds[i][1])


def frames(tape):
    counts,success,pending = [0]*3,[0]*3,[0]*3
    asked = set()
    j = 0
    for op,_,reply in tape:
        check(op[1]==j and sum(counts)+sum(pending)==j,"observed chronology")
        if op[0]=="guard":
            check(not asked and reply is None,"caller stops")
            return
        kind,_,i = op
        check(kind in ("poll","assign") and i in IDS,"operation")
        row = bytes(v for k in IDS for v in (counts[k],success[k],0 if k in asked else pending[k]))
        yield row,i+(3 if kind=="poll" else 0)
        if kind=="poll":
            check(i not in asked and pending[i]>0,"unqueried")
            pairs = unpack(pending[i],reply,True)
            success[i] += sum(z for pos,z in pairs)
            counts[i] += len(pairs)
            pending[i] -= len(pairs)
            asked.add(i)
        else:
            check(reply in (b"",None),"dispatch")
            if reply is not None:
                pending[i] += 1
            asked.clear()
            j += 1


def describe(x,y):
    check(len(x)==len(y)*9 and set(y)<=set(range(6)),"full records")
    return dict(rows=len(y),distinct=len({x[j:j+9] for j in range(0,len(x),9)}),
                actions=[y.count(i) for i in range(6)],
                inputs=sha256(x).hexdigest(),outputs=sha256(y).hexdigest())


def corpus(archive,old,reverse):
    t = stamp()
    tasks = data(archive,"airline",False)
    rates = json.loads((HERE/"../direct_repeated/training.json").read_bytes())["teachers"]["airline"]["rate"]
    check(len(tasks)==17 and tuple(map(F,rates))==RATES,"rates")
    order = (1,0) if reverse else (0,1)
    panels = {}
    for i in order:
        batch = {k:tasks[k] for k in sorted(tasks)[i::2]}
        panel = panels[i] = prepare(batch,RATES)
        check(old["split"][i]==dict(keys=root(sorted(batch)),count=len(batch),intervals=len(panel["ends"])),"shard")
    for i in order:
        a,b = panels[i],panels[1-i]
        for mode in ("continuous","grid"):
            stream = [summarize(tape,len(a["times"]))[0] for w,tape,dst in pair(a,b,mode)]
            check(root(stream)==old["panels"][f"{i}/{mode}"]["source"]["sequence"],"frozen transcript")
    clock = dict(rebuild=elapsed(t))
    t = stamp()
    x,y = bytearray(),bytearray()
    stats = {}
    for i in (0,1):
        panel = panels[i]
        for mode,result in (("continuous",panel["continuous"]),("loss",panel["grid"][-1:])):
            start = len(y)
            for weight,tape in result:
                for row,action in frames(tape):
                    x.extend(row)
                    y.append(action)
            stats[f"{i}/{mode}"] = dict(cases=len(result),**describe(bytes(x[start*9:]),y[start:]))
    x,y = bytes(x),bytes(y)
    stats["all"] = describe(x,y)
    clock["projection"] = elapsed(t)
    t = stamp()
    check(bytes(rational(x[j:j+9]) for j in range(0,len(x),9))==y,"exact reference")
    clock["rational"] = elapsed(t)
    return x,y,stats,clock
