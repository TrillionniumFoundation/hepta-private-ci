"""Re-evaluate the synthetic winner and original HGM1 on identical in-memory shards."""
from pathlib import Path
from time import perf_counter_ns
from hashlib import sha256
import json
import sys
import tempfile
import numpy as np
from threadpoolctl import threadpool_limits
from .native import get,init,hidden,read,frame,HERE,bp,pack,load,need,digest,ridge,infer
from .source import inputs

LOCK={
  "hgm_block.py":"08ce5484d349be989177d1c4fc2458e0a7090e522651eb845cf414d02ad0c6e4",
  "hgm_bench.py":"89d93ca45a08ded961caf45b7f9add18f783acd681f922bd0e803260bf1cf134",
  "hgm_block.json":"392a4643ad2db0516921126856a80d4ffadeea6362e427dbac905101de3a900e",
  "hgm_block_cost.json":"64c5b4a5bc046fc21971d2d0a2e297c0cf0ebfb4091d199c2c869b29c315e9a1",
}


def replay(out,path,repo,hepta,compiler):
    hgm=load(path)
    for f,v in LOCK.items():
        need(sha256((path/f).read_bytes()).hexdigest()==v)
    import hgm_bench
    need(Path(hgm_bench.__file__).resolve().parent==path.resolve())
    frozen=json.loads((path/"hgm_block.json").read_bytes())["modules"]
    winner=json.loads((path/"hgm_block_cost.json").read_bytes())["winner"]
    need(winner==8)
    original=json.loads((HERE/"native.json").read_bytes())
    for kind,doc in [("train","train"),("test","holdout")]:
        need(json.loads((out/kind/"manifest.json").read_bytes())==
             json.loads((HERE/(doc+".json")).read_bytes()))
    blocks=pack(out,0)
    b=bp(blocks[:8],41)[0]
    tests=[inputs(get(out,i),0)[0].astype(float) for i in range(16,20)]
    times={}
    vec=[]
    hits=0
    with tempfile.TemporaryDirectory() as dest:
        modules={}
        for width in (1,winner):
            t=perf_counter_ns()
            mod=hgm_bench.assemble(width,[repo,hepta,compiler],Path(dest))
            times[f"build_{width}"]=perf_counter_ns()-t
            need(mod[1]==frozen[str(width)])
            modules[width]=mod
        for i,(x,y) in enumerate(blocks):
            start=perf_counter_ns()
            wire=frame(hidden(x,b),y)
            cost={"prepare":perf_counter_ns()-start}
            times[str(i)]=cost
            packets={}
            for w in ([1,8] if i%2==0 else [8,1]):
                start=perf_counter_ns()
                [(status,raw,inside)],worker=hgm.worker(*modules[w],[(str(i),wire,hgm.SIZE)])
                need(status==0)
                g,c=read(raw,len(x))
                cost[str(w)]=dict(total=perf_counter_ns()-start,worker=worker,call=inside)
                packets[w]=raw
                if w==winner:
                    vec.append((g,c))
            need(packets[1]==packets[winner])
            start=perf_counter_ns()
            candidate,_=init(b,blocks,[i])
            cost["reference_with_solve"]=perf_counter_ns()-start
            need(np.array_equal(candidate.g,g) and np.array_equal(candidate.c,c))
            if i>=7:
                p=b,ridge(*(sum(z) for z in zip(*vec,strict=True)))
                need(digest(p)==original["prefix"][str(i+1)]["digest"])
                _,other=init(b,blocks,range(i+1))
                for data in tests:
                    need(np.array_equal(infer(p,data),infer(other,data)))
                    hits+=len(data)
        clean=[v for i,v in enumerate(vec) if i not in (15,11,8)]
        p=b,ridge(*(sum(z) for z in zip(*clean,strict=True)))
        need(digest(p)==original["withdrawn"])
    return dict(winner=winner,words=hgm.WORDS*len(vec),actions=hits,rows=sum(len(x) for x,y in blocks),
                withdrawal=digest(p),prefixes=len(vec)-7),times


if __name__=="__main__":
    with threadpool_limits(limits=1):
        result,cost=replay(*map(Path,sys.argv[1:6]))
    Path(sys.argv[6]).write_text(json.dumps(cost,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result,sort_keys=True,indent=2))
