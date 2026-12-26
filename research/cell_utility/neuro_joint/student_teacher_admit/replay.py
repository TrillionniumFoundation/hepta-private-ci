"""Bind the action table to the checked device receiver. Run paired diagnostics only after selection."""
from dataclasses import dataclass
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from . import fit as f
from ..student_teacher_watch import replay as legacy
from ..student_teacher_decide import evaluate as group
from ..student_teacher_alphabet import train as archive

t,c,d,HERE,check=f.t,f.c,f.d,f.HERE,f.check
m,e,g,np=legacy.m,legacy.e,legacy.g,legacy.np
FILES=("selection.json","upper.json","fit.py","test_fit.py","replay.py","test_replay.py",
       "../student_teacher_watch/monitor.py","../student_teacher_watch/monitor.cc",
       "../student_teacher_watch/replay.py","../student_teacher_watch/results.json",
       "../student_teacher_watch/runtime.json","../student_teacher_pilot/price.json",
       "../student_teacher_confirm/results.json","../student_teacher_decide/evaluate.py",
       "../student_teacher_alphabet/selection.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


@dataclass(frozen=True)
class Adapter:
    dll:object
    packet:bytes
    k:int


def pin(kernel,base,body,receipt):
    old=m.v.Adapter(kernel,base)
    check(type(body) is bytes and t.metadata(body)==receipt["packet"] and receipt["files"]==f.identity())
    check(kernel.validate(body,len(body),old.k)==0)
    check(base[:2*t.a.N]==body[:2*t.a.N])
    check(sum(u!=v for u,v in zip(base,body,strict=True))==receipt["edits"])
    check(receipt["score"]["risk"]*20<=t.GRID and receipt["conditional"]<=f.u.B*t.GRID)
    return old,Adapter(kernel,body,old.k)


def release(base,body,cfg):
    raw=body[2*t.a.N:]
    prior=base[2*t.a.N:]
    changes=bytes(a^b for a,b in zip(prior,raw,strict=True))
    compressed=zlib.compress(changes,9)
    plain=zlib.decompress(compressed)
    restored=bytes(a^b for a,b in zip(plain,prior,strict=True))
    check(restored==raw)
    return dict(full=t.metadata(body+cfg),actions=t.metadata(raw),changes=t.metadata(changes),
                base=t.metadata(base))


def schedule(base,body,ranks,receipt,matched):
    mark=t.start()
    peers,tags,seed,_=group.visible(ranks)
    cut=archive.t.a.TRAIN
    peers,tags=peers[cut:],tags[cut:]
    keys=[archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags]
    complete=np.ones_like(tags)
    cost=dict(input=t.elapsed(mark))
    commands={}
    config=m.spec(f.N,m.MONITOR,receipt["threshold"])
    check(config.hex()==matched["settings"]["1_watch_8"]["config"])
    with m.compiled() as (kernel,meta):
        check(meta==matched["compiler"])
        old,new=pin(kernel,base,body,receipt)
        settings=dict(old=(old,config),proposal=(new,config),static=(old,m.spec(f.N,m.STATIC,0)))
        for method,(model,cfg) in settings.items():
            need,actual=m.apply(model,cfg,peers,tags,complete)
            expected=m.reference(model,cfg,keys)
            check((need==expected[:,None]).all() and (actual==np.where(need==d.USE,d.USE,d.LOCAL)).all())
            commands[method]=expected
        for method,key in (("old","1_watch_8"),("static","1_static")):
            check(matched["settings"][key]["demands"]==sha256(commands[method].tobytes()).hexdigest())
        costs={key:[] for key in settings}
        order=list(settings)
        for i in range(9):
            for key in (order if i%2==0 else order[::-1]):
                model,cfg=settings[key]
                stamp=t.start()
                need,actual=m.apply(model,cfg,peers,tags,complete)
                costs[key].append(t.elapsed(stamp))
                check((need==commands[key][:,None]).all())
        cost["cpu"]=costs
        complete[::f.N]=0
        _,actual=m.apply(new,config,peers,tags,complete)
        check((actual==d.LOCAL).all())
    return commands,seed,cost,release(base,body,config)


def switches(first,second):
    check(len(first)==len(second) and len(first)%f.N==0)
    opened=lambda modes:(modes.reshape(-1,f.N)==d.USE).any(axis=1)
    a,b=opened(first),opened(second)
    return dict(added=int((a&~b).sum()),dropped=int((~a&b).sum()),
                both=int((a&b).sum()),neither=int((~a&~b).sum()))


def score(commands,raw,seed,matched):
    history=json.loads((archive.HERE/"selection.json").read_bytes())
    check(history["files"]==archive.identity() and history["choices"]==sha256(raw).hexdigest())
    cut=archive.t.a.TRAIN
    data=np.frombuffer(raw,dtype="<u2").reshape(-1,48,4,2)[cut:]
    values=e.gain_table()
    limit=e.REMAINING*int(np.abs(values).max())
    reports={}
    for name,key,left,right,offset in archive.t.slices():
        if name=="train":
            continue
        rows=slice(offset-cut,offset-cut+right-left)
        plans=data[rows].astype(np.int64)
        margins=values[np.stack([g.profiles(seed,key,j) for j in range(left,right)])]
        base=[]
        for col in (2,3):
            active=plans[:,:,col,0]
            reward,_=e.evaluate(margins,active)
            base.append((reward,active,plans[:,:,col,1]))
        detail={}
        states={}
        for tag,actions in commands.items():
            mask=actions[rows]==d.USE
            states[tag]=tuple(np.where(mask[:,None],v,u) for v,u in zip(*base,strict=True))
            detail[tag]=dict(usage=legacy.uses(actions[rows],f.N),score=group.group(margins,plans,mask,base,limit))
        for tag,prior in (("old","1_watch_8"),("static","1_static")):
            for item in ("usage","score"):
                check(detail[tag][item]==matched["results"][name][prior][item])
        selected=detail["proposal"]
        comparisons={}
        for tag in ("old","static"):
            change=group.contrast(states["proposal"],states[tag],limit)
            check(Q(change["delta"])==Q(selected["score"]["versus_local"]["delta"])-
                  Q(detail[tag]["score"]["versus_local"]["delta"]))
            comparisons[tag]=dict(paired=change,wire_change=selected["usage"]["wire"]-detail[tag]["usage"]["wire"],
                                  epochs=switches(commands["proposal"][rows],commands[tag][rows]))
        reports[name]=dict(record=selected,contrast=comparisons)
    return reports


def run(base,body,ranks,raw):
    files=identity()
    receipt=json.loads((HERE/"selection.json").read_bytes())
    matched=json.loads((c.HERE/"results.json").read_bytes())
    check(matched["files"]==legacy.identity())
    commands,seed,clock,release_info=schedule(base,body,ranks,receipt,matched)
    mark=t.start()
    result=score(commands,raw,seed,matched)
    clock["score"]=t.elapsed(mark)
    fees=json.loads((HERE/"../student_teacher_pilot/price.json").read_bytes())
    proof=json.loads((HERE/"../student_teacher_confirm/results.json").read_bytes())
    check(Q(proof["primary"]["lower"])==Q(423817,10**9))
    windows=48*len(commands["proposal"])
    clock["prices"]={tag:legacy.price(receipt[key],clock["cpu"][tag],fees,windows)
                     for tag,key in (("proposal","score"),("old","control"))}
    check(files==identity())
    return dict(files=files,results=result,windows=windows,release=release_info,
                commands=sha256(commands["proposal"].tobytes()).hexdigest()),clock


if __name__=="__main__":
    result,timing=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(timing,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
