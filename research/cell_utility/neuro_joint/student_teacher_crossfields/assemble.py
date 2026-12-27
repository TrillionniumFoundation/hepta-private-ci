"""Authorized assistant-tape structure. The ordinal is for pairing only."""
from collections import Counter
from types import SimpleNamespace
from hashlib import sha256
from pathlib import Path
from struct import unpack
import json
import numpy as np

from ..student_teacher_crossdeadline.pair import split, amended, seals, require, digest
from ..student_teacher_crosssuffix.train import identifiers

HERE = Path(__file__).parent
PREVIOUS = HERE.parent/"student_teacher_crossreach"/"results.json"
PAIRED = HERE.parent/"student_teacher_crossdeadline"/"pair.json"
SCALES = ("constant","role","parallel","depth","prior","H","S1","S2","S4","S8","R","last_only")


def keys(history,raw):
    main=identifiers(SimpleNamespace(history=history,roles=raw))
    return (0, history//288,history//144,history//48,history//8,*main,main[1][1:])


def extract(history,cohort,mode):
    cache,encoder={},[]
    def observe(h,prefix):
        if prefix not in cache:
            cache[prefix]=len(cache)
            encoder.append(keys(h,prefix))
        idx=cache[prefix]
        require(encoder[idx][5]==h)
        return idx
    ordered=[]
    for t,name in enumerate(amended.src.TEACHERS):
        for key in sorted(cohort):
            for trial,calls in sorted(history[name][key].items()):
                counter=Counter()
                events=amended.adapt(calls,mode=="service_lookup",counter)
                outcomes=amended.src.stream(events,"lookup",observe,counter)
                require(counter["predicted"]==len(outcomes))
                for ordinal,(x,y) in enumerate(outcomes):
                    ordered.append((key,trial,t,ordinal,x,y))
    return sorted(ordered),encoder


def maps(encodings):
    outputs=[]
    for level in zip(*encodings,strict=True):
        ids={}
        outputs.append(np.array([ids.setdefault(k,len(ids)) for k in level],dtype=np.int64))
    require(len(outputs)==len(SCALES))
    tested=[]
    for parent,child in [*(zip(range(10),range(1,11))), (11,6)]:
        known={}
        for a,b in zip(outputs[parent],outputs[child]):
            require(known.setdefault(int(b),int(a))==a)
        tested.append([SCALES[parent],SCALES[child]])
    return dict(zip(SCALES,outputs,strict=True)),tested


def cases(repo,ledger):
    receipt=seals(ledger)
    _,_,folds=split.run(repo)
    logs={s:amended.src.read(repo,s)[0] for s in amended.src.TEACHERS}
    coupled=sha256()
    sample=[]
    with ledger.open("rb") as tape:
        require(tape.read(4)==b"DLC1")
        for record in receipt["panels"]:
            mode,intent=record["mode"],record["intent"]
            group=sorted(folds[intent][1])
            order,encoder=extract(logs,group,mode)
            n,u,m=unpack("<IIH",tape.read(10))
            require((len(order),len(encoder),468)==(n,u,m))
            raw=tape.read(2*n)
            require([row[-2] for row in order]==np.frombuffer(raw,dtype="<u2").tolist())
            tape.seek(u*63,1)
            coupled.update(raw)
            coupled.update(bytes(row[-1] for row in order))
            sources,tests=maps(encoder)
            size=np.zeros((3,len(group)),dtype=np.int64)
            a=np.zeros((3,len(group),u),dtype=np.int64)
            y=np.zeros((3,4,u),dtype=np.int64)
            for key,trial,t,ordinal,x,label in order:
                own=group.index(key)
                a[t,own,x]+=4 if label>=2 else -1
                y[t,label,x]+=1
                size[t,own]+=1
            require(size.min()>0)
            sample.append((mode,intent,sources,a,size,y))
        require(not tape.read(1))
    require(coupled.hexdigest()==json.loads(PAIRED.read_bytes())["paired"])
    return sample,tests


def aggregate(keys,v,y):
    width=int(keys.max()+1)
    merged=np.zeros((width,v.shape[0]),dtype=np.int64)
    labels=np.zeros((width,4),dtype=np.int64)
    np.add.at(merged,keys,v.T)
    np.add.at(labels,keys,y.T)
    live=labels.sum(axis=1)>0
    return merged[live].T,labels[live].T
