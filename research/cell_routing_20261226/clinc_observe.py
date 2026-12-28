"""Local CLINC150 sessions. Capture menu actions only. No test labels or texts sent."""
import asyncio
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter_ns
import numpy as np

from clinc_panel import CAL,IDENTITY,TRAIN,extract
from live_rounds import IMAGES,commit,read
from massive_capture import ACTION,ROUTE,SCALE,setup
from massive_data import META,ROOT,checked
from massive_online import observe
from massive_panel import body,digest,require

VERSION="clinc150-public-menus-528c.v1"
SIZE=4


def validate_record(raw,i,head,owners):
    require(type(raw) is dict and set(raw)=={"index","parent","events","duration"} and
            type(raw["index"]) is int and raw["index"]==i and raw["parent"]==head and
            type(raw["duration"]) is int and raw["duration"]>0 and
            type(raw["events"]) is list and len(raw["events"])==SIZE,"sequence")
    rows=[]
    for item in raw["events"]:
        require(type(item) is list and len(item)==3 and all(type(k) is int for k in item),
                "observed fields")
        r,s,a=item
        require(0<=a<150 and owners[a]==s,"menu")
        rows.append(r)
    require(sorted(rows)==list(range(i*SIZE,i*SIZE+SIZE)),"in-batch rows")
    return digest(raw)


def packets(folder,metadata,owners):
    head=digest(metadata)
    table=[]
    paths=sorted(folder.glob("event-*.json"))
    require(len(paths)<=TRAIN//SIZE,"too many batches")
    for i,f in enumerate(paths):
        require(f==folder/f"event-{i:04}.json" and f.is_file() and not f.is_symlink(),"gap")
        row=read(f)
        head=validate_record(row,i,head,owners)
        table.append([row["events"],row["duration"]])
    return head,table


def make_policy(model,device,services,options,groups,calibration):
    _,weights,tokens=setup(model)
    names=[services]+[[options[j] for j in group] for group in groups]
    calls=[0]*11
    def score(g,t):
        prefix=tokens(ROUTE if g==0 else ACTION,names[g],t)
        h=device.prefill(model.embeds(prefix))[-1].astype(float)
        z=weights[:len(names[g])]@h
        require(np.isfinite(z).all() and np.max(abs(z))<16000,"scores")
        calls[g]+=1
        return np.rint((z-z[0])*SCALE).astype(np.int64)
    require(len(calibration)==CAL and len(names)==11,"offset set")
    centers=[]
    for g in range(11):
        vals=np.stack([score(g,t) for t in calibration])
        centers.append(vals.sum(axis=0))
    require(calls==[CAL]*11,"offset calls")
    def policy(text,menu):
        g=0 if menu is None else groups.index(menu)+1
        norm=CAL*score(g,text)-centers[g]
        choice=int(norm.argmax())
        return choice if menu is None else menu[choice]
    return policy,calls,[v.tolist() for v in centers]


async def run(home,src,out,key):
    from desk_capture import load_bank
    from open_teacher import import_fixture
    require(key in ("s","q","m"),"teacher")
    panel,words,calibration=extract(src)
    groups=panel["menu"]
    owners=panel["owners"]
    words=words[:TRAIN]
    root=home/("m80" if key=="m" else key)
    image="biased.so" if key=="m" else "implementation/engine.so"
    lib=home/image
    require(sha256(lib.read_bytes()).hexdigest()==IMAGES[image],"device")
    out.mkdir(exist_ok=True)
    require(not (out/"observations.json").exists(),"already sealed")
    fixture=import_fixture()
    model,device,_,pin=load_bank(key,str(root))
    require(pin==checked(ROOT/f"massive_{key}.json",META[key])["source"],"same checkpoint")
    with device(str(lib),model.shape,model) as engine:
        started=perf_counter_ns()
        policy,calls,centers=make_policy(model,engine,panel["domains"],panel["actions"],
                                         groups,calibration)
        elapsed=perf_counter_ns()-started
        meta=dict(schema=VERSION,key=key,panel=IDENTITY,checkpoint=pin,engine=IMAGES[image],
                  offsets=centers,calibration_calls=CAL*11)
        manifest=out/"manifest.json"
        if not manifest.exists():
            commit(manifest,meta)
        require(meta==read(manifest),"calibration or inputs changed")
        head,previous=packets(out,meta,owners)
        print("calibrated",key,digest(meta),elapsed,"resume",len(previous),flush=True)
        async def batch(i):
            out_rows=[]
            async def one(index):
                service,action=await observe(fixture,groups,words[index],policy)
                out_rows.append([index,service,action])
            now=perf_counter_ns()
            await asyncio.gather(*(one(i*SIZE+j) for j in range(SIZE)))
            return dict(index=i,parent=head,events=out_rows,duration=perf_counter_ns()-now)
        for i in range(len(previous),TRAIN//SIZE):
            item=await batch(i)
            head=validate_record(item,i,head,owners)
            commit(out/f"event-{i:04}.json",item)
            if (i+1)%50==0:
                print(key,i+1,sum(calls),head,flush=True)
        n=TRAIN-len(previous)*SIZE
        require(calls[0]-CAL==n and sum(calls[1:])-10*CAL==n,"two forwards")
    final,rows=packets(out,meta,owners)
    require(final==head and len(rows)*SIZE==TRAIN,"cold replay")
    summary=dict(metadata=meta,rows=rows,head=head)
    packet=out/"observations.json"
    commit(packet,summary)
    require(read(packet)==summary,"readback")
    print("sealed",key,packet.stat().st_size,digest(summary),flush=True)


if __name__=="__main__":
    asyncio.run(run(*map(Path,sys.argv[1:4]),sys.argv[4]))
