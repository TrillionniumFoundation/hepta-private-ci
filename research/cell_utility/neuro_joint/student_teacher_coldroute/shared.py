"""Summarize the current order's family rewards and the old capped observable packet."""
from hashlib import sha256
from time import perf_counter_ns,process_time_ns
from pathlib import Path
import json
import sys
import numpy as np
from .routes import CASES,HERE,valid,encode
from .commit import pins,elapsed
from .family import extra_pins
from .family_limits import MODES,realized,identifiers,N,COUNT,TOTAL
from .family_report import tables,baselines
from .judge import restore
from .native import executable,native
from .orders import seed_for,draws,FRESH
from .bridge import prepare
from .shared_solver import opt

M=12*N
LEVELS=MODES[:3]


def decide(series,mode,limit):
    totals=[0,0,0]
    for i,block in enumerate(series):
        if min(totals)>=24:
            return {"short":i<=limit,"long":i>limit,"count":sum(totals)>limit}[mode]
        for _,lane,_,_ in block:
            totals[lane]+=1
    raise ValueError("not ready")


def measure(order,table):
    source=prepare(order)
    gain,bad=realized(order,table)
    valid(np.max(np.abs(gain))<32768)
    keys=list(identifiers(source))
    valids=keys[0][-1]
    valid(not bad[:,:,~valids].any() and not gain[:,:,~valids].any())
    valid(all(max(t[1].flat)<256 for t in keys))
    return (gain.astype("<i2"),bad,np.stack([x[1].astype("u1") for x in keys[:3]]),
            np.stack([np.repeat(x[2],12) for x in keys[:3]]),table["fees"].astype("<i8"))


def bundle(items):
    gain,bad,keys,widths,fees=map(np.stack,zip(*items))
    valid(np.all(widths==widths[0]))
    return gain,bad,keys,widths[0],fees


def shared(gain,bad,code):
    n,q,k,m=gain.shape
    # One ordinal within each source-specific quota is enough for exact grouping.
    size=int(code.max())+1
    base=np.arange(q*k,dtype=np.int64).reshape(q,k,1)*size
    seen=np.zeros(size*q*k,dtype=bool)
    conflict=np.zeros_like(seen)
    local=np.zeros((n,q*k),dtype=np.int64)
    for j in range(n):
        index=base+code[j,:,None,:]
        blocked=np.zeros_like(seen)
        blocked[index[bad[j]]]=True
        seen|=blocked
        keep=~blocked[index]
        reward=gain[j]*keep
        valid(reward.min()>=0)
        local[j]=reward.sum(axis=2).reshape(-1)
        conflict[index[reward>0]]=True
    retained=np.zeros_like(local)
    for j in range(n):
        index=base+code[j,:,None,:]
        result=gain[j]*~seen[index]
        valid(np.all(result>=0))
        retained[j]=result.sum(axis=2).reshape(-1)
    valid(np.all(local>=retained))
    count=(seen&conflict).reshape(q*k,size).sum(axis=1)
    valid(np.array_equal(count>0,(local>retained).any(axis=0)))
    return retained,local,count


def produce(replay,branches,meta,bench):
    gained,bad,codes,widths,fees=replay
    n=len(branches)
    _,full,col,rate,scale,*_=meta
    values=np.repeat(fees[:,:,1],12,axis=1) if col==2 else np.repeat(
           fees[:,:,10:16],2,axis=2).reshape(n,M)
    unit=rate if col==7 else 0
    source=np.repeat(COUNT,12)
    budget=np.repeat(TOTAL,12)
    grids={}
    conflicts={}
    for partition,parts in (("static",[np.arange(n)]),
                            ("switched",[np.flatnonzero(branches),np.flatnonzero(~branches)])):
        valid(all(len(indices)>0 for indices in parts))
        for level,mode in enumerate(LEVELS):
            measurements=[shared(gained[i],bad[i],codes[i,level]) for i in parts]
            for scope,allowed in (("bound",np.arange(M)%12<12),("basic",np.arange(M)%12<4)):
                for spec,source_mask in (("single",source==1),("double",source==2),
                                         ("fewer",source<=2),("triple",source==3)):
                    mask=allowed&source_mask&((budget==12) if full else True)
                    key="/".join((partition,mode,scope,spec))
                    conflicts[key]=[]
                    for indices,(retained,local,counts) in zip(parts,measurements,strict=True):
                        conflicts[key].append(dict(
                            orders=len(indices),heads=int(mask.sum()),
                            blocked_heads=int((counts[mask]>0).sum()),
                            conflict_keys=int(counts[mask].sum()),
                            lost=int((local[:,mask]-retained[:,mask]).sum())))
                    for metric,target in zip(("frozen","expanded"),bench,strict=True):
                        stages=[(retained*scale-rate*values[i],target[i])
                                for i,(retained,_,_) in zip(parts,measurements,strict=True)]
                        for paid in (False,True):
                            val=opt(stages,mask,widths[level],unit,paid)
                            ex=key+"/"+metric
                            record=ex+("/paid" if paid else "/free")
                            grids[record]=val
                            if paid:
                                relaxed=grids[ex+"/free"]
                                valid(val["best"][0]<=relaxed["best"][0])
                                valid(val["most"][1]<=relaxed["most"][1])
                                valid(not val["passes"] or relaxed["passes"])
    return dict(bounds=grids,conflicts=conflicts)


def run(repo,out):
    files=("fresh_actions.json","family_actions.json","family_scores.json","family_limits.json")
    material={f:(HERE/f).read_bytes() for f in files}
    digests={name:sha256(v).hexdigest() for name,v in material.items()}
    prior,lock,new,proof=(json.loads(material[f]) for f in files)
    valid(lock["parent"]==digests[files[0]] and lock["scripts"]==extra_pins())
    valid(new["actions"]==digests[files[1]] and proof["sources"][files[2]]==digests[files[2]])
    seed=seed_for("fresh")
    valid(prior["programs"]==pins() and prior["seed"]==sha256(seed).hexdigest())
    bench={case:baselines(y)[:2] for case,y in tables()}
    binary=out/"shared_runner"
    executable(binary)
    all_rows={}
    for topic,groups in sorted(restore(repo).items()):
        n,rows=prior["cases"][topic]
        valid(n==len(groups) and len(rows)==FRESH)
        selected={name:v for name,v in CASES.items() if v[0]==topic}
        (gate,)={(m[5],m[6]) for m in selected.values()}
        bits=[]
        data=[]
        for (key,retry),earlier in zip(draws(n,topic,"fresh",seed),rows,strict=True):
            valid(earlier[:2]==[sha256(bytes(key)).hexdigest(),retry])
            blocks=[groups[i] for i in key]
            digest,table=native(binary,blocks)
            valid(digest==earlier[2])
            bits.append(decide(blocks,*gate))
            data.append(measure(blocks,table))
        replay=bundle(data)
        del data
        for case,meta in selected.items():
            all_rows[case]=produce(replay,np.array(bits,dtype=bool),meta,bench[case])
            print(case,sum(bits),flush=True)
        del replay
    return dict(digests=digests,work=all_rows)


if __name__=="__main__":
    start,cpu=perf_counter_ns(),process_time_ns()
    folder=Path(sys.argv[2])
    result=run(Path(sys.argv[1]),folder)
    with (folder/"shared.json").open("xb") as f:
        f.write(encode(result))
    with (folder/"shared_runtime.json").open("xb") as f:
        f.write(encode(elapsed(start,cpu)))
