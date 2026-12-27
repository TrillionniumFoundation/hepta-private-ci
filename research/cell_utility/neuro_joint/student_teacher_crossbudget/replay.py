"""Replay every positive total up to 24. An empty source never contributes a vote."""
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys
import numpy as np

from ..student_teacher_crossshare.model import (
    Block, LEVELS, FAMILIES, totals, require, SPLITS as FULL, serialize)
from ..student_teacher_crossshare.replay import (
    HERE as LEGACY, Source, PARTS, MODES, RANK, INTENTS, TEACHERS, hash_file, archive, live,
    families, clock)

HERE=Path(__file__).parent
BUDGETS=tuple((a,b,n-a-b) for n in range(1,25) for a in range(n+1) for b in range(n-a+1))
QUOTA=np.asarray(BUDGETS,dtype=np.intp).T.copy()
SIZE=3*2*len(BUDGETS)*2
WIDTH=SIZE//8
require(len(BUDGETS)==2924 and BUDGETS[-325:]==FULL and WIDTH*8==SIZE)


def charges(record,part):
    cents=np.asarray(record["charges"][part],dtype=np.int64)
    result=sum(np.take(cents[:,:,j],q,axis=2) for j,q in enumerate(QUOTA))
    result[0,:,:,1]+=record["blocks"]+1
    require(np.all(result[:,:,:,0]<=record["blocks"]*QUOTA.sum(axis=0)))
    return np.repeat(result.reshape(-1,6),2,axis=0)


def key(z):
    group,k=divmod(int(z),2)
    family,b=divmod(group,len(BUDGETS))
    arm,key=divmod(family,2)
    return FAMILIES[arm],LEVELS[key],BUDGETS[b],("pure","price")[k]


def name(i):
    family,s,q,gate=key(i)
    return "/".join((family,s,",".join(map(str,q)),gate))


def forecasts(client,point):
    if not client.open:
        return bytes(WIDTH),bytes(488)
    table=np.zeros((3,2,len(BUDGETS)),dtype=np.uint16)
    for j,look in enumerate(client.engines):
        for t,source in enumerate(look):
            table[:,j]+=np.take(source.step(point[j]),QUOTA[t],axis=1)
    count=table&31
    yes=table>>5
    bits=np.empty((*table.shape,2),dtype=bool)
    bits[:,:,:,0]=(yes>0)&(count==yes)
    bits[:,:,:,1]=5*yes>count
    return np.packbits(bits.reshape(-1),bitorder="little").tobytes(),serialize(bits[:,:,-325:])


def sequence(incoming,groups,mode,ref,old,store):
    states=[totals(),totals()]
    vault=Source()
    steps=0
    for family,uids in groups:
        clients=[Block(vault.store,vault.directory(family,scope),accum)
                 for scope,accum in zip(PARTS,states)]
        flag=bytes([int(clients[0].open)+2*int(clients[1].open)])
        require(old.read(1)==flag)
        store(flag)
        completed=[]
        for u in uids:
            for t,teacher in enumerate(TEACHERS):
                for _,conversation in sorted(incoming[teacher][u].items()):
                    pending=None
                    for kind,observed in live(conversation,mode):
                        if kind=="query":
                            require(pending is None)
                            pending=observed
                            steps+=1
                            for client in clients:
                                emit,prior=forecasts(client,observed)
                                require(old.read(488)==prior)
                                store(emit)
                        else:
                            require(kind=="outcome" and pending is not None)
                            completed.append((t,pending,observed))
                            pending=None
                    require(pending is None)
        vault.release(family,completed)
    require(ref["events"]==steps and ref["blocks"]==len(groups))
    for part,fees in zip(PARTS,states):
        require(fees.tolist()==ref["charges"][part])
        charges(ref,part)


def run(repo,prior,path):
    before=clock()
    old=json.loads((LEGACY/"actions.json").read_bytes())
    require(old["actions"]==hash_file(prior))
    for source,record in old["hashes"].items():
        require(hash_file(LEGACY.parent/source)==record)
    inventory,tapes=archive(repo)
    groups=families(inventory)
    digest=sha256()
    sizes=[]
    timings={}
    with prior.open("rb") as f,path.open("xb") as fd,gzip.GzipFile(
            filename="",fileobj=fd,mode="wb",compresslevel=1,mtime=0) as packed:
        def store(data):
            digest.update(data)
            packed.write(data)
            sizes.append(len(data))
        require(f.read(4)==b"CSH1")
        store(b"CBU1")
        for mode in MODES:
            for order in RANK:
                for scope in INTENTS:
                    tag=mode+"/"+order+"/"+scope
                    start=clock()
                    demand=groups[scope] if order=="forward" else groups[scope][::-1]
                    sequence(tapes,demand,mode,old["entries"][tag],f,store)
                    timings[tag]=[a-b for a,b in zip(clock(),start)]
        require(not f.read(1))
    require(sum(sizes)==4+4*(93+10166*2*WIDTH))
    proof=dict(records=sum(sizes),digest=digest.hexdigest(),bits=SIZE*10166*8,
               quota_count=len(BUDGETS),compared=old["size"],source=hash_file(LEGACY/"actions.json"),
               files={name:hash_file(HERE/name) for name in ("PLAN.md","replay.py","test_replay.py")})
    return proof,dict(compressed=path.stat().st_size,timing=timings,total=[a-b for a,b in zip(clock(),before)])


if __name__=="__main__":
    require(len(sys.argv)==5)
    output,elapsed=run(*map(Path,sys.argv[2:]))
    with Path(sys.argv[1]).open("x") as f:
        print(json.dumps(elapsed,sort_keys=True),file=f)
    print(json.dumps(output,sort_keys=True,indent=2))
