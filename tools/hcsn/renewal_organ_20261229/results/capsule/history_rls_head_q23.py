"""Independent fixed-point reader for the three-branch auxiliary head."""
import os,sys,math,json,hashlib,pathlib,runpy,argparse
os.environ["CUDA_VISIBLE_DEVICES"]=""
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
Q=1<<23
V=1<<20
DIGEST="f772a65b32934c3a9a1752cb181655371a131c34a64ca9d617de40b78954b0b7"
def sha(x):return hashlib.sha256(x).hexdigest()
def check(x,label="verification"):
    if not x:raise ValueError(label)
def unpack(b):
    check(len(b)==84960 and sha(b)==DIGEST,"head")
    fields=np.frombuffer(b,dtype="<i4").reshape(3,-1).astype(np.int64)
    return [(v[:96],v[96:-72].reshape(96,72),v[-72:])for v in fields]
def wire(heads):
    return b"".join(v.astype("<i4").tobytes()for h in heads for v in h)
def round_div(a,b):
    check(np.min(b)>0 and np.max(abs(a))<1<<60)
    return np.sign(a)*((abs(a)+b//2)//b)
def apply(x,head):
    c,W,b=head
    check(x.ndim==2 and x.shape[1]==96 and np.isfinite(x).all())
    check(np.max(abs(x))<32 and np.max(abs(c))<32*V)
    z=np.rint(np.asarray(x,dtype=np.float64)*V).astype(np.int64)-c
    check(np.max(abs(z))<1<<26)
    d=np.asarray([math.isqrt(int(n))for n in np.sum(z*z,axis=1)],dtype=np.int64)
    check(np.min(d)>100,"zero or tiny centered vector")
    u=round_div(z*Q,d[:,None])
    check(np.max(abs(u))<2*Q and np.max(abs(W))<1<<27)
    logits=round_div(u@W,Q)+b
    L=math.isqrt(max(sum(int(w)**2 for w in col)for col in W.T))+1
    bound=(21*L+d-1)//d+(5*L+Q-1)//Q+6
    return logits,bound
def edit(heads,s,direction):
    check(0<=s<6 and direction in (-1,1))
    sl=slice(s*6,s*6+6)
    out=[]
    for c,W,b in heads:
        Z=W.copy();a=b.copy()
        Z[:,sl]=np.roll(W[:,sl],direction,axis=1)
        a[sl]=np.roll(b[sl],direction)
        out.append((c.copy(),Z,a))
    return out
def check_all(x,y,raw):
    heads=unpack(raw)
    check(len(x)==3 and all(a.shape==(len(y),96)for a in x))
    L,E=map(sum,zip(*(apply(a,h)for a,h in zip(x,heads))))
    ordered=np.sort(L,axis=1)
    gap=ordered[:,-1]-ordered[:,-2]
    check(gap.min()>0,"ties")
    hits=L.argmax(1)==y
    out=[]
    for s in range(6):
        heads=edit(heads,s,1)
        perm=np.arange(72)
        for k in range(s+1):
            sl=slice(k*6,k*6+6)
            perm[sl]=np.roll(perm[sl],-1)
        Z=sum(apply(a,h)[0]for a,h in zip(x,heads))
        check(np.array_equal(Z[:,perm],L))
        check(np.array_equal(Z.argmax(1)==perm[y],hits))
        out.append(sha(wire(heads)))
    for s in reversed(range(6)):heads=edit(heads,s,-1)
    check(wire(heads)==raw)
    return {"n":len(y),"q23_correct":int(hits.sum()),"min_gap_q23":int(gap.min()),"certified_top1":int(np.sum(gap>2*E)),"hashes":out}
def source():
    path=pathlib.Path(__file__).with_name("history_rls_replay.py")
    check(sha(path.read_bytes())=="ec6bc0865a47bfe2fe5bfc1bd94c023fc271b7a2a6400a6639f8e05ab680b6b4")
    return runpy.run_path(str(path))["take"]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=pathlib.Path,nargs="?")
    p.add_argument("--smoke",action="store_true")
    opts=p.parse_args()
    here=pathlib.Path(__file__).resolve().parent
    raw=(here/"history_rls_head_q23.i32").read_bytes()
    info=json.loads((here/"history_rls_head_q23.json").read_bytes())
    if opts.smoke:
        rng=np.random.default_rng(19471)
        trial=check_all([rng.normal(size=(128,96)) for i in range(3)],np.arange(128)%72,raw)
        check(trial["hashes"]==[stage["sha256"]for stage in info["held"]["stages"]])
        print("synthetic smoke passed only")
        return
    check(opts.root is not None)
    take=source()
    for part in ("dev","held"):
        xs=[];ys=[]
        for seed in ("137","311","557"):
            _,_,_,x,y=take(opts.root,seed,part)
            xs.append(x);ys.append(y)
        check(all(np.array_equal(y,ys[0])for y in ys))
        result=check_all(xs,ys[0],raw)
        previous=info[part]
        check(all(previous[k]==v for k,v in result.items()if k!="hashes"))
        check(result["hashes"]==[stage["sha256"]for stage in previous["stages"]])
        print(part,json.dumps(result,sort_keys=True))
if __name__=="__main__":main()
