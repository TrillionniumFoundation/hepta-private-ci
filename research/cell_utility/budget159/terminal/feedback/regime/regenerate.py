"""Recreate published synthetic evidence for receiver parity, with no new draws."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np
from .stream import (GROUP,REPS,LOC,TASKS,interaction,read,check,seed_at,
                     derive,frozen,locked_params,wire,decisions,programs)


def generate(src,path,folder,out,j):
    check(0<=j<8)
    h=read(LOC,"history.json")
    seed=seed_at(LOC/"history.txt")
    check(h["pins"]==programs() and seed==h["seed"])
    impl,_,assets,other=frozen(src,path,True)
    _,models=locked_params(folder)
    delta=models["d61_n16384_direct"]
    for group,law in zip(GROUP,(assets[2],other),strict=True):
        for i in range(j,REPS,8):
            tag=f"{group}/{i}"
            tasks=impl.w.sample(derive(seed,tag),TASKS,tag)
            rng=np.random.default_rng(derive(seed,tag+"/replies"))
            counts,clock=Counter(),Counter()
            raw=wire([interaction(assets,law,p,delta,rng,counts,clock) for p in tasks])
            for key,pos in decisions(raw).items():
                check(h[group]["positions"][key][i]==pos)
            (out/f"{group}-{i}.frame").write_bytes(raw)


def frames(out):
    h=read(LOC,"history.json")
    values=[]
    for group in GROUP:
        block=[(out/f"{group}-{i}.frame").read_bytes() for i in range(REPS)]
        hashes="".join(sha256(raw).hexdigest() for raw in block)
        check(sha256(hashes.encode()).hexdigest()==h[group]["frames"])
        values.extend(block)
    return values


if __name__=="__main__":
    if len(sys.argv)==2:
        print(len(frames(Path(sys.argv[1]))))
    else:
        generate(*map(Path,sys.argv[1:5]),int(sys.argv[5]))
