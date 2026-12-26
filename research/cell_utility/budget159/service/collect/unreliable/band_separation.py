"""Check every actually used arrival key against the future panel on both routes."""
from hashlib import sha256
from concurrent.futures import ProcessPoolExecutor
from itertools import islice
from multiprocessing import get_context
from pathlib import Path
import sys
import json
from .band_live import stream,frozen,seed_at,HERE,GROUPS,read,check,key,OWNERS
from .band_panel import PANEL,worlds

MODES=("band","narrow")


def load(src,model):
    global space,hold,seed,data
    impl,_,_,_=frozen(src,model,False)
    space=impl.w
    seed=seed_at(HERE/"band_seed.txt")
    future=seed_at(HERE/"band_future.txt")
    keys=[key(x) for x in worlds(space,future,"band/future",PANEL)]
    hold=set(keys)
    check(len(hold)==PANEL and seed!=future)
    data=[]
    for mode in MODES:
        record=read(HERE,mode+"_future.json")
        h=read(HERE,mode+"_history.json")
        check(h["seed"]==seed and record["seed"]==future)
        check(sha256("".join(keys).encode()).hexdigest()==record["panel"])
        data.append(h)


def inspect(task):
    g,j=task
    bank,i=divmod(j,10)
    private=sha256(bytes.fromhex(seed)+bytes([bank])).hexdigest()
    sizes=[h[g]["members"][j]["tasks"] for h in data]
    wanted=[h[g]["digests"][j][0] for h in data]
    out=[]
    hits=0
    digest=sha256()
    channel=stream(space,private,g+"/producer/"+str(i))
    for n,pub in enumerate(islice(channel,max(sizes)),1):
        v=key(pub)
        hits+=v in hold
        digest.update(bytes.fromhex(v))
        for pos,length in enumerate(sizes):
            if length==n:
                check(wanted[pos]==digest.hexdigest())
                out.append((pos,hits))
    check(len(out)==2)
    return [*sizes,min(sizes),max(sizes),*(h for i,h in sorted(out))]


def run(src,model,jobs):
    with ProcessPoolExecutor(jobs,mp_context=get_context("spawn"),
                             initializer=load,initargs=(src,model)) as pool:
        result={}
        for g in GROUPS:
            rows=list(pool.map(inspect,[(g,j) for j in range(OWNERS)]))
            result[g]=dict(zip(("band","narrow","shared","union","band_hits","narrow_hits"),
                               map(sum,zip(*rows,strict=True)),strict=True))
    return dict(groups=result,prefixes=2*len(GROUPS)*OWNERS,cases=PANEL)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3])),
                     sort_keys=True,indent=2))
