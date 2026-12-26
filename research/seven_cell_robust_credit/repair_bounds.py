"""Möbius expansion and a direct independent C++ cross-check on every integer threshold cell."""
import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from sense_prepare import HERE,check,digest,pin

K = 4
SHAPE = (18,)*K
COORDS = ("A","B","C")


def source(base,key):
    file = base/(key+".json")
    book = json.loads((HERE/f"repair_input_{key}.json").read_bytes())
    check(book["phase"]==key and digest(file)==book["packet"],"source task table")
    data = json.loads(file.read_bytes())["groups"]["bfcl"]
    check(len(data)==book["n"],"count")
    for votes,y,_ in data:
        check(len(votes)==12 and votes[K:]==[-1]*8 and y<16,"finite support")
        n = sum(x>=0 for x in votes)
        check(1<=n<=K and 0<=y<1<<n and min(votes[:n])>=0,"available ranks")
    return [(vs[:K],y) for vs,y,_ in data]


def coefficients(goal):
    # Boolean finite differences. Set identity offers a separate expression for the score.
    values = []
    for x in range(16):
        a = (x|goal).bit_count()+(x&goal).bit_count()
        value = 10000 if a==0 else 10000*(a-(x^goal).bit_count())//a
        values.append([value,int(value==10000)])
    values = np.array(values,dtype=np.int64)
    for j in range(K):
        for mask in range(16):
            if mask&(1<<j):
                values[mask] -= values[mask^(1<<j)]
    return values


def propagate(corner):
    for j in range(K):
        corner = np.flip(np.cumsum(np.flip(corner,axis=j),axis=j),axis=j)
    return corner


def compute(rows):
    split = np.zeros((K,*SHAPE,2),dtype=np.int64)
    table = [coefficients(i) for i in range(16)]
    points = 0
    for v,y in rows:
        n = sum(z>=0 for z in v)
        for mask in range(1<<n):
            loc = tuple(x if mask&(1<<j) else 17 for j,x in enumerate(v))
            split[n-1][loc] += table[y][mask]
            points += 1
    result = np.stack([propagate(x) for x in split])
    return result,points


def compare(rows,brute,grid):
    message = str(len(rows))+"\n"+"".join(" ".join(map(str,(*v,y)))+"\n" for v,y in rows)
    text = subprocess.check_output([str(brute.resolve(strict=True))],input=message.encode())
    other = np.loadtxt(io.BytesIO(text),dtype=np.int64)
    check(np.array_equal(grid.reshape(-1,2),other),"all scores and exact matches")
    return pin(text)


def maxima(values):
    best = values.max(axis=0)
    return dict(total=int(best[0]),exact=int(best[1]),count=len(values),
                tied=int((values[:,0]==best[0]).sum()),
                most_exact_given_best=int(values[values[:,0]==best[0],1].max()))


def summarize(rows,brute):
    by_size,points = compute(rows)
    lump = by_size.sum(axis=0)
    proof = compare(rows,brute,lump)
    direct = maxima(lump.reshape(-1,2))
    base = lump[(8,)*K].tolist()
    conditional = []
    for n,z in enumerate(by_size,start=1):
        item = maxima(z.reshape(-1,2))
        item.update(n=sum(v[n-1]>=0 and (n==K or v[n]<0) for v,y in rows))
        conditional.append(item)
    entry = dict(n=len(rows),sha=proof,all=direct,initial=base,points=points,by_size=conditional,
                 separate_total=sum(x["total"] for x in conditional),separate_exact=sum(x["exact"] for x in conditional))
    return entry,lump


def main(base,brute):
    results = {}
    matrices = []
    for key in COORDS:
        results[key],x = summarize(source(base,key),brute)
        matrices.append(x)
    a,b,c = matrices
    bt,bx = results["B"]["initial"]
    ct,cx = results["C"]["initial"]
    nb,nc = results["B"]["n"],results["C"]["n"]
    gate = (b[...,0]>=bt+100*nb)&(b[...,1]>=bx)
    candidate = maxima(c[gate])
    chosen = maxima(c[gate&(a[...,0]==a[...,0].max())]) if (gate&(a[...,0]==a[...,0].max())).any() else None
    best = results["C"]["all"]["total"]
    exposure = json.loads((HERE/"repair_C.json").read_bytes())["groups"]["bfcl"]["full"]
    check((16*ct,16*cx)==tuple(exposure["totals"]["initial"][k] for k in ("sum","exact")),"baseline totals")
    summary = dict(eligible=candidate,train_maximum_and_eligible=chosen,required=ct+nc*100+1,
                   deficit=int(ct+nc*100+1-best),maximum_gain=best-ct,denominator=nc*10000,
                   tables=18**12,repetitions=18**8)
    return dict(results=results,summary=summary,code={k:digest(HERE/k) for k in
        ("repair_bounds.py","repair_exact.cpp","repair_input_A.json","repair_input_B.json",
         "repair_input_C.json","repair_C.json")})


if __name__=="__main__":
    print(json.dumps(main(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
