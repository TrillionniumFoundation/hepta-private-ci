"""Read two role planes and the frozen language/solver planes. Each request has fresh state."""
from collections import Counter
import hashlib,json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
sha=lambda raw:hashlib.sha256(raw).hexdigest()
Q=D.parent/"quantity_binding"
def check_sources():
    lock=(Q/"MODEL.sha256").read_bytes()
    if sha(lock)!="df8db476fc1f3c9844ab1bdb7d56dda753e30a54942f62aea0b9aaea2d3efca8":
        raise ValueError("previous model")
    for line in lock.decode().splitlines():
        pin,name=line.split()
        if sha((Q/name).read_bytes())!=pin:raise ValueError("changed dependency")
check_sources()
from role_logic import RoleBind,Bank,Read,LinearCell,from_layers,image

MODES=("primary","previous","direct","no_actor","no_storage","no_guard","zero","exchange","opposite")
def freeze(v):
    return (json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()

def assess(work,requests,key="10",mode="primary",extra=None,*,checkpoint=None,audit=None):
    if not __debug__:raise RuntimeError("checks required")
    if not isinstance(requests,list) or not all(type(s) is str for s in requests):
        raise ValueError("expected list of strings")
    if key not in ("05","10") or mode not in MODES:raise ValueError("mode")
    w=Path(work)
    matrix=image(w,key)
    f=Read(matrix,"primary",np.fromfile(w/"binding/relations.u8","u1"))
    bank=Bank(np.fromfile(w/"binding/roles.u8","u1") if extra is None else extra,mode)
    outputs=[]
    states=Counter()
    channels=Counter()
    proofs=hashlib.sha256()
    replays=0
    with LinearCell(w/"deps",*from_layers(matrix),checkpoint=checkpoint) as h:
        for s in requests:
            p=RoleBind(f,bank)
            out=p.answer(s,h)
            outputs.append(out)
            g=p.g
            states[p.status]+=1
            channels[p.channel]+=1
            replays+=p.replays
            proofs.update(freeze([p.channel,p.path,p.status,g.values,g.dims,g.facts,
                                  p.lookups,p.codes,p.audit_nodes]))
            if audit is not None:
                audit.append(dict(channel=p.channel,status=p.status,path=p.path,
                              reads=len(p.lookups),replays=p.replays))
        calls=h.stats()
        identity=h.identity
    return outputs,dict(tier=key,mode=mode,source=sha(matrix.tobytes()),
        lexical=f.old.fingerprint,relations=f.digest,roles=bank.profile,identity=identity,
        answer=sha(freeze(outputs)),bindings=proofs.hexdigest(),count=len(outputs),
        issued=sum(v is not None for v in outputs),states=dict(states),channels=dict(channels),
        role_addresses=sorted(bank.read),role_reads=sum(bank.read.values()),
        slot_replays=replays,calls=calls)

def predict_batch(work,requests,key="10",mode="primary",extra=None,*,checkpoint=None):
    return assess(work,requests,key,mode,extra,checkpoint=checkpoint)[0]

def run(work,raw,dest):
    requests=json.loads(raw)
    out=Path(dest)
    out.mkdir(exist_ok=False)
    summary=dict(source=sha(raw),runs={})
    for mode in MODES:
        values,info=assess(work,requests,"10",mode)
        name="10_"+mode
        (out/(name+".json")).write_bytes(freeze(values))
        summary["runs"][name]=info
    (out/"SEALED.json").write_bytes(freeze(summary))
    return summary

if __name__=="__main__":
    work,source,dest=map(Path,sys.argv[1:])
    run(work,source.read_bytes(),dest)
