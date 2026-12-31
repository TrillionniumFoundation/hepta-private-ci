"""Read-only Q48 and interval-proof reader, independent of the panel implementation."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math
import zlib

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent.parent
E = ROOT/"engine"
W = ROOT/"work"
SOURCE = W/"renewal31"
RUN = "842a7e9d7f150384586e08054b1c8e06d765ce8f082726cb6ab140ae75a7bbd6"
Q,S,K = 2**48,2**160,10**21
KEYS = tuple(f"m{i}_{L}" for i in range(3) for L in (4,8))


def check(cond,reason="verification"):
    if not cond:
        raise ValueError(reason)


def ce(a,b):
    return -((-a)//b)


def hi(x):
    return math.ceil(K*x)


def lo(x):
    return math.floor(K*x)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def emit(file,data):
    dest = BASE/file
    fmt = dict(separators=(",",":")) if file=="RECHECK.json" else dict(indent=1)
    b = (json.dumps(data,sort_keys=True,allow_nan=False,**fmt)+"\n").encode()
    if dest.exists():
        check(dest.read_bytes()==b,"release mismatch "+file)
    else:
        with dest.open("xb") as fp:
            fp.write(b)
    print(file,sha(b),flush=True)


def read_manifest():
    raw = (SOURCE/"RESULTS.json").read_bytes()
    check(sha(raw)==RUN,"parent manifest")
    data = json.loads(raw)
    start = json.loads((SOURCE/"START.json").read_bytes())
    check(start==dict(started=True,pins=data["pins"]))
    for name,digest in data["pins"].items():
        check(name in ("rational.py","flow.py","panel.py","PLAN_ZH.md"))
        check(sha((E/"joint_renewal"/name).read_bytes())==digest,name)
    check(tuple(z["key"] for z in data["cases"])==KEYS)
    check(data["ok"]==all(z["passed"] for z in data["cases"]))
    return data


def read_proof(meta):
    key = meta["key"]
    check(key in KEYS)
    check(json.loads((SOURCE/(key+".json")).read_bytes())==meta)
    compressed = (SOURCE/(key+".proof.z")).read_bytes()
    raw = zlib.decompress(compressed)
    check(sha(raw)==meta["proof"],"proof digest")
    proof = json.loads(raw)
    check(proof["table_width"]==S)
    return proof,sha(compressed)


def grid(L):
    # Midpoints on [0,4], with the four task atoms inserted explicitly.
    check(L in (4,8))
    x = sorted({F(i*2+1,4*L) for i in range(8*L)}|{F("0.25"),F("0.45"),F("0.85"),F("1.25")})
    check(len(x)==8*L+4)
    return x


def decode(raw,m):
    check(len(raw)==8*m*(m+1),"physical size")
    vals = [int.from_bytes(raw[j:j+8],"little") for j in range(0,len(raw),8)]
    a = [vals[i*m:(i+1)*m] for i in range(m)]
    return a,vals[m*m:]


def initial(L,tag):
    x = grid(L)
    w = [0]*(len(x)+L+1)
    if tag==0:
        w[x.index(F("0.45"))] = 4
    else:
        check(tag==1)
        w[x.index(F("0.25"))] = 2
        w[x.index(F("1.25"))] = 1
        w[len(x)+L//2] = 1
    return w


def matrix(meta,proof):
    L = meta["L"]
    x = grid(L)
    n = len(x)
    m = n+L+1
    key = meta["key"]
    check(meta["mu"]==("-1/5","0","1/5")[int(key[1])] and int(key[-1])==L)
    raw = (SOURCE/(key+".q48")).read_bytes()
    check(len(raw)==meta["bytes"] and sha(raw)==meta["field"],"stored field")
    a,r = decode(raw,m)
    check(m==meta["nodes"] and a==proof["stored_matrix"] and r==proof["stored_reward"])
    check(sum(1 for row in a for v in row if v)==meta["nonzero"])
    check(all(sum(row)==Q and min(row)>=0 and row[n]==r[i] for i,row in enumerate(a)))
    restart = x.index(F("0.85"))
    for i in range(n,m):
        dest = m-1 if i==m-1 else restart if i==m-2 else i+1
        check(a[i][dest]==Q and r[i]==0,"age or absorbing row")
    kernels = proof["transitions"]
    check(len(kernels)==n)
    eps,eta,width = 0,0,0
    for i,pairs in enumerate(kernels):
        check(len(pairs)==n+2 and all(type(p)==type(q)==int and 0<=p<=q<=S for p,q in pairs))
        lower,upper = zip(*pairs)
        width = max(width,max(q-p for p,q in pairs))
        check(sum(lower)<=S<=sum(upper),"probability box")
        stored = a[i]
        check(stored[n+1:-1]==[0]*(L-1))
        lost = 0
        for j in range(n+1):
            # Cross multiplication verifies the exact lower-rounding decision.
            value = stored[j]*(S//Q)
            check(value<=lower[j]<value+S//Q,"Q48 floor")
            lost += upper[j]-value
        check(lower[-1]<=stored[-1]*(S//Q)<=upper[-1]+lost,"tail allocation")
        eta = max(eta,upper[n]-r[i]*(S//Q))
        eps = max(eps,2*lost)
    check(hi(F(eps,S))==meta["storage_l1"] and hi(F(eta,S))==meta["storage_reward"])
    return a,r,eps,eta,width


def tables(L,proof):
    """Check interval compatibility without claiming to recompute missing CDF data."""
    x = grid(L)
    n = len(x)
    m = n+L+1
    horizon = 6*L
    ref,limits = proof["reference"],proof["limits"]
    check(len(ref)==len(limits)==horizon+1)
    check(len(proof["parts"])==len(proof["defect"])==horizon)
    restart = x.index(F("0.85"))
    check(ref[0]==[[0,0]]*m and limits[0]==[0]*(n+1))
    check(all(p[-2]==ref[1][i] for i,p in enumerate(proof["transitions"])),"event equals one-step")
    tail = proof["parts"][0]["tail"]
    # Original exact tail endpoint is absent. Work with its feasible integer range.
    tlo,thi = ((tail-1)*S)//K+1,tail*S//K
    monotone = [0]*m
    width = 0
    for k in range(horizon+1):
        row,lim = ref[k],limits[k]
        check(len(row)==m and len(lim)==n+1 and row[-1]==[0,0])
        check(all(type(v)==int and v>=0 for v in lim))
        for i,(low,high) in enumerate(row):
            check(type(low)==type(high)==int and 0<=low<=high<=ce(k,L)*S)
            monotone[i] = max(monotone[i],low)
            check(monotone[i]<=high,"time monotonicity")
            width = max(width,high-low)
        lower = 0
        for i in reversed(range(n)):
            lower = max(lower,row[i][0])
            check(lower<=row[i][1],"distance monotonicity")
        for j in range(L):
            check(row[n+j]==ref[max(0,k-L+j)][restart],"refractory duration")
        check(lim[-1]==max(0,row[n+1][1]-row[n][0]),"age uncertainty")
        if k:
            # d=0 gives immediate reward and a delayed restart at 0.85.
            edge = S+row[n][1]
            check(0<=edge-row[0][0]<=lim[0],"left boundary")
            for j in range(n-1):
                left,right = row[j],row[j+1]
                low = max(right[0],left[1]-lim[j])
                high = min(left[1],right[0]+lim[j+1])
                check(low<=high,"shared-edge compatibility")
            tlo = max(tlo,row[n-1][1]-lim[n-1])
            check(proof["parts"][k-1]["tail"]==tail)
    check(0<=tlo<=thi,"tail compatibility")
    return [tlo,thi],width
