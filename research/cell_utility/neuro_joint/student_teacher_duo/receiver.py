"""Use only rank, own tag and the published policy at each receiver."""
from fractions import Fraction as Q
from hashlib import sha256
import json
import struct

from . import fit as f
from ..student_teacher_admit import replay as prior

c,t,d,check,HERE=f.c,f.t,f.d,f.check,f.HERE
m,e,np,g,group=prior.m,prior.e,prior.np,prior.g,prior.group
N=f.N
METHODS=("admit","duo")


def bind(kernel,base,body,selection):
    control=json.loads((f.old.HERE/"selection.json").read_bytes())
    check(selection["files"]==f.identity() and control["files"]==f.old.identity())
    k=t.g.lattice(128)[0]
    for receipt,packet in ((control,base),(selection,body)):
        check(type(packet) is bytes and t.metadata(packet)==receipt["packet"])
        check(kernel.validate(packet,len(packet),k)==0)
    split=2*t.a.N
    check(body[split:]==base[split:])
    keys=[v[0] for v in struct.iter_unpack("<h",body[:split])]
    original=[v[0] for v in struct.iter_unpack("<h",base[:split])]
    check(all(x==y or y==2*k for x,y in zip(original,keys,strict=True)))
    changed=[i for i,(x,y) in enumerate(zip(original,keys,strict=True)) if x!=y]
    if selection["start_fresh"]:
        item,=[row for row in selection["candidates"] if row["power"]==selection["selected"]]
        check(item["modified"]==len(changed)>0 and all(item["passed"].values()))
    else:
        check(not changed)
    check(selection["checked"]["risk"]*20<=t.GRID and selection["checked"]["conditional"]<=8*t.GRID)
    cfg=m.spec(N,m.MONITOR,f.WIDTH)
    update=struct.pack("<"+"H"*len(changed),*changed)
    restored=original.copy()
    for (index,) in struct.iter_unpack("<H",update):
        restored[index]=2*k
    check(f.pack(restored)+base[split:]==body)
    info=dict(table=t.metadata(body+cfg),diff=t.metadata(update),config=cfg.hex())
    items=dict(admit=prior.Adapter(kernel,base,k),duo=prior.Adapter(kernel,body,k))
    return items,cfg,info


def receive(adapters,cfg,ranks,tags):
    check(ranks.shape==tags.shape and len(ranks)%N==0 and tags.shape[1]==48)
    ids=[prior.archive.l.rank(np.bincount(v,minlength=4).tolist()) for v in tags]
    complete=np.ones_like(tags)
    selected={}
    costs={name:[] for name in METHODS}
    for name,adapter in adapters.items():
        demands,enabled=m.apply(adapter,cfg,ranks,tags,complete)
        expected=m.reference(adapter,cfg,ids)
        check((demands==expected[:,None]).all() and (enabled==np.where(demands==d.USE,d.USE,d.LOCAL)).all())
        selected[name]=expected
    for i in range(9):
        for name in (METHODS if i%2==0 else METHODS[::-1]):
            mark=t.start()
            order,enabled=m.apply(adapters[name],cfg,ranks,tags,complete)
            costs[name].append(t.elapsed(mark))
            check((order==selected[name][:,None]).all())
    return selected,costs


def dump(commands):
    names={name:sha256(commands[name].tobytes()).hexdigest() for name in METHODS}
    return np.stack([commands[name] for name in METHODS],axis=1).tobytes(),names


def scores(rows,margins,commands,limit):
    # Columns 0 and 1 hold the old four-category and local decisions, respectively.
    check(rows.shape==(*margins.shape,2,2))
    methods={}
    states={}
    paths={}
    for tag in ("four","local",*METHODS):
        if tag in commands:
            modes=commands[tag]
            data=np.where((modes==d.USE)[:,None,None],rows[:,:,0],rows[:,:,1])
            paths[tag]=prior.legacy.uses(modes,N)
        else:
            data=rows[:,:,int(tag=="local")]
        first,arm=data[:,:,0],data[:,:,1]
        score,detail=e.evaluate(margins,first)
        methods[tag]=detail
        states[tag]=(score,first,arm)
    paired={}
    for tag,target in (("duo","admit"),("duo","local"),("duo","four"),("admit","local"),("four","local")):
        detail=group.contrast(states[tag],states[target],limit)
        delta=states[tag][0]-states[target][0]
        grouped=delta.reshape(-1,N*48).sum(axis=1)
        detail.update(periods_up=int((grouped>0).sum()),periods_down=int((grouped<0).sum()),
                      periods_same=int((grouped==0).sum()))
        check(detail["delta"]==e.average(delta))
        paired[tag+"_"+target]=detail
    check(Q(paired["duo_local"]["delta"])-Q(paired["admit_local"]["delta"])==Q(paired["duo_admit"]["delta"]))
    return dict(stats=methods,usage=paths,pairs=paired),states["four"][0]-states["local"][0]
