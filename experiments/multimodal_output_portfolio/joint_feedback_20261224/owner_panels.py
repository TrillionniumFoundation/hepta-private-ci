"""Materialize disjoint, independent-address inputs for the test owner. No raw media or identities."""
from pathlib import Path
import json
import os
import random
import struct
import numpy as np
import torch
from request_compile import panels,model,prepare,tokens,read,exclusive,digest
from request_book import check,numbers

N=96
KEYS=("a","b","c","d","e")
PUBLIC=struct.Struct("<4B3f")
PRIVATE=struct.Struct("<Q3f")
STEPS=("capture-first","a-abstain","b-proposal","b-parent","c-next-use","b2-proposal","b2-parent","c2-next")


def draw():
    x,g=panels(Path(os.environ["GRID_ROOT"]))["dev"]
    a,b,c,d=np.unique(g)
    rng=random.Random(8001)
    groups=[rng.sample(np.flatnonzero(g==i).tolist(),N*(2 if i==c else 1)) for i in (a,b,c,d)]
    idx=np.array([*groups[:2],groups[2][:N],groups[3],groups[2][N:]])
    check(idx.shape==(5,N) and len(np.unique(idx))==5*N and len(x)==3072,"five disjoint panels")
    return x[idx.ravel()]


@torch.no_grad()
def run(dest):
    os.umask(0o077)
    dest.mkdir(mode=0o700)
    raw=draw()
    p,net,s=model(prepare(),raw)
    init=net.initial(p)[1]
    t,b=tokens(p,s)
    public=bytearray()
    data=bytearray()
    for i in range(5*N):
        public+=PUBLIC.pack(*t[i],*init[i].tolist())
        label=p.labels[i].int().tolist()
        check(len(label)==43 and set(label)<={0,1},"event")
        data+=PRIVATE.pack(sum(int(y)<<j for j,y in enumerate(label)),*p.y[i].tolist())
    files={"states.bin":public,"measure.bin":b.astype(np.uint8).tobytes(),"labels.bin":data,
           "scale.bin":struct.pack("<4f",*p.scale.tolist())}
    for k,z in files.items():
        exclusive(dest/k,z)
    info=dict(n=N,book=read("request-evaluation.json")["compile"]["compiled"],lib=read("sense-build.json")["shared"],
              files={k:digest(dest/k) for k in files},plan=digest("LEARN_REQUEST.md"))
    exclusive(dest/"manifest80.json",numbers(info))
    print(list(map(len,files.values())),digest(dest/"manifest80.json"))


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
