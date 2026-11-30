"""Exact modular rank lower bounds for the deployed binary64 receiver table."""
from fractions import Fraction
import json
from pathlib import Path
import subprocess


def dyadic_mod(x,p):
    a,b=float(x).as_integer_ratio()
    return a*pow(b,-1,p)%p


def rank_mod(a,p):
    a=[row.copy() for row in a]
    pivots=[];r=0
    for c in range(len(a[0])):
        pivot=next((i for i in range(r,len(a)) if a[i][c]),None)
        if pivot is None:continue
        a[r],a[pivot]=a[pivot],a[r]
        inv=pow(a[r][c],-1,p)
        a[r]=[(x*inv)%p for x in a[r]]
        for i in range(r+1,len(a)):
            k=a[i][c]
            if k:a[i]=[(x-k*y)%p for x,y in zip(a[i],a[r])]
        pivots.append(c);r+=1
        if r==len(a):break
    return pivots


def exact_rank(a):
    a=[[Fraction.from_float(float(v)) for v in row] for row in a]
    r=0
    for c in range(len(a[0])):
        j=next((i for i in range(r,len(a)) if a[i][c]),None)
        if j is None:continue
        a[r],a[j]=a[j],a[r]
        pivot=a[r][c]
        for i in range(r+1,len(a)):
            if not a[i][c]:continue
            k=a[i][c]/pivot
            for t in range(c,len(a[0])):
                a[i][t]-=k*a[r][t]
        r+=1
    return r


def main():
    source=Path(__file__).resolve().parent.parent/"bit_channel"/"study.cjs"
    js="console.log(JSON.stringify(require(process.argv[1]).receiver('physical')))"
    f=json.loads(subprocess.check_output(["node","-e",js,str(source)]))
    dims=len(f[0])
    out=[]
    for p in (2147483647,1000000007):
        a=[[dyadic_mod(x,p) for x in row] for row in f]
        lifted=[[v[i]*v[j]%p for i in range(dims) for j in range(i,dims)] for v in a]
        base=rank_mod(a,p);gram=rank_mod(lifted,p)
        assert len(gram)==len(f)
        out.append(dict(prime=p,feature_pivots=base,gram_pivots=gram))
    print(json.dumps(dict(rows=len(f),cols=dims,exact_feature_rank=exact_rank(f),witnesses=out),indent=2))


if __name__=="__main__":main()
