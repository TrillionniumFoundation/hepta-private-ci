"""Immutable 1B layer readback. One raw JSON array, fresh state per request."""
from collections import Counter
from pathlib import Path
import json,hashlib,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
def sha(raw):return hashlib.sha256(raw).hexdigest()
def freeze(v):return (json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n").encode()

def sources():
    for directory,pin in (("quantity_binding","df8db476fc1f3c9844ab1bdb7d56dda753e30a54942f62aea0b9aaea2d3efca8"),
                          ("quantity_roles","b917e1889ed7938ea0ca6646fa8ee400a2d14310e1c763871c04ea6d12f9b1a5")):
        root=D.parent/directory
        lock=(root/"MODEL.sha256").read_bytes()
        if sha(lock)!=pin:raise ValueError("previous sources")
        for line in lock.decode().splitlines():
            h,name=line.split()
            if sha((root/name).read_bytes())!=h:raise ValueError("dependency")
sources()
from machine import Read,Bank,EntityBank,LinearCell,Ledger,image,from_layers

MODES=("primary","previous","direct","zero","nearest","no_reference","flat","no_transfer","reverse")
PIN="a6a7fa2e7330da5b6260d8f810d87a65949ac1ac2f93db53a21c8b81ab201cb0"

def planes(w,key,extra=None):
    if key not in ("10","05"):raise ValueError("tier")
    root=w/"binding"
    data=(root/"entities_image.u8").read_bytes()
    if sha(data)!=PIN:raise ValueError("combined image")
    m=np.frombuffer(data,"u1").reshape(38,2560,28)
    if not np.array_equal(m[:35],image(w,"10")[:35]):raise ValueError("base mismatch")
    for i,name in enumerate(("entities","roles","relations"),35):
        if m[i].tobytes()!=(root/(name+".u8")).read_bytes():raise ValueError("layer mismatch")
    return m if key=="10" else image(w,key),m[37].ravel(),m[36].ravel(),m[35].ravel() if extra is None else extra

def assess(work,requests,key="10",mode="primary",extra=None,*,checkpoint=None,audit=None):
    if not __debug__:raise RuntimeError("checks required")
    if not isinstance(requests,list) or not all(type(s) is str for s in requests):
        raise ValueError("expected list of strings")
    if mode not in MODES:raise ValueError("mode")
    w=Path(work)
    m,relation,role,entity=planes(w,key,extra)
    f=Read(m,"primary",relation)
    bank=Bank(role)
    ent=EntityBank(entity,mode)
    states=Counter()
    channels=Counter()
    widths=Counter()
    pending=Counter()
    outputs=[]
    proofs=hashlib.sha256()
    replays=0
    with LinearCell(w/"deps",*from_layers(m),checkpoint=checkpoint) as h:
        for s in requests:
            p=Ledger(f,bank,ent)
            v=p.answer(s,h)
            outputs.append(v)
            replays+=p.replays
            states[p.status]+=1
            channels[p.channel]+=1
            widths[str(len(p.slots))]+=1
            unresolved=sum(bool(slot.pending) for slot in p.slots.values())
            pending[str(unresolved)]+=1
            sig=sha(freeze([p.path,p.channel,p.status,p.g.values,p.g.dims,p.g.facts,p.lookups,
                            p.audit_nodes,p.codes,p.words,p.bindings]))
            proofs.update(sig.encode())
            if audit is not None:
                audit.append(dict(channel=p.channel,status=p.status,slots=len(p.slots),
                                  reads=len(p.words),pending=unresolved,signature=sig))
        calls=h.stats()
        identity=h.identity
    return outputs,dict(tier=key,mode=mode,source=sha(m.tobytes()),relations=f.digest,roles=bank.profile,
        entities=ent.digest,identity=identity,count=len(outputs),issued=sum(v is not None for v in outputs),
        answer=sha(freeze(outputs)),bindings=proofs.hexdigest(),states=dict(states),channels=dict(channels),
        slots=widths,pending=pending,slot_checks=replays,reads=sum(ent.seen.values()),
        addresses=sorted(ent.seen),calls=calls)

def predict_batch(work,requests,key="10",mode="primary",extra=None,*,checkpoint=None):
    return assess(work,requests,key,mode,extra,checkpoint=checkpoint)[0]

def run(work,raw,dest):
    out=Path(dest)
    out.mkdir(exist_ok=False)
    requests=json.loads(raw)
    summary=dict(source=sha(raw),runs={})
    for mode in MODES:
        outputs,details=assess(work,requests,"10",mode)
        key="10_"+mode
        (out/(key+".json")).write_bytes(freeze(outputs))
        summary["runs"][key]=details
    (out/"SEALED.json").write_bytes(freeze(summary))
    return summary
if __name__=="__main__":
    work,source,dest=map(Path,sys.argv[1:])
    run(work,source.read_bytes(),dest)
