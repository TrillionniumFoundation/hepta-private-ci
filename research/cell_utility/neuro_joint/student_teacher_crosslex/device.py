"""Timed CPU paths on a fixed strided diagnostic subset. Exact rates use every public branch."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np

from . import bridge as b

t,e,g,check=b.t,b.e,b.g,b.check
HERE=b.HERE
DEVICE=("raw","known","restored_route","host_bit","local_bit","grammar")
STEP=(16,192)


def fixture():
    samples=[]
    for i,generate in enumerate((e.appointments,e.library)):
        for j,(case,_) in enumerate(generate()):
            if j%STEP[i]:
                continue
            canonical,changed=case.requests()
            view=e.src.Reader(case,changed)
            catalog=view.roster()
            details=tuple(view.detail(v) for v in range(3))
            _,canonical_row=e.view.projected(canonical,catalog,details)
            samples.append((changed,catalog,details,canonical_row))
    return samples


def bundle():
    proof=json.loads((HERE.parent/"student_teacher_crossfield"/"bounds.json").read_bytes())
    packet=json.loads((HERE.parent/"student_teacher_crossmix"/"models.json").read_bytes())["models"]["012"]
    head=np.array(packet["full"],dtype="<i4").tobytes()
    route=bytes(packet["route"])
    frozen=proof["deploy"]["host_optimal"]
    local=proof["deploy"]["stored_optimal"]
    check(frozen["field"]==local["field"]==108)
    terms=t.pack(t.KNOWN,range(4))
    short=t.pack(t.KNOWN,range(4),True)
    return dict(raw=b"",known=terms,restored_route=head+route+short,
        host_bit=head+b64decode(frozen["frame"]),local_bit=head+b64decode(local["frame"])+short,
        grammar=terms)


def decode(name,raw):
    if name=="raw":
        return None,None,{}
    if name=="known" or name=="grammar":
        return None,None,t.resolve(raw)
    heads=g.compiled(np.frombuffer(raw[:1360],"<i4").reshape(4,85).astype(np.int64))
    if name=="restored_route":
        return heads,list(raw[1360:1364]),t.resolve(raw[1364:])
    if name=="host_bit":
        return heads,g.unpack(raw[1360:],1,"safe"),{}
    check(name=="local_bit" and int.from_bytes(raw[1360:1362],"little")==108)
    return heads,g.unpack(raw[1362:1393],1,"safe"),t.resolve(raw[1393:])


def observe(text):
    words=set(text.split())
    return int(bool(words&{"all","both"}) and "return" not in words and "or" not in words)


def process(name,samples,bits,head,table,lex):
    answers=bytearray()
    for j,(surface,roster,seen,_) in enumerate(samples):
        text=t.translate(surface,lex) if lex else surface
        if name=="grammar":
            selected=e.view.grammar(text,roster,seen)
        elif name in ("raw","known","restored_route"):
            state,x=e.view.projected(text,roster,seen)
            if name=="restored_route":
                selected=int((x@head[table[g.signature(x)]]).argmax())
            else:
                selected=e.view.simple(state)
        else:
            state,x=e.view.projected(surface,roster,seen)
            bit=bits[j] if name=="host_bit" else observe(text)
            baseline=e.view.simple(state)
            votes=(x@head.T).argmax(axis=0)
            address=1024*bit+256*g.signature(x)+sum((int(v)==baseline)<<i for i,v in enumerate(votes))
            branch=table.get(address.to_bytes(2,"big"),0)
            selected=int(votes[branch-1]) if branch else baseline
        answers.append(selected)
    return bytes(answers)


def now():
    return process_time_ns(),perf_counter_ns()


def diff(old):
    return [n-v for n,v in zip(now(),old,strict=True)]


def run():
    initial=now()
    samples=fixture()
    frames=bundle()
    dictionary=t.resolve(frames["known"])
    start=now()
    bits=bytes(observe(t.translate(input_row[0],dictionary)) for input_row in samples)
    sending=diff(start)
    direct,route,_=decode("restored_route",frames["restored_route"])
    wanted=bytes(g.attribute(row[-1]) for row in samples)
    routed=bytes(int((row[-1]@direct[route[g.signature(row[-1])]]).argmax()) for row in samples)
    outcomes={}
    stats={name:dict(prepare=[],predict=[]) for name in DEVICE}
    for trial in range(6):
        for name in DEVICE[::(-1 if trial%2 else 1)]:
            tick=now()
            model=decode(name,frames[name])
            stats[name]["prepare"].append(diff(tick))
            tick=now()
            actual=process(name,samples,bits,*model)
            stats[name]["predict"].append(diff(tick))
            check(actual==outcomes.setdefault(name,actual))
    check(outcomes["known"]==wanted and outcomes["restored_route"]==routed)
    for group in stats.values():
        group["median_cpu_wall_ns"]={k:[median(col) for col in zip(*group[k],strict=True)]
                                     for k in ("prepare","predict")}
    stats["total"]=diff(initial)
    stats["host_feature_once"]=sending
    return dict(samples=len(samples),steps=STEP,changed_bytes={k:len(v) for k,v in frames.items()},
                decisions={k:sha256(v).hexdigest() for k,v in outcomes.items()},
                packed_host_bits=(len(samples)+7)//8,byte_aligned_bits=len(samples)),stats


if __name__=="__main__":
    check(len(sys.argv)==2)
    result,clock=run()
    with Path(sys.argv[1]).open("x") as dest:
        print(json.dumps(clock,sort_keys=True,indent=2),file=dest)
    print(json.dumps(result,sort_keys=True,indent=2))
