"""Private per-position traces for causal switching experiments. Do not export arrays."""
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


def record(nets,text):
    tracks=list(map(Track,nets))
    memory=Local()
    a=[]
    b=[]
    out=[]
    for slot,x,keys in events(text):
        s=slot[0]
        local,near,latin=shared(memory,s,x)
        a.append(-log2(local))
        b.append(-log2(near))
        for t in tracks:
            t.emit(slot,x,keys,local,near,latin)
        memory.learn(SETS[s],x)
        out.append([bits([fsum(a),fsum(b)]),*(t.code() for t in tracks),*(t.suffix[-1] for t in tracks)])
    return out


def main(*args):
    for nets,part,words,rows in plans(*args):
        values=[]
        stream=[]
        size=[]
        for text,(n,r,peers) in zip(words,rows,strict=True):
            h=record(nets,text)
            end=h[-1]
            at=h[min(n,8)-1]
            cut=route(at[1:11])
            require(len(h)==n and end[0]==r["f"] and list(cut)==peers and
                    bits(end[1:11])==r["hnew"] and
                    sparse(end[1:11],at[1:11],cut,end[0]-at[0])==r["sparse"],"dense history")
            values.extend(h)
            stream.append(text.encode())
            size.append(n)
        with Path(part+".npz").open("xb") as f:
            np.savez(f,x=np.frombuffer(b"".join(stream),dtype=np.uint8),n=size,data=np.asarray(values))
        print(part,len(rows),len(values),flush=True)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
