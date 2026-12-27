"""Sidecar construction and round-trip from the previously authorized structural stream."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
from struct import pack,unpack
import sys
import numpy as np

from ..student_teacher_crossedits import pack as prior

HERE = Path(__file__).parent
META = HERE.parent/"student_teacher_crossedits"/"input.json"
TRAIN = prior.original.HERE/"transfer.json"
LOCK = prior.original.HERE/"actions.json"
h,fit,check = prior.h,prior.fit,prior.check


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def encode(mapping,full):
    check(0<len(mapping)<=24 and len(set(mapping.values()))==len(mapping))
    raw = bytearray([len(mapping)])
    for idx,value in sorted(mapping.items()):
        check(0<idx<=144 and 0<=value<1440)
        raw.extend(pack("<BH",idx,value) if full else pack("BB",idx,value//8))
    return bytes(raw)


def decode(raw,full):
    stride = 2+int(full)
    check(len(raw)>0 and 0<raw[0]<=24 and len(raw)==1+raw[0]*stride)
    mapping = {}
    for i in range(1,len(raw),stride):
        idx,value = unpack("<BH" if full else "BB",raw[i:i+stride])
        check(max(mapping,default=0)<idx<=144 and value<(1440 if full else 180))
        check(not full or value not in mapping.values())
        mapping[idx] = value
    return mapping


def association(chosen, raw):
    layout = {}
    for index,rows in zip(*chosen,strict=True):
        which = 0 if index[0]==0 else 2 if index[0]==14 else 1
        layout[which] = [keys[0] for keys,target in rows]
    mapping = {}
    for source in range(3):
        for j,state in enumerate(layout[source]):
            idx = raw[1+7*(source*8+j)]
            check(mapping.setdefault(idx,state)==state)
    return mapping


def generate(repo, packet, target):
    tick = h.now()
    meta = json.loads(META.read_bytes())
    check(meta["packet"]==digest(packet) and digest(LOCK)==meta["action"])
    receipt = json.loads(LOCK.read_bytes())
    check(receipt["transfer"]==digest(TRAIN))
    training = json.loads(TRAIN.read_bytes())
    _,_,folds = fit.split.run(repo)
    prior_bank = fit.historical(repo)
    logs = {s: fit.task.src.read(repo,s)[0] for s in fit.task.src.TEACHERS}
    records = []
    timers = dict(load=h.elapsed(tick))
    costs = Counter()
    with target.open("xb") as out, packet.open("rb") as source:
        out.write(b"MKR1")
        check(source.read(4)==b"HED1")
        for intent,(train,test) in folds.items():
            begin = h.now()
            learned,_ = fit.lessons(repo,train)
            timers[intent] = dict(fold=h.elapsed(begin))
            for mode,shards in learned.items():
                begin = h.now()
                models = prior.identities({**prior_bank,**shards},training["folds"][intent][mode])
                heads = prior.original.compile_tables(models)
                seals = {t:folds[mode][intent] for t,folds in receipt["modes"].items()}
                queue,states,n,_ = prior.projection(test,mode,logs,seals,heads)
                u = len(states)
                header = source.read(10)
                check(unpack("<IIH",header)==(n,u,468) and source.read(4*n)==queue)
                out.write(header)
                queries = np.asarray([x[1][0] for x in states],dtype="<u2")
                check(np.all(queries<1440) and all(x[0]==i for i,x in enumerate(states)))
                out.write(queries)
                timers[intent][mode] = dict(project=h.elapsed(begin))
                begin = h.now()
                meter = Counter()
                hist = Counter()
                for rank,chosen in enumerate(models):
                    raw,width = prior.model(chosen,rank,states)
                    check(raw==source.read(len(raw)))
                    start=h.now()
                    mapping = association(chosen,raw)
                    hist[len(mapping)]+=1
                    reverse = {v:k for k,v in mapping.items()}
                    check(len(mapping)==len(reverse))
                    # The same local state must project to the exact first-layer id.
                    seen = np.frombuffer(raw[169:169+6*u],np.uint8).reshape(u,6)[:,0]
                    index = np.zeros(1440,dtype=np.uint8)
                    for state,num in reverse.items():
                        index[state] = num
                    check(np.array_equal(index[queries],seen))
                    a,b = h.elapsed(start)
                    costs.update(associate_cpu=a,associate_wall=b)
                    for full,name in [(False,"coarse"),(True,"nearest")]:
                        start=h.now()
                        payload = encode(mapping,full)
                        out.write(payload)
                        restored = decode(payload,full)
                        check(restored=={k:v if full else v//8 for k,v in mapping.items()})
                        a,b = h.elapsed(start)
                        costs.update({name+"_cpu":a,name+"_wall":b})
                        meter[name]+=len(payload)
                timers[intent][mode]["compare_and_pack"] = h.elapsed(begin)
                records.append(dict(mode=mode,intent=intent,states=u,queries=len(queries)*2,
                                    opportunities=n,sizes=meter,widths=hist,deployments=len(models)))
        check(not source.read(1))
    supplied = sum(10+q["queries"]+sum(q["sizes"].values()) for q in records)
    check(target.stat().st_size==4+supplied)
    return dict(files={f:digest(HERE/f) for f in ("PLAN.md","mapping.py","test_mapping.py")},
                meta=digest(META), packet=digest(packet), archive=digest(target),
                records=records,bytes=4+supplied),dict(timers,total=h.elapsed(tick),parts=costs)


if __name__=="__main__":
    check(len(sys.argv)==5)
    fit.fit.t.deliver(*generate(*map(Path,sys.argv[2:])))
