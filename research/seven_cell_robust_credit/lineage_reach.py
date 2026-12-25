"""Necessary conditions from policy files alone. Never reads temporal CSVs or C scores."""
from collections import Counter
import ctypes
from itertools import product
import json
from pathlib import Path
import sys

from replay import digest, read, same

PIN="ddb50ff86212c97b6b842155830578df17dc5b7fd43a8ee2843f2becdac4432e"
MAX=(1<<64)-1


def policies(file,g):
    same(digest(file),read("lineage_"+g+"_lock.json")["mask"],"policy")
    table=json.loads(file.read_bytes())
    same(len(table),6,"sources")
    def signature(model,idx):
        m,w=model["candidates"][str(model["chosen"][str(idx)])]
        # All-zero head ignores the entire state and just predicts the current input.
        return (tuple(m),tuple(w)) if any(w) else ()
    return {i:[[signature(row[j],i) for row in table.values()] for j in (0,1)] for i in range(16)}


def separation(table,i,j):
    return [sum(p!=q for p,q in zip(a,b,strict=True)) for a,b in zip(table[i],table[j],strict=True)]


def guard(fn):
    n=0
    for u,v in product(range(16),repeat=2):
        adjacent=(u^v).bit_count()<=1
        for a,b,k in product(range(7),repeat=3):
            expected=(1<<v) if adjacent and min(a,b)>=k else 0
            same(fn(u,v,a,b,k),expected,"edge")
            n+=1
    for args in product((0,15,16,MAX),(0,15,16,MAX),(0,4096,4097,MAX),
                        (0,4096,4097,MAX),(0,4096,4097,MAX)):
        u,v,a,b,k=args
        valid=max(u,v)<16 and max(a,b,k)<=4096
        expected=(int((u^v).bit_count()<=1 and min(a,b)>=k)<<v) if valid else MAX
        same(fn(*args),expected,"bounds")
        n+=1
    return n


def reachable(fn,tables,k):
    previous=1
    masks=[]
    for table in tables:
        mask=0
        for u in range(16):
            if (previous>>u)&1:
                for v in range(16):
                    a,b=separation(table,u,v)
                    mask|=fn(u,v,a,b,k)
        masks.append(mask)
        previous=mask
    return masks


def enumerate_paths(e,f,radius):
    rows=[]
    for i,j in product(range(16),repeat=2):
        if max(i.bit_count(),(i^j).bit_count())<=radius:
            rows.append([i,j,*separation(e,0,i),*separation(f,i,j)])
    return rows


def audit(edge,e_file,f_file):
    e,f=policies(e_file,"E"),policies(f_file,"F")
    checked=guard(edge)
    paths=enumerate_paths(e,f,1)
    same(len(paths),25,"five choices each")
    masks={}
    for k in range(7):
        got=reachable(edge,[e,f],k)
        expected=[sum(1<<i for i in {r[0] for r in paths if min(r[2:4])>=k}),
                  sum(1<<i for i in {r[1] for r in paths if min(r[2:])>=k})]
        same(got,expected,"reachable masks")
        masks[k]=got
    radii={}
    for r in (1,2,3,4):
        pool=enumerate_paths(e,f,r)
        radii[r]=dict(paths=len(pool),possible=sum(min(t[2:])>=4 for t in pool),
                      max_common=min(6,max(min(t[2:]) for t in pool)))
    return dict(checked=checked,protocol_paths=paths,possible_masks_after_E_F=masks,radii=radii,
                path_bound=Counter(min(t[2:]) for t in paths),input=[digest(e_file),digest(f_file)])


def main(lib,a,b):
    same(digest(lib),PIN,"kernel")
    fn=ctypes.CDLL(str(lib.resolve())).lineage_edge
    fn.argtypes=[ctypes.c_uint64]*5
    fn.restype=ctypes.c_uint64
    return audit(fn,a,b)


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
