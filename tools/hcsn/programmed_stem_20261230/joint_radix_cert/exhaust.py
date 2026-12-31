from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/"joint_export"),str(E/"joint_portable"),str(E.parent/"work"/"np")]

from codec import F,np,check,Profile,Phases,LAM,X,arithmetic,QUANTUM
def tables(profile,radius=0):
    # Summarize each possible write by two F32 constants. Verify by direct
    # execution on eight lanes with zero, interior and near-boundary states.
    offsets=np.arange(-radius,radius+1,dtype='i4')
    rows=profile.times(offsets[:,None])
    w=np.exp(-LAM*rows)
    bits=np.broadcast_to(np.arange(2),rows.shape)
    b=np.full_like(rows,.5)
    c=arithmetic.step(X[bits],rows,b,np.zeros_like(rows))[1]
    check(w.dtype==c.dtype==F and ((w>0)&(w<1)).all() and (c>0).all())
    for bit in (0,1):
        sample=np.broadcast_to(np.array([.01,.404,.425,.5,.6,.9,.926,.99],F),(len(w),8))
        seen=arithmetic.step(np.full_like(sample,X[bit]),rows[:,bit,None],sample,sample)[1]
        check(np.array_equal(seen,w[:,bit,None]*sample+c[:,bit,None]),"eight-lane parity")
    return w,c

def apply(table,bit,a,mode=0):
    w,c=table
    if len(w)==1:return w[0,bit]*a+c[0,bit]
    values=w[:,bit,None]*a[None,:]+c[:,bit,None]
    return values.min(axis=0) if mode==0 else values.max(axis=0)

def event(profile,table,bit,a,mode):
    for i in range(profile.steps):a=apply(table,bit,a,mode)
    return a

def invariant(profile,table):
    # Levels are extrema over all histories of length at most k, not a
    # relaxation in which convex combinations are assumed reachable.
    bounds=[]
    for mode in (0,1):
        x=F(.5);chain=[]
        for _ in range(100):
            v=[x]+[event(profile,table,j,np.array([x],F),mode)[0] for j in (0,1)]
            i=v.index((min if mode==0 else max)(v))
            if i==0:break
            chain.append(i-1)
            x=v[i]
        else:raise ValueError("no closure")
        bounds.append((x,chain))
    return bounds

def extend(profile,table,low,high):
    return tuple(np.concatenate([event(profile,table,bit,a,mode) for bit in (0,1)])
        for mode,a in enumerate((low,high)))

def trace(profile,seq):
    p=Phases(1,8,profile.key)
    for bit in seq:p.push(int(bit))
    return float(p.a[0,0,0]),float(p.b[0,0,0])

def unpack(word,h):
    return [int((word>>i)&1) for i in range(h)]

def terminal(profile,low,high):
    # First wrong *representable* F32 scalar on each side. All interior
    # branches are ordered when earlier decisions have been correct.
    word=np.arange(256,dtype="u4")
    check(np.array_equal(profile.decode(low,8),word) and np.array_equal(profile.decode(high,8),word))
    minima=[]
    for side,start,bad in [(0,low,-1.),(1,high,2.)]:
        # Search outer sides 0 and 1. Extreme codes themselves continue
        # decoding correctly even outside the normalized source interval.
        bad=F(0 if side==0 else 1)
        good=start.view("u4").astype("i8")
        fail=np.full(len(word),int(bad.view("u4")),dtype="i8")
        exists=profile.decode(fail.astype("u4").view("f4"),8)!=word
        for _ in range(32):
            mid=(good+fail)//2
            ok=profile.decode(mid.astype('u4').view('f4'),8)==word
            good=np.where(ok,mid,good);fail=np.where(ok,fail,mid)
        check((abs(good-fail)[exists]==1).all())
        v=fail.astype("u4").view("f4")
        radius=abs(v.astype('f8')-start)
        radius[~exists]=np.inf
        i=int(radius.argmin())
        check(profile.decode(v,8)[i]!=i)
        steps=abs(fail-start.view("u4").astype("i8"))
        minima.append(dict(side=side,word=i,first_bad=float(radius[i]),min_ulps=int(steps[exists].min()),
                     start=float(start[i]),altered=float(v[i]),wrong=int(profile.decode(v,8)[i])))
    return minima

def scan(profile):
    tab=tables(profile)
    root=invariant(profile,tab)
    lo,hi=(np.array([a],F) for a,_ in root)
    mid=np.array([.5],F)
    rows=[];first_fail=collision=None
    report=dict(profile=profile.measure(),w=tab[0][0].tolist(),c=tab[1][0].tolist(),
                invariant=[dict(value=float(a),seq=v) for a,v in root],depths=rows)
    for h in range(1,21):
        old=(lo,hi)
        lo,hi=extend(profile,tab,lo,hi)
        mid=np.concatenate([event(profile,tab,bit,mid,0) for bit in (0,1)])
        if h<=12:
            for mode,a in enumerate(old):
                z=np.tile(a,2)
                bits=np.repeat([0,1],len(a))
                _,direct=profile.write(np.full_like(z,.5),z,bits)
                check(np.array_equal(direct,(lo,hi)[mode]),"step equivalence")
        words=np.arange(2**h,dtype="u4")
        left,right=profile.decode(lo,h),profile.decode(hi,h)
        err=(left!=words)|(right!=words)
        separated=lo[1:]>hi[:-1]
        rows.append(dict(h=h,classes=len(words),unsafe=int(err.sum()),
                      adjacent_nonseparated=int((~separated).sum()),min_gap=float((lo[1:]-hi[:-1]).min()),
                      no_old_history_errors=int((profile.decode(mid,h)!=words).sum())))
        if h==8 and not err.any():report["minimum_terminal"]=terminal(profile,lo,hi)
        if first_fail is None and err.any():
            i=int(np.flatnonzero(err)[0]);side=0 if left[i]!=i else 1
            seq=root[side][1]+unpack(i,h)
            a,b=trace(profile,seq)
            check(a==(lo,hi)[side][i])
            first_fail=dict(h=h,inputs=seq,ready=a,boundary=b,expected=i,observed=int((left,right)[side][i]))
        if collision is None:
            order=np.argsort(mid,kind="stable")
            dup=np.flatnonzero(mid[order[1:]]==mid[order[:-1]])
            if len(dup):
                i=int(dup[0]);u,v=[int(t) for t in order[i:i+2]]
                a,b=trace(profile,unpack(u,h));c,d=trace(profile,unpack(v,h))
                check(a==c==mid[u] and u!=v)
                collision=dict(h=h,inputs=[u,v],ready=a,boundary=[b,d])
        if h>=12 and collision and first_fail:break
    report.update(first_fail=first_fail,collision=collision)
    return report

def jitter(profile,radius):
    table=tables(profile,radius)
    root=invariant(profile,table)
    lo,hi=(np.array([a],F) for a,_ in root)
    for _ in range(8):lo,hi=extend(profile,table,lo,hi)
    word=np.arange(256,dtype='u4')
    bad=(profile.decode(lo,8)!=word)|(profile.decode(hi,8)!=word)
    return dict(radius=radius,max_offset=float(radius*QUANTUM),unsafe=int(bad.sum()),
                min_gap=float((lo[1:]-hi[:-1]).min()),
                adjacent_nonseparated=int((lo[1:]<=hi[:-1]).sum()))

def timing_scan(profile):
    # Radius grows by including all previous F32 offset choices.
    rows=[jitter(profile,i) for i in range(0,65)]
    safe=[r["radius"] for r in rows if not r["unsafe"]]
    check(safe==list(range(len(safe))))
    return dict(safe_through=safe[-1],rows=rows)

def run():
    out={"numpy":np.__version__,"profiles":{}}
    for k in ("sty","three","clip","robust","robust3"):
        p=Profile(k);r=scan(p)
        if k!="clip":r["jitter"]=timing_scan(p)
        out["profiles"][k]=r
    return out
if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
