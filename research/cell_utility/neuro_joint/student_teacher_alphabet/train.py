"""Replay final actions from delivered histograms. The current suffix is sampled after selection."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import transport as t

f,x,p,m,g,np,check,HERE=t.f,t.x,t.p,t.m,t.g,t.np,t.check,t.HERE
u,b,l,r=f.u,f.b,f.l,f.r
FILES=("transport.json","transport.py","fit.json","fit.py","train.py","evaluate.py","test_delay.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def consume(raw,chosen):
    record=json.loads((HERE/"transport.json").read_bytes())
    check(record["files"]==t.identity() and list(map(tuple,record["chosen"]))==chosen)
    check(x.digest(raw)==record["ranks"] and len(raw)==record["bytes"])
    data=np.frombuffer(raw,dtype="<u2").reshape(sum(g.PANEL.values()),m.P,3)
    for j in range(3):
        check(record["measured"][str(j+2)]["codes"]==x.digest(data[:,:,j].tobytes()))
    return data,record


def models(fn,chosen,fit):
    model=l.source()
    tables=[]
    times={}
    for j,cuts in enumerate(chosen):
        matrix,report,duration=l.compute(fn,model,cuts)
        if j==0:
            item=fit["binary"]
        else:
            key,=set(cuts)-set(chosen[j-1])
            item=fit["stages"][j-1]["candidates"][str(key)]
        check(item["model"]==report)
        tables.append(matrix)
        times[str(j+2)]=duration
    return tables,times


def panel(draw,law,seed,key,index,table,ranks,models):
    noted=x.source.timestamp()
    people=g.profiles(seed,key,index)
    actor=g.initial(seed,key,index)
    prefix,current=g.draw(draw,law,seed,key,index,people,actor,g.PREFIX)
    costs=dict(prefix=p.interval(noted))
    noted=x.source.timestamp()
    counts,plan,prices=f.features(prefix,table)
    costs["common"]=p.interval(noted)
    choices={}
    for shift in range(4):
        j=(shift+index)%4
        noted=x.source.timestamp()
        choices[j]=f.select(plan,models[j][ranks[:,j]] if j<3 else None)
        costs[str(j+2) if j<3 else "local"]=p.interval(noted)
    noted=x.source.timestamp()
    suffix,_=g.draw(draw,law,seed,key,index,people,current,g.CONTINUE)
    possible,_=b.decide(table.policy,prices,suffix[:,:-1])
    records=np.stack([f.records(possible,choices[j]) for j in range(4)],axis=1)
    costs["suffix"]=p.interval(noted)
    return counts,records,np.hstack((prefix,suffix)),costs


def references(records,old,control,fit):
    check(np.array_equal(records[:,:,0],control))
    check(np.array_equal(records[:,:,3,0],old[:,:,u.METHODS.index(u.SOLO)]))
    check(np.array_equal(records[:,:,3,1],old[:,:,len(u.METHODS)+u.MODES.index(u.SOLO)]))
    if fit is not None:
        check(x.digest(records[:t.a.TRAIN,:,0].tobytes())==fit["binary"]["choices"])
        for j,stage in enumerate(fit["stages"]):
            best=next(v for v in stage["candidates"].values() if v["model"]["cuts"]==stage["winner"])
            check(x.digest(records[:t.a.TRAIN,:,j+1].tobytes())==best["choices"])


def run(original,one,raw,target):
    start=x.source.timestamp()
    files=identity()
    chosen,fit,previous,exchange,seed=t.sources()
    data,network=consume(raw,chosen)
    projection,response,(earlier,_,_)=r.sources()
    law=g.tables(projection)
    times,groups={},{}
    pos=0
    whole,colors=sha256(),sha256()
    noted=x.source.timestamp()
    with g.library() as (draw,cc),g.a.library() as (fn,response_cc),b.c.library() as (dll,risk_cc),l.compiled() as (compute,cxx):
        check(cc==projection["compiler"] and response_cc==response["compiler"] and risk_cc==earlier["compiler"])
        check(cxx==fit["compiler"])
        times["build"]=p.interval(noted)
        forecasts,times["integration"]=models(compute,chosen,fit)
        table,metadata,times["prepare"]=b.prepare(dll,fn,earlier)
        check(metadata==response["profiles"])
        for key,n in g.PANEL.items():
            u.relative.cache_clear()
            prior=exchange["conditions"][key]
            old=f.bit.decode(original,n,prior)
            body=one.read(n*m.P*4)
            check(x.digest(body)==previous["conditions"][key]["choices"])
            control=np.frombuffer(body,dtype="<u2").reshape(n,m.P,2)
            records=np.empty((n,m.P,4,2),dtype="<u2")
            codes=sha256()
            clocks={}
            noted=x.source.timestamp()
            for j in range(n):
                counts,records[j],observed,costs=panel(draw,law,seed,key,j,table,data[pos+j],forecasts)
                colors.update(counts.tobytes())
                codes.update(observed.tobytes())
                for stage,clock in costs.items():
                    clocks.setdefault(stage,Counter()).update(clock)
            check(codes.hexdigest()==prior["observations"])
            references(records,old,control,fit if key==f.CATEGORY else None)
            payload=records.tobytes()
            target.write(payload)
            whole.update(payload)
            pos+=n
            times[key]=dict(total=p.interval(noted),phases=clocks)
            groups[key]=dict(choices=x.digest(payload),observations=codes.hexdigest(),panels=n)
            print(key,n,round(times[key]["total"]["wall"]/1e9,3),file=sys.stderr,flush=True)
    check(pos==len(data) and colors.hexdigest()==network["counts"] and original.read(1)==one.read(1)==b"")
    check(files==identity())
    times["all"]=p.interval(start)
    return dict(files=files,seed=fit["seed"],chosen=chosen,choices=whole.hexdigest(),conditions=groups),times


if __name__=="__main__":
    with Path(sys.argv[2]).open("rb") as old,Path(sys.argv[3]).open("rb") as one,Path(sys.argv[5]).open("xb") as out:
        report,timing=run(old,one,Path(sys.argv[4]).read_bytes(),out)
    with Path(sys.argv[1]).open("x") as clock:
        print(json.dumps(timing,indent=2,sort_keys=True),file=clock)
    print(json.dumps(report,indent=2,sort_keys=True))
