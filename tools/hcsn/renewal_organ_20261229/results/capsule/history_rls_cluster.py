"""Paired cluster diagnostics only. Only aggregate results are printed."""
import os,pathlib,io,sys,tarfile,json,hashlib,runpy
os.environ["CUDA_VISIBLE_DEVICES"]=""
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np
def sha(b):return hashlib.sha256(b).hexdigest()
def check(x):
    if not x:raise ValueError("verification")
def run(root):
    p=pathlib.Path(__file__).with_name("history_rls_replay.py")
    check(sha(p.read_bytes())=="ec6bc0865a47bfe2fe5bfc1bd94c023fc271b7a2a6400a6639f8e05ab680b6b4")
    code=runpy.run_path(str(p))
    draws=np.random.default_rng(83573).integers(16,size=(4000,16))
    packed=(draws[:,::2]+16*draws[:,1::2]).astype("u1")
    moments=np.zeros((6,5,16,4))
    ordered=None
    for seed in ("137","311","557"):
        K,T,W,X,y=code["take"](root,seed,"held")
        name,oid,n,digest=code["REFS"][seed]
        raw=(root/name).read_bytes()
        check(sha(raw)==digest and len(raw)==n)
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:")as tf:
            chosen=[r for r in tf if r.isfile()and pathlib.PurePosixPath(r.name).name=="held.npz"]
            check(len(chosen)==1)
            with np.load(io.BytesIO(tf.extractfile(chosen[0]).read()),allow_pickle=False)as z:
                ids=z["held_ids"]
        if ordered is None:ordered=ids
        else:check(np.array_equal(ordered,ids))
        groups,idx=np.unique([str(v).split("_")[0]for v in ids],return_inverse=True)
        check(len(groups)==16)
        P=code["project"](K,T,.1)
        def logp(v):return v-np.logaddexp.reduce(v,axis=1)[:,None]
        z0=logp(code["score"](X,T,W));g=y//6
        for s in range(6):
            Z=code["fill"](P,T,W,s).astype(float)
            z=logp(code["score"](X,T,Z))
            t=np.where(g<=s,6*g+(y+1)%6,y)
            nll=(z-z0)[np.arange(len(t)),t]
            hit=(z.argmax(1)==t).astype(float)-(z0.argmax(1)==t).astype(float)
            kl=np.sum(np.exp(z0)*(z0-z),axis=1)
            a=np.stack([np.ones(len(t)),nll,hit,kl],axis=1)
            for j,m in enumerate([g==s,g<s,g>=6,(g>s)&(g<6),g>=0]):
                np.add.at(moments[s,j],idx[m],a[m])
    valid=np.ones(4000,dtype=bool)
    summary=[]
    for s in range(6):
        rows=[]
        for j in range(5):
            v=moments[s,j]
            cnt,nll,top,kl=v.sum(0)
            if not cnt:
                rows.append(None)
                continue
            b=v[draws].sum(1)
            check(b[:,0].min()>0)
            r=b[:,1:]/b[:,:1]
            if j==0:valid&=r[:,0]>=.10
            if j==1:valid&=r[:,0]>=.05
            if j==2:valid&=(r[:,0]>=-.10)&(r[:,1]>=-.02)
            values=np.column_stack(([nll/cnt,top/cnt,kl/cnt],np.quantile(r,[.025,.975],axis=0).T))
            rows.append({"clips":int(cnt//3),"values":values.tolist()})
        summary.append(rows)
    return dict(resamples=4000,seed=83573,draw_bytes_sha256=sha(packed.tobytes()),groups=16,
                all_stage_pooled_gate_resamples=int(valid.sum()),stages=summary)
if __name__=="__main__":
    result=run(pathlib.Path(sys.argv[1]))
    saved=json.loads(pathlib.Path(__file__).with_name("history_rls_cluster.json").read_bytes())
    for k in result:
        if k!="stages":check(result[k]==saved[k])
    for rr,tt in zip(result["stages"],saved["stages"]):
        for a,b in zip(rr,tt):
            if a is None:check(b is None)
            else:check(a["clips"]==b["clips"]and np.allclose(a["values"],b["values"],atol=2e-10,rtol=0))
    print(json.dumps(result,sort_keys=True))
