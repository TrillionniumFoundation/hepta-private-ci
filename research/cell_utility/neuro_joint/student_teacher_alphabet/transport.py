"""Read only public prefix counts. Run 48 processes for each alphabet and batch size."""
import json
from pathlib import Path
import sys

from . import fit as f,tree

a,g,m,p,HERE,x,np,check=f.a,f.g,f.m,f.p,f.HERE,f.x,f.np,f.check
FILES=("fit.json","fit.py","test_fit.py","tree.py","tree.cc","rank.hpp","transport.py","test_tree.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def sources():
    fit=json.loads((HERE/"fit.json").read_bytes())
    check(fit["files"]==f.identity() and fit["train"]==a.TRAIN)
    previous,original,seed=f.sources()
    check(fit["seed"]==previous["seed"] and len(fit["chosen"])==3)
    chosen=list(map(tuple,fit["chosen"]))
    check(chosen[0]==a.START)
    for j,record in enumerate(fit["stages"]):
        rows={int(k):v for k,v in record["candidates"].items()}
        check(set(rows)==set(a.CHOICES)-set(chosen[j]))
        check(tuple(record["winner"])==chosen[j+1]==f.cutoff(chosen[j],rows))
    return chosen,fit,previous,original,seed


def slices():
    offset=0
    for category,n in g.PANEL.items():
        check(n%128==0 and a.TRAIN%128==0)
        if category==g.t.HIDDEN:
            yield "train",category,0,a.TRAIN,offset
            yield category,category,a.TRAIN,n,offset+a.TRAIN
        else:
            yield category,category,0,n,offset
        offset+=n


def observations(draw,law,seed,reference):
    data=[]
    for key,n in g.PANEL.items():
        counts=[]
        for j in range(n):
            people=g.profiles(seed,key,j)
            actor=g.initial(seed,key,j)
            prefix,_=g.draw(draw,law,seed,key,j,people,actor,g.PREFIX)
            counts.append((prefix==4).sum(axis=1))
        counts=np.asarray(counts,dtype=np.uint8)
        check(x.digest((counts>=6).astype(np.uint8).tobytes())==reference["conditions"][key]["all_bits"])
        data.append(counts)
    return np.concatenate(data,axis=0)


def run(stream):
    start=x.source.timestamp()
    files=identity()
    chosen,_,reference,_,seed=sources()
    projection,*_=f.r.sources()
    law=g.tables(projection)
    timing,measure={},{}
    noted=x.source.timestamp()
    with g.library() as (draw,cc),tree.compiled() as (exe,cxx):
        check(cc==projection["compiler"])
        timing["build"]=p.interval(noted)
        noted=x.source.timestamp()
        counts=observations(draw,law,seed,reference)
        timing["prefixes"]=p.interval(noted)
        decoded=[]
        for d,cuts in enumerate(chosen,2):
            noted=x.source.timestamp()
            data=f.letters(counts,cuts)
            duration=dict(encode=p.interval(noted),batches={})
            report=dict(tags=x.digest(data.tobytes()),batches={})
            for batch in tree.BATCHES:
                output,bill,cost=tree.exchange(exe,data,d,batch)
                report["batches"][batch]=bill
                duration["batches"][batch]=cost
                if batch==1:
                    reference_ids=output.copy()
                else:
                    check(np.array_equal(output,reference_ids))
                print(d,batch,round(cost["wall"]/1e9,3),file=sys.stderr,flush=True)
            decoded.append(reference_ids)
            report["codes"]=x.digest(reference_ids.astype("<u2").tobytes())
            measure[d]=report
            timing[str(d)]=duration
    data=np.stack(decoded,axis=-1).astype("<u2")
    payload=data.tobytes()
    stream.write(payload)
    check(files==identity() and data.shape==(sum(g.PANEL.values()),m.P,3))
    timing["all"]=p.interval(start)
    return dict(files=files,compiler=cxx,chosen=chosen,seed=reference["seed"],bytes=len(payload),
                ranks=x.digest(payload),counts=x.digest(counts.tobytes()),measured=measure),timing


if __name__=="__main__":
    with Path(sys.argv[2]).open("xb") as stream:
        result,times=run(stream)
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
