"""Verify the 21 historical RLS archives from fixed Git objects. No pickle loads."""
import io,json,math,pathlib,hashlib,tarfile,sys,os,argparse
os.environ["OPENBLAS_NUM_THREADS"]="1"
os.environ["CUDA_VISIBLE_DEVICES"]=""
import numpy as np
FILES=[[443,"557-quad-32.tar","027ac9ab891e20bafef1de079953b325a1dea5c4",8540160],[4034,"137-quad-32.tar","16d8ce84f484c45dbd12f044d5a02c144e7812f3",8499200],[4061,"basis-parent-311.tar","170630c661eab3bfa3781576a47c93c59017aec0",6205440],[4311,"basis-parent-137.tar","1890c242a54b4f96446828edbe8d947e2af9ebed",6205440],[7798,"557-ce-4.tar","2c8a4d7b2415a39b06718bf099f7e709421360ce",8632320],[8725,"557-ce-1.tar","31c9e99ead508f46baa1837a925ef944f7b408e8",8601600],[9017,"137-ce-1.tar","336ba54cd7b7b126cfd90dec76f598a03b524f6e",8601600],[9169,"557-ce-32.tar","34408cbbedf2535d5bd9af4fb2f74bd651c59f69",8529920],[15794,"557-quad-1.tar","5ab63b8f4c2a7380a635cc4deb00f7f91a8a9394",8468480],[17378,"311-quad-4.tar","638e048828c5cb39707f461aa26c835fdfec9992",8468480],[19234,"557-quad-4.tar","6e3cd5e089a16352fa619704c60d3b5bd6d4040d",8529920],[20618,"311-quad-32.tar","7668d9cc8c2132bb7e2d06d2167754466ff69d40",8499200],[23832,"137-ce-32.tar","88815c8bee3ade45167697f546bc41e6fc8749fe",8488960],[28146,"311-ce-4.tar","a0d0242f412ba208da69f5595ab1dcd431072851",8591360],[33854,"basis-parent-557.tar","c1b6a7549bce70b17ae8d2ff8c8093f6f25e6a94",6205440],[36178,"137-quad-4.tar","cedd548eea4f2a012cff69049c9474eff2b68279",8488960],[39060,"311-ce-32.tar","df00df4154e51ce81f2ff4320bedb9a472a37c41",8488960],[40624,"311-quad-1.tar","e7d8e45f3b2f271e1e4356e8f57887a92b57e76d",8417280],[41147,"137-quad-1.tar","eb1b67ebd8ce6dcaf54ca47b62f7c6f7a59b47cc",8458240],[43655,"137-ce-4.tar","f99781bfa62e5eb296177926ce0bc5f8d7cf170c",8632320],[43679,"311-ce-1.tar","f9b5bdba360c0eb26f59bf37ee808428fec97e62",8611840]]
def check(ok,msg="verification"):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def parts(x):
    d={};size=0
    with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
        for r in t:
            if r.isdir():continue
            k=pathlib.PurePosixPath(r.name).name
            size+=r.size
            check(r.isfile()and not r.sparse and k not in d and len(d)<32 and 0<=r.size<=5000000 and size<=10000000)
            if k=="parent.pt":continue
            d[k]=t.extractfile(r).read(r.size+1)
            check(len(d[k])==r.size)
    return d
def arrays(b):
    with np.load(io.BytesIO(b),allow_pickle=False)as f:
        out={k:f[k]for k in f.files}
    for v in out.values():
        check(v.dtype.str in ("<f4","<f8","<i8","<U15"))
        if v.dtype.kind!="U":check(np.isfinite(v).all())
    return out
def unit(x):return x/np.linalg.norm(x,axis=1,keepdims=True)
def inspect(rows,root):
    source={i:(name,oid,n)for i,name,oid,n in FILES}
    check(len(rows)==len(source)==21 and {r["i"]for r in rows}==set(source))
    def read(r):
        name,oid,n=source[r["i"]]
        p=root/oid
        if not p.exists():
            p=(root/"matched_mu32"if name.endswith("-32.tar")else root)/name
        check(p.is_file()and not p.is_symlink()and p.stat().st_size==n)
        x=p.read_bytes()
        check(len(x)==n==r["n"] and sha(x)==r["sha"] and hashlib.sha1(("blob %d\0"%n).encode()+x).hexdigest()==oid==r["oid"])
        return parts(x)
    parents={}
    for row in rows:
        if row["family"]!="basis_shared":continue
        name=source[row["i"]][0]
        seed=int(name.split("-")[-1].split(".")[0])
        d=read(row)
        b=arrays(d["basis.npz"]);h=arrays(d["held.npz"])
        for k in ("W0","text"):check(np.array_equal(b[k],h[k]))
        check(h["held"].shape==(1311,96)and b["train"].shape==(4984,96)and b["dev"].shape==(1147,96))
        parents[seed]=h
    check(set(parents)=={137,311,557})
    total=0;worst=0
    for item in rows:
        if item["family"]=="basis_shared":continue
        check(item["family"]=="archived_scores")
        d=read(item);h=parents[item["seed"]]
        y=h["held_y"];g=y//6
        check(len(d)==18 and len(item["data"])==18)
        for j,(s,budget,changed,drift,*bins)in enumerate(item["data"]):
            check(s==j//3 and budget==(8,32,128)[j%3])
            if j%3==0:
                r=json.loads(d[f"stage{s}.json"])
                check(r["stage"]==s and r["owner_seed"]==item["seed"]and r["arm"]==item["arm"])
                b=d[f"stage{s}.npz"]
                check(sha(b)==r["archive_sha256"])
                w=arrays(b)
                z=arrays(d[f"held{s}.npz"])
                target=np.where(g<=s,6*g+(y+1)%6,y)
                check(np.array_equal(z["ids"],h["held_ids"])and np.array_equal(z["original_y"],y)and np.array_equal(z["edited_y"],target))
            rec=r["records"][str(budget)]
            M=w["W"+str(budget)].astype(float)
            scores=z["scores"+str(budget)]
            check(M.shape==(96,256)and scores.shape==(1311,72))
            check(int(np.sum(M!=h["W0"]))==changed==rec["changed"])
            delta=np.linalg.norm(M-h["W0"])
            check(abs(delta-drift)<1e-8 and abs(rec["frobenius_delta"]-delta)<1e-8)
            top=scores.argmax(1)==target
            check([int(np.sum(top&mask))for mask in [g==s,g<s,g>=6,(g>s)&(g<6)]]==bins)
            # Independent full matrix replay, stronger than the nine sampled V8 cells.
            logits=12*(unit(h["held"]@M)@unit(h["text"]@M).T)
            err=float(np.max(abs(scores-logits)))
            check(err<1e-4)
            worst=max(worst,err);total+=scores.size
    return {"passed":len(rows),"full_logit_count":total,"max_abs_error":worst}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=pathlib.Path)
    opts=p.parse_args()
    data=json.loads(pathlib.Path(__file__).with_name("history_rls_archives.json").read_bytes())
    print(json.dumps(inspect(data,opts.root),sort_keys=True))
