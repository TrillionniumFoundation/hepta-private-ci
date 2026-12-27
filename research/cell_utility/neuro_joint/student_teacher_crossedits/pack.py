"""Replay archived visible states only. The native input contains no target action labels."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from struct import Struct,pack
import sys
from types import SimpleNamespace

from prefix import encoded,root
from ..student_teacher_crosscoalition import actions as original

h,check,fit = original.h,original.check,original.fit
HERE = Path(__file__).parent
TAG = b"HED1"
PANEL = Struct("<IIH")


def identities(shards,expected):
    ledgers,origin = [],sha256()
    for group,ids in fit.orders(True):
        if group!="ART/three":
            continue
        raw = [shards[k] for k in ids]
        wires = [[(keys,y==2) for keys,y in fit.decode(packet)] for packet in raw]
        ledgers.append((ids,wires))
        origin.update(encoded([ids,[sha256(x).hexdigest() for x in raw]]))
    check(len(ledgers)==468 and origin.hexdigest()==expected["source"])
    return ledgers


def projection(cases,mode,data,verified,lookup):
    # Neither official task actions nor score labels enter the encoder.
    visits = []
    cache = {}
    for t,name in enumerate(fit.task.src.TEACHERS):
        digest = sha256()
        counts = Counter()
        steps = 0
        for key in sorted(cases):
            for trial,log in sorted(data[name][key].items()):
                ordinal = 0
                def observe(state,prefix):
                    nonlocal ordinal,steps
                    if prefix not in cache:
                        ids = fit.fit.old.identifiers(SimpleNamespace(history=state,roles=prefix))
                        predictions = tuple(original.predict(ids,table) for table in lookup)
                        cache[prefix] = (len(cache),ids,predictions[0],root(predictions))
                    idx,x,chosen,stamp = cache[prefix]
                    check(state==x[0])
                    digest.update(encoded([steps,state,prefix.hex(),stamp]))
                    visits.append((key,trial,t,ordinal,idx))
                    ordinal += 1
                    steps += 1
                    return None
                visible = fit.task.adapt(log,mode=="service_lookup",counts)
                fit.task.src.stream(visible,"lookup",observe,counts)
        check(verified[name]["seal"]==digest.hexdigest() and steps==verified[name]["count"])
    linear = sorted(visits)
    alternate = sorted(visits,key=lambda entry:(entry[3],*entry[:3]))
    def packer(order):
        prior = Counter()
        switches = 0
        old = None
        for key,trial,t,j,idx in order:
            stream = key,trial,t
            check(prior[stream]==j)
            prior[stream]+=1
            switches += int(old is not None and old!=stream)
            old = stream
        ids = [item[-1] for item in order]
        return pack("<%dH"%len(ids),*ids),switches
    straight,count = packer(linear)
    switched,mixed = packer(alternate)
    return straight+switched,list(cache.values()),len(visits),[count,mixed]


def model(items,rank,states):
    dictionary = {}
    wires = {}
    for (panel,t,j),rows in zip(*items,strict=True):
        local = 0 if panel==0 else 2 if panel==14 else 1
        body = bytearray()
        for keys,is_target in rows:
            row = [dictionary.setdefault((idx,k),1+len(dictionary)) for idx,k in enumerate(keys)]
            body.extend(row+[int(not is_target)])
        check(len(body)==56 and local not in wires)
        wires[local] = body
    payload = bytearray([len(dictionary)])
    for j in range(3):
        payload.extend(wires[j])
    truth = bytearray()
    for _,keys,masks,_ in states:
        payload.extend(dictionary.get((idx,k),0) for idx,k in enumerate(keys))
        truth.append(sum(((m>>rank)&1)<<j for j,m in enumerate(masks)))
    check(len(dictionary)<=144)
    return bytes(payload+truth),len(dictionary)


def generate(repo,path):
    start = h.now()
    data = {}
    log = (original.HERE/"actions.json").read_bytes()
    receipt = json.loads(log)
    before = (original.HERE/"transfer.json").read_bytes()
    check(sha256(before).hexdigest()==receipt["transfer"])
    transfer = json.loads(before)
    _,_,split = fit.split.run(repo)
    old = fit.historical(repo)
    for t in fit.task.src.TEACHERS:
        archive,info = fit.task.src.read(repo,t)
        data[t] = archive
    timings = dict(read=h.elapsed(start))
    reports = []
    with path.open("xb") as out:
        out.write(TAG)
        for scope,(allowed,validation) in split.items():
            tick = h.now()
            local,registration = fit.lessons(repo,allowed)
            timings[scope] = dict(lessons=h.elapsed(tick))
            for mode,shards in local.items():
                tick = h.now()
                chosen = identities({**old,**shards},transfer["folds"][scope][mode])
                tables = original.compile_tables(chosen)
                claims = {t:labels[mode][scope] for t,labels in receipt["modes"].items()}
                queue,states,n,changes = projection(validation,mode,data,claims,tables)
                exposure = h.elapsed(tick)
                tick = h.now()
                out.write(PANEL.pack(n,len(states),len(chosen)))
                out.write(queue)
                counts = []
                for rank,items in enumerate(chosen):
                    payload,width = model(items,rank,states)
                    counts.append(width)
                    out.write(payload)
                reports.append(dict(scope=scope,mode=mode,states=len(states),opportunities=n,
                                    switches=changes,models=len(chosen),sum_width=sum(counts),
                                    smallest=min(counts),largest=max(counts)))
                timings[scope][mode] = dict(project=exposure,encode=h.elapsed(tick))
    check(sum(v["opportunities"] for v in reports)==20332)
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in
             ("PLAN.md","pack.py","test_pack.py")}
    return dict(records=reports,files=files,action=sha256(log).hexdigest(),
                bytes=path.stat().st_size,packet=sha256(path.read_bytes()).hexdigest()),dict(
                timings,total=h.elapsed(start))


if __name__=="__main__":
    check(len(sys.argv)==4)
    fit.fit.t.deliver(*generate(Path(sys.argv[2]),Path(sys.argv[3])))
