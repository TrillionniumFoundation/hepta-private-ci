"""Frozen HCSN CREMA-D shared-head historical replay. CPU only.
Input is the directory containing the three pinned tar files. No pickle loads.
Optional --emit writes the actual 18 C-order little-endian fp32 heads into
a NEW directory. Old model arrays stay untouched. No result is a blind test.
"""
import argparse,hashlib,io,json,os,tarfile,pathlib
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["OMP_NUM_THREADS"]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
import numpy as np

REFS={"137":["basis-parent-137.tar","1890c242a54b4f96446828edbe8d947e2af9ebed",6205440,"012de46ecaf47d330e32b44ad8792b8189777cf58d2cd93c3156d0f9396ddb35"],"311":["basis-parent-311.tar","170630c661eab3bfa3781576a47c93c59017aec0",6205440,"341d3596e6c02d79909438912031ffa5c6ef27c6ee4234453ca64d6e7e6e16b0"],"557":["basis-parent-557.tar","c1b6a7549bce70b17ae8d2ff8c8093f6f25e6a94",6205440,"43a2a786bd26291f092e43a12e60341ae2eede5c59f9a5b3aecfb1c8d210aa74"]}
def check(ok,reason="verification"):
    if not ok:raise ValueError(reason)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def take(root,seed,part):
    name,oid,n,digest=REFS[seed]
    p=root/name
    check(not p.is_symlink()and p.is_file()and p.stat().st_size==n)
    raw=p.read_bytes()
    check(sha(raw)==digest and hashlib.sha1(("blob %d\0"%n).encode()+raw).hexdigest()==oid)
    tag="held"if part=="held"else"basis"
    out={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:")as t:
        for row in t:
            name=pathlib.PurePosixPath(row.name).name
            if name not in ("basis.npz",tag+".npz"):continue
            check(row.isfile()and not row.sparse and 0<row.size<3000000)
            payload=t.extractfile(row).read(row.size+1)
            check(len(payload)==row.size)
            with np.load(io.BytesIO(payload),allow_pickle=False)as z:
                for k in ("train","text","W0",part,part+"_y"):
                    if k in z.files:
                        a=z[k]
                        check(a.dtype.str in ("<f4","<i8")and np.isfinite(a).all())
                        if k in out:check(np.array_equal(out[k],a))
                        out[k]=a
    nrows=1311 if part=="held"else 1147
    for k,shape in zip(("train","text","W0",part,part+"_y"),[(4984,96),(72,96),(96,256),(nrows,96),(nrows,)]):
        check(out[k].shape==shape)
    check(set(out[part+"_y"])==set(range(72)))
    return [out[k].astype(np.float64)for k in ("train","text","W0",part)]+[out[part+"_y"]]

def strict_mul(a,b):
    # Match the V8 multiply/add order without fused reductions.
    c=np.zeros((len(a),b.shape[1]))
    for j in range(a.shape[1]):c+=a[:,j:j+1]*b[j:j+1]
    return c
def chol(C,Y):
    # Mirror scalar JS order for bytewise weight checks. No inversion.
    L=C.tolist()
    X=Y.tolist()
    n,m=Y.shape
    import math
    for i in range(n):
        for j in range(i+1):
            t=L[i][j]
            for k in range(j):t-=L[i][k]*L[j][k]
            L[i][j]=math.sqrt(t)if i==j else t/L[j][j]
    for i in range(n):
        for j in range(m):
            t=X[i][j]
            for k in range(i):t-=L[i][k]*X[k][j]
            X[i][j]=t/L[i][i]
    for i in reversed(range(n)):
        for j in range(m):
            t=X[i][j]
            for k in range(i+1,n):t-=L[k][i]*X[k][j]
            X[i][j]=t/L[i][i]
    return np.asarray(X)
def project(K,T,tau):
    A=strict_mul(K.T,K)
    A+=np.eye(96)*(1e-4*sum(A.diagonal().tolist())/96)
    U=chol(A,T.T)
    G=strict_mul(T,U)
    G+=np.eye(72)*(tau*sum(G.diagonal().tolist())/72)
    return chol(G,U.T).T
def fill(P,T,W,s,a=.375):
    E=strict_mul(T,W)
    target=E.copy()
    for k in range(s+1):
        sl=slice(6*k,6*k+6)
        target[sl]=np.roll(E[sl],1,axis=0)
    return (W+strict_mul(P,a*(target-E))).astype("<f4")
def unit(x):
    norms=np.linalg.norm(x,axis=1,keepdims=True)
    check(norms.min()>0)
    return x/norms
def score(X,T,W):return 12*(unit(X@W)@unit(T@W).T)
def metrics(z,y,s):
    g=y//6
    t=np.where(g<=s,6*g+(y+1)%6,y)
    loss=np.logaddexp.reduce(z,axis=1)-z[np.arange(len(y)),t]
    hit=z.argmax(1)==t
    return [[int(m.sum()),int(hit[m].sum()),float(loss[m].mean())if m.any()else 0]
            for m in (g==s,g<s,g>=6,(g>s)&(g<6))]
def stage(parent,z,y,s):
    p=metrics(parent,y,s)
    r=metrics(z,y,s)
    d=[[a[2]-b[2],(b[1]-a[1])/(a[0]or 1)]for a,b in zip(p,r)]
    passed=(d[0][0]>=.1 and(not s or d[1][0]>=.05)and d[2][0]>=-.1 and d[2][1]>=-.02)
    return {"s":s,"base":p,"edited":r,"delta":d,"pass":passed}
def replay(root,seed,part,emit):
    K,T,W,X,y=take(root,seed,part)
    P=project(K,T,.1)
    parent=score(X,T,W)
    old=sha(W.astype("<f4").tobytes())
    stages=[]
    for s in range(6):
        w=fill(P,T,W,s)
        raw=w.tobytes()
        z=score(X,T,w.astype(float))
        t=stage(parent,z,y,s)
        t.update(sha=sha(raw),changed=int(np.sum(w!=W)),drift=float(np.linalg.norm(w-W)))
        stages.append(t)
        if emit:
            with (emit/f"{seed}-stage{s}.f32").open("xb")as f:f.write(raw)
    check(sha(W.astype("<f4").tobytes())==old)
    return {"seed":int(seed),"partition":part,"tau":.1,"alpha":.375,"stages":stages}
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=pathlib.Path)
    ap.add_argument("--partition",choices=["held","dev"],default="held")
    ap.add_argument("--emit",type=pathlib.Path)
    ap.add_argument("--expect",type=pathlib.Path)
    opts=ap.parse_args()
    if opts.emit:opts.emit.mkdir(mode=0o700,exist_ok=False)
    rows=[replay(opts.root,seed,opts.partition,opts.emit)for seed in REFS]
    if opts.expect:
        expected=json.loads(opts.expect.read_bytes())["actual"]
        check(len(expected)==len(rows))
        for a,b in zip(rows,expected):
            check(a["seed"]==b["seed"]and a["partition"]==b["partition"])
            check(len(a["stages"])==len(b["stages"])==6)
            for x,y in zip(a["stages"],b["stages"]):
                check(all(x[k]==y[k]for k in ("s","sha","changed","pass")),"weight or gate")
                for k in ("base","edited","delta","drift"):
                    check(np.allclose(x[k],y[k],rtol=0,atol=2e-10),"numerical")
    print(json.dumps(rows,sort_keys=True,allow_nan=False,separators=(",",":")))
if __name__=="__main__":main()
