"""Replay the chosen equivariant edits, raw baselines, C logits and shared feature costs."""
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np

import slot_fit as s
import correction_score as cs
from correction_fit import text,task,reading,p
from slot_fresh import FRESH,ORDINARY,ENDS

HERE = Path(__file__).resolve().parent
PIN = "8adada1146bbf61f941f47fd01a79a3d3d276bd2b84440a2f1da222be487545e"


def fresh(site):
    out = []
    article = "an " if site in ("shop","clinic") else "a "
    for idx,fam in enumerate(FRESH):
        for flag in (0,1):
            for role,line in enumerate(fam):
                body = line.format(x="AB"[flag],y="BA"[flag])
                prompt = "Cancel "+article+text.DOMAINS[site]+". "+body+"\nPick:"
                out.append(text.Example(site,idx,flag,role^flag if role<2 else 2,prompt))
    old = set(t.text for name in text.PANELS for t in text.examples(name,text.ALL))
    s.check(len({e.text for e in out}-old)==72,"new prompts")
    return out


def verify(root):
    data = (HERE/"slot_lock.json").read_bytes()
    s.check(sha256(data).hexdigest()==PIN,"lock")
    lock = json.loads(data)
    e = s.h.Engine(root)
    s.check(lock["base"]==p.digest(e.w) and not lock["test"],"original")
    models = {}
    for tag in (False,True):
        a,z = s.train(e,tag)
        methods = lock["table"][str(int(tag))]["methods"]
        models[tag] = {}
        for name,block in methods.items():
            idx = block["chosen"]
            row = block["rows"][idx]
            patch,info = s.fit(e,a,z,name,idx)
            s.check(p.digest(e.w+e.materialize(patch))==row["matrix"] and
                    p.digest(patch.astype("<f4"))==row["proposal"],"edit drift")
            models[tag][name] = (patch,idx,row["selected"]["cut"],row["matrix"])
    return e,z,models


def packet(tmp,ids,patch):
    raw = bytearray(patch.astype("<f4").tobytes())
    raw.extend(struct.pack("<i",len(ids)))
    for line in ids:
        raw.extend(struct.pack("<%di"%(1+len(line)),len(line),*line))
    proc = subprocess.run(["./verify"],cwd=tmp,input=bytes(raw),capture_output=True,check=True,timeout=60)
    s.check(not proc.stderr,"native diagnostics")
    return np.frombuffer(proc.stdout,dtype="<f4").reshape(-1,512)


def panel(e,x,d,cut,tmp=None,patch=None):
    logits = x.batch.logits(d,e.u)
    raw,adopted = x.map(e,logits,cut)
    counts = np.zeros((3,4),dtype=np.int64)
    np.add.at(counts,(x.y,raw),1)
    use = np.zeros((3,3),dtype=np.int64)
    np.add.at(use,(x.y,adopted),1)
    item = dict(matrix=counts.tolist(),service=use.tolist(),
                correct=int((raw==x.y).sum()),legal=int((raw!=3).sum()),
                accepted=int((adopted<2).sum()),grade={
                str(r):task.show(x.y,adopted,r) for r in task.PHASES})
    if tmp is not None:
        out = packet(tmp,x.ids,patch)
        _,choice = x.map(e,out,cut)
        item["native"] = dict(maximum=float(np.max(abs(out-logits))),
            top=int((out.argmax(axis=1)!=logits.argmax(axis=1)).sum()),
            actions=int((adopted!=choice).sum()))
    return item


def old_text(e):
    data = [e.model.forward(e.token.encode(t)) for t in ENDS]
    end = p.Batch.raw(np.stack([x[-1] for x,_ in data]),
                      np.stack([y[-1] for _,y in data]),np.zeros(len(ENDS),int))
    return p.language(e.model,e.token,ORDINARY),end


def timing(e,models):
    def now():
        return time.perf_counter_ns(),time.process_time_ns()
    def elapsed(t):
        return time.perf_counter_ns()-t[0],time.process_time_ns()-t[1]
    raw = {str(int(tag)):dict(common=[],work={m:[] for m in specs}) for tag,specs in models.items()}
    for i in range(5):
        for tag in ([True,False] if i%2 else [False,True]):
            record = raw[str(int(tag))]
            t = now()
            a,z = s.train(e,tag)
            record["common"].append(elapsed(t))
            methods = list(s.MENU)
            shift = i%3
            for name in methods[shift:]+methods[:shift]:
                patch,idx,cut,stamp = models[tag][name]
                t = now()
                delta,_ = s.fit(e,a,z,name,idx)
                result = e.w+e.materialize(delta)
                record["work"][name].append(elapsed(t))
                s.check(p.digest(result)==stamp,"timing drift")
    for tag,row in raw.items():
        row["median"] = {name:[int(np.median([u[0] for u in seq])),
                                int(np.median([u[0]+v[0] for u,v in zip(seq,row["common"])]))]
                         for name,seq in row["work"].items()}
    return raw

def compare(e,z,models,root):
    air = fresh("air")
    fresh_old,end = old_text(e)
    raw_e,_,_,previous,_ = cs.restore(root)
    raw_data = raw_e.examples(air)
    baseline = {key:cs.panel(raw_e,raw_data,air,raw_e.materialize(patch),cut)
                for key,(patch,cut) in previous.items()}
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        temp = Path(tmp)
        cs.compile_worker(root,temp)
        for tag,cases in models.items():
            test = s.Inputs(e,air,tag)
            exposed = s.Inputs(e,text.examples("test",("air",)),tag)
            rows = {}
            for name,(patch,idx,cut,stamp) in cases.items():
                d = e.materialize(patch)
                keep = p.movement(z,e.u,d)
                general = p.movement(fresh_old,e.u,d)
                end0 = end.logits(np.zeros_like(d),e.u).argmax(1)
                end1 = end.logits(d,e.u).argmax(1)
                rows[name] = dict(idx=idx,cut=cut,matrix=stamp,protection=keep,
                     fresh_old=general,old_pass=s.h.loss(keep)==s.h.loss(general)==0,
                     ends=dict(n=len(end0),change=int(np.sum(end0!=end1)),
                         original=int(np.isin(end0,e.labels).sum()),new=int(np.isin(end1,e.labels).sum())),
                     exposed=panel(e,exposed,d,cut),fresh=panel(e,test,d,cut,temp,patch))
            out[str(int(tag))] = rows
    controls = dict(unknown=cs.quality(air,[2]*len(air)),first=cs.quality(air,[r.order for r in air]),
                    reference=cs.quality(air,[r.teacher for r in air]))
    return dict(labels=controls,previous=baseline,models=out,pin=PIN,production=False)


def gate(table,clock):
    primary,bp = (table["models"]["1"][name] for name in ("cone","bp"))
    arm,control = primary["fresh"],bp["fresh"]
    speed = clock["1"]["median"]
    price = F(arm["grade"]["18"]["net"])
    refs = table["labels"]
    return dict(preserve=primary["old_pass"],some=arm["accepted"]>0,
                net=price>max(F(refs[k]["18"]["net"]) for k in ("unknown","first")),
                compare=price>=F(control["grade"]["18"]["net"]),
                hits=arm["correct"]>=control["correct"],
                replay=arm["native"]["top"]==arm["native"]["actions"]==0,
                faster=all(x<y for x,y in zip(speed["cone"],speed["bp"])))


if __name__=="__main__":
    root,report,bench = map(Path,sys.argv[1:])
    e,z,models = verify(root)
    result = compare(e,z,models,root)
    report.write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
    clock = timing(e,models)
    bench.write_text(json.dumps(dict(times=clock,checks=gate(result,clock)),sort_keys=True,separators=(",",":"))+"\n")
