from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
sys.path[:0]=[str(D),str(W/"np"),str(E/"joint_books"),str(E/"joint_story")]

from books import require,np
F=np.float32
def affine(z,i,p):
    return p[6+i]*z+p[8+i]

def boxes(p,n,delta):
    ids=np.arange(1<<n)
    lo=np.full(len(ids),.4,"f4")
    hi=np.full(len(ids),.64,"f4")
    for j in reversed(range(n)):
        bit=(ids>>j)&1
        lo=affine(lo,bit,p)-F(delta)
        hi=affine(hi,bit,p)+F(delta)
    require(np.min(lo)>=F(.4) and np.max(hi)<=F(.64))
    z=(np.stack((lo,hi))-p[10])/(p[11]-p[10])
    margins=[]
    for j in range(n):
        bit=((ids>>j)&1).astype("f4")
        margin=(2*bit-1)*(z-.5)
        margins.append(float(margin.min()))
        # Continue relative to the prescribed branch only if all previous
        # margins are positive. A nonpositive minimum fails certification.
        z=(z-(1-p[12])*bit)/p[12]
    require(z.dtype==F)
    return dict(length=n,paths=len(ids),lower=float(lo.min()),upper=float(hi.max()),
                minimum_by_depth=margins,certified=bool(min(margins)>0))

def witness(p,delta):
    # Actual finite driver paths. Positive error of delta on every update.
    ids=np.arange(256)
    a=np.full(len(ids),.5,"f4")
    for _ in range(32):a=affine(a,1,p)+F(delta)
    for j in reversed(range(8)):a=affine(a,(ids>>j)&1,p)+F(delta)
    z=(a-p[10])/(p[11]-p[10])
    got=np.zeros_like(ids)
    for j in range(8):
        bit=z>.5
        got|=bit.astype("i8")<<j
        z=(z-(1-p[12])*bit.astype("f4"))/p[12]
    bad=ids[got!=ids]
    return dict(failed=len(bad),first=None if not len(bad) else
                [int(bad[0]),int(got[bad[0]])])

def exact(p,d):
    d=F(d)
    require(0<=d<=F(1e-4) and 0<p[6]<1 and 0<p[7]<1 and 0<p[12]<1)
    # Endpoint images suffice for monotone affine updates. Lower takes 0,
    # upper takes 1, since these branches dominate on the invariant box.
    lo=hi=F(.5)
    span=np.array([.4,.64],"f4")
    require(affine(span[0],0,p)-d>=span[0] and affine(span[1],1,p)+d<=span[1])
    require((affine(span[0],1,p)-affine(span[1],0,p))>0)
    for m in range(57):
        bot=affine(lo,0,p)-d
        top=affine(hi,1,p)+d
        if (bot,top)==(lo,hi):break
        require(bot<=lo and hi<=top)
        lo,hi=bot,top
    else:raise ValueError("extrema not attained before T-8")
    result=dict(delta=float(d),prefix=m,extrema=[float(lo),float(hi)],certified=True)
    mins=[]
    for n in range(1,9):
        ids=np.arange(1<<n)
        a=np.repeat(np.array([lo,hi] if n==8 else [.5,.5],"f4")[:,None],len(ids),axis=1)
        signs=np.array([-d,d],"f4")[:,None]
        for j in reversed(range(n)):
            a=affine(a,(ids>>j)&1,p)+signs
        z=(a-p[10])/(p[11]-p[10])
        require(z.dtype==F)
        for j in range(n):
            b=((ids>>j)&1).astype("f4")
            mins.append(float(((2*b-1)*(z-.5)).min()))
            errors=np.argwhere((z>.5)!=b)
            if len(errors):
                side,v=map(int,errors[0])
                result.update(certified=False,example=dict(side=side,suffix_code=v,
                    tested_bits=n,failure_depth=j+1,value=float(z[side,v])))
                return result
            z=(z-(1-p[12])*b)/p[12]
    result.update(min_margin=min(mins))
    return result

def asbits(v):return int(F(v).view("u4"))
def asfloat(v):return np.uint32(v).view("f4")
def boundary(p):
    l,h=asbits(0),asbits(1e-4)
    require(exact(p,asfloat(l))["certified"] and not exact(p,asfloat(h))["certified"])
    while l+1<h:
        mid=(l+h)//2
        if exact(p,asfloat(mid))["certified"]:l=mid
        else:h=mid
    a,b=exact(p,asfloat(l)),exact(p,asfloat(h))
    # Independent replay of the smallest failing amplitude.
    meta=b["example"]
    direction=meta["side"]
    n=meta["tested_bits"]
    seq=[direction]*(b["prefix"] if n==8 else 0)
    seq.extend((meta["suffix_code"]>>j)&1 for j in reversed(range(n)))
    v=F(.5)
    for bit in seq:
        v=F(F(F(p[6+bit]*v)+p[8+bit])+F((2*direction-1)*b["delta"]))
    z=F(F(v-p[10])/F(p[11]-p[10]))
    read=0
    for j in range(n):
        digit=int(z>.5)
        read|=digit<<j
        z=F(F(z-F(F(1)-p[12])*F(digit))/p[12])
    require(read!=meta["suffix_code"])
    b.update(decoded=read,total_steps=len(seq))
    return dict(last_safe=a,first_failure=b,adjacent_bits=[l,h])

def certify(coef):
    p=np.array(coef,dtype="f4")
    records={}
    for d in (0.,1e-5,2e-5,4e-5,1e-4):
        b=[boxes(p,n,d) for n in range(1,9)]
        records[str(d)]=dict(steps=b,all_pass=all(x["certified"] for x in b),
                           witness=witness(p,d))
    return dict(grid=records,exact=boundary(p),tight_2e_5=exact(p,2e-5))
if __name__=="__main__":
    cfg=json.loads((D/"RESULTS.json").read_text())["config"]
    out=certify(cfg["coef"])
    print(out["exact"],out["tight_2e_5"])
    for d,r in out["grid"].items():print(d,r["all_pass"],r["steps"][-1]["minimum_by_depth"][-1],r["witness"])
    if sys.argv[1:]==["--write"]:
        require(not (D/"REVIEW.sha256").exists())
        with (D/"STATE.json").open("x") as f:json.dump(out,f,sort_keys=True,separators=(",",":"));f.write("\n")
    else:
        require(not sys.argv[1:])
        require(out==json.loads((D/"STATE.json").read_text()))
