"""Retroactive sensitivity on old simulation blocks. Keep controller reports separate from payoffs."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import bounds as b
from ..student_teacher_ambiguous import replay as src

t,d,check,np,r=src.t,src.d,b.check,src.np,src.r
HERE,N=b.HERE,b.N
FILES=("PLAN.md","bounds.py","replay.py","test_replay.py","../student_teacher_ambiguous/replay.py",
       "../student_teacher_ambiguous/results.json","../student_teacher_ambiguous/selection.json",
       "../student_teacher_ambiguous/device.cc","../student_teacher_ambiguous/device.py",
       "../student_teacher_duo/receiver.py","../student_teacher_alphabet/selection.json")
MAJOR=("hidden","one")
OTHER=("independent","sizes")
LENGTHS=(1,2,4,8,16,32,64)
CUT=(8,16,32,48)


def identity():
    return {entry:sha256((HERE/entry).read_bytes()).hexdigest() for entry in FILES}


def blocks(ids,length):
    check(length in LENGTHS and len(ids)%N==0)
    return np.repeat(ids[::length],length)


def combine(first,second,cut):
    check(cut in CUT and len(first)>=16*N and len(second)>=16*N)
    return np.where(np.arange(16*N)%N<cut,first[:16*N],second[:16*N])


def codes(model,cfg,peers,tags,ids):
    source=peers[ids]
    signal=tags[ids]
    needs,act=d.apply(model,cfg,source,signal,np.ones_like(signal))
    keys=[r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in signal]
    nominal=d.reference(model,cfg,keys)
    check((needs==nominal[:,None]).all() and (act==np.where(needs==2,2,0)).all())
    return nominal


def read_scores(choices,seed,cut):
    archive=json.loads((r.prior.archive.HERE/"selection.json").read_bytes())
    check(archive["files"]==r.prior.archive.identity() and sha256(choices).hexdigest()==archive["choices"])
    data=np.frombuffer(choices,dtype="<u2").reshape(-1,48,4,2)[cut:,:,2:,:].astype(np.int64)
    check(len(data)==6656)
    gains=r.e.gain_table()
    matrix=np.empty_like(data[:,:,0,0])
    index={}
    for name,key,left,right,offset in r.prior.archive.t.slices():
        if name=="train":
            continue
        ids=np.arange(offset-cut,offset+right-left-cut)
        hidden=gains[np.stack([r.g.profiles(seed,key,j) for j in range(left,right)])]
        active=r.e.evaluate(hidden,data[ids,:,0,0])[0]
        alone=r.e.evaluate(hidden,data[ids,:,1,0])[0]
        matrix[ids]=active-alone
        index[name]=ids
    check(np.array_equal(np.sort(np.concatenate(list(index.values()))),np.arange(len(matrix))))
    return matrix,index


def summarize(score,mask):
    use=mask==2
    value=score*use[:,None]
    periods=value.reshape(-1,N*48).sum(axis=1)
    opening=use.reshape(-1,N).any(axis=1)
    check(len(value)==len(use))
    return dict(mean=r.e.average(value),alone_full=r.e.average(score),opened=int(opening.sum()),
                up=int((value>0).sum()),down=int((value<0).sum()),same=int((value==0).sum()),
                periods_positive=int((periods>0).sum()),periods_negative=int((periods<0).sum()))


def reuse(data,indices,apply,expected):
    result={}
    stored={}
    for name,ids in indices.items():
        base=apply(ids)
        check(len(base)==len(ids))
        stored[name]=base
        levels={}
        for ell in LENGTHS:
            shared=blocks(ids,ell)
            path=apply(shared)
            record={"all":summarize(data[shared],path),
                    "reports":summarize(data[ids],path),"scores":summarize(data[shared],base),
                    "usage":src.usage(path)}
            if ell==1:
                prior=expected["results"][name]["pairs"][src.MAIN+"__local"]
                check(record["all"]==record["reports"]==record["scores"])
                check(record["all"]["mean"]==prior["delta"])
                check(record["usage"]==expected["results"][name]["usage"][src.MAIN])
            levels[ell]=record
        result[name]=levels
    return result,stored


def section(mask,score,start,end):
    segment=mask.reshape(-1,N)[:,start:end]
    values=score.reshape(-1,N,48)[:,start:end,:]
    enter=segment==2
    exits=(mask.reshape(-1,N)[:,:-1]==2)&(mask.reshape(-1,N)[:,1:]==0)
    local=values*enter[:,:,None]
    return dict(boards=segment.size,mean=r.e.average(local),full=r.e.average(values),
                engaged=int(enter.any(axis=1).sum()),active=int(enter.sum()),prior_first=int(enter[:,0].sum()),
                exits=int(exits[:,start:min(end,N-1)].sum()),
                probes=int(((segment==1)|(segment==3)|(segment==4)).sum()),
                sent=int((segment>0).sum()),wire=145*int((segment>0).sum()))


def change(data,indices,apply,stored):
    records={}
    for front in MAJOR:
        for other in OTHER:
            for first,second in ((front,other),(other,front)):
                group={}
                for cut in CUT:
                    ids=combine(indices[first],indices[second],cut)
                    path=apply(ids)
                    score=data[ids]
                    prev=stored[first][:16*N].reshape(-1,N)
                    actual=path.reshape(-1,N)
                    # The first post-change action is already committed before its observation.
                    check(np.array_equal(prev[:,:cut+1],actual[:,:cut+1]))
                    move=section(path,score,cut,N)
                    fresh=section(stored[second][:16*N],data[indices[second][:16*N]],cut,N)
                    together=src.usage(path)
                    early=section(path,score,0,cut)
                    check(early["wire"]+move["wire"]==together["wire"])
                    baseline=stored[second][:16*N].reshape(-1,N)[:,cut:]
                    group[cut]=dict(before=early,after=move,stable_suffix=fresh,
                                    alternative_active=int(((actual[:,cut:]==2)!=(baseline==2)).sum()),
                                    periods=16,usage=together,full=summarize(score,path))
                records[first+"_to_"+second]=group
    return records


def run(base,body,raw,choices):
    files=identity()
    selected=b.read("ambiguous","selection")
    history=b.read("ambiguous","results")
    check(history["files"]==src.identity() and src.MAIN==b.MAIN)
    opts=src.variants(selected)[src.MAIN]
    check(t.metadata(body+opts)==history["packet"])
    peers,tags,seed,_=r.group.visible(raw)
    cut=r.prior.archive.t.a.TRAIN
    scores,index=read_scores(choices,seed,cut)
    with d.compiled() as (kernel,meta):
        models,_,_=r.bind(kernel,base,body,json.loads((r.HERE/"selection.json").read_bytes()))
        predict=lambda ids:codes(models["duo"],opts,peers[cut:],tags[cut:],ids)
        repeat,stored=reuse(scores,index,predict,history)
        drift=change(scores,index,predict,stored)
    check(files==identity())
    return dict(files=files,compiler=meta,main=src.MAIN,repeat=repeat,change=drift)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:5])),sort_keys=True,indent=2))
