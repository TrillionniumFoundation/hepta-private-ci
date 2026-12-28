"""Local replay for evaluating prefix schedules. Never export these private working arrays."""
from math import fsum,log2
from pathlib import Path
import sys
import numpy as np

from byte_local import Local
from massive_panel import require
from utf8_content import SETS
from utf8_route_live import Track,shared
from utf8_route_bench import plans
from utf8_suffix import events,route,sparse
from utf8_split_history import bits

GRID=tuple(range(2,33,2))


def trace(nets,text):
    tracks=list(map(Track,nets))
    mem=Local()
    a=[]
    b=[]
    path=[]
    for slot,x,keys in events(text):
        s=slot[0]
        local,near,latin=shared(mem,s,x)
        a.append(-log2(local))
        b.append(-log2(near))
        for t in tracks:
            t.emit(slot,x,keys,local,near,latin)
        mem.learn(SETS[s],x)
        if len(a) in GRID:
            path.append([bits([fsum(a),fsum(b)]),*(t.code() for t in tracks)])
    last=[bits([fsum(a),fsum(b)]),*(t.code() for t in tracks)]
    return [*path,*([last]*(len(GRID)-len(path))),last]


def main(*args):
    for networks,part,words,records in plans(*args):
        values=[]
        for text,(n,r,peers) in zip(words,records,strict=True):
            history=trace(networks,text)
            at=history[GRID.index(8)]
            cut=route(at[1:])
            end=history[-1]
            require(list(cut)==peers and end[0]==r["f"] and r["hnew"]==bits(end[1:]) and
                    sparse(end[1:],at[1:],cut,end[0]-at[0])==r["sparse"],"fixed replay")
            values.append(history)
        path=args[-1]/(part+".scores")
        import json
        flags,_=json.loads(path.read_bytes())
        with Path(part+".npz").open("xb") as f:
            np.savez(f,grid=GRID,data=np.array(values),n=[row[0] for row in records],
                     keep=flags,full=[row[1]["hnew"] for row in records],
                     sparse=[row[1]["sparse"] for row in records])
        print(part,len(values),flush=True)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
