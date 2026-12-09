"""Arithmetic and media audit of the frozen word-order study; no Hepta or Torch import."""
from collections import Counter, defaultdict
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys
import tarfile
import wave

import numpy as np
from PIL import Image


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verify_bundle(path):
    assert {v.name for v in path.iterdir()}=={"image.png","video.apng","audio.wav","text.txt"}
    with Image.open(path/"image.png") as image:
        assert image.format=="PNG" and image.mode=="RGB" and image.n_frames==1
        img=np.asarray(image).transpose(2,0,1).copy()
    with Image.open(path/"video.apng") as media:
        assert media.format=="PNG"
        video=[]
        for frame in range(media.n_frames):
            media.seek(frame)
            count=round(media.info["duration"]/120)
            assert count>0 and media.info["duration"]==120*count
            video.extend([np.asarray(media.convert("RGB")).transpose(2,0,1).copy()]*count)
        assert len(video)==4
    with wave.open(str(path/"audio.wav"),"rb") as stream:
        fmt=stream.getparams()
        assert fmt.nchannels==1 and fmt.sampwidth==2 and fmt.nframes==1024 and fmt.framerate==2048 and fmt.comptype=="NONE"
        audio=np.frombuffer(stream.readframes(1024),dtype="<i2")
    match=re.fullmatch(r"action=(\d+);sound=(\d+)\n",(path/"text.txt").read_text())
    assert match
    return {"image":img,"audio":audio,"video":np.stack(video),"text":np.array(list(map(int,match.groups())))}


def kernel(left,right):
    d=sum(float(np.mean(np.square((left[m].astype(float)-right[m].astype(float))/a))) for m,a in scales.items())
    d+=sum(int(x!=y) for x,y in zip(left["text"],right["text"],strict=True))
    return math.fsum(math.exp(-d/(2*b*b)) for b in [.1,.3,1])/3


def vectorize(obs):
    fields=[]
    for key in scales:
        a=obs[key].reshape(-1).astype(float)
        if key=="audio":
            fields.extend(.5*(np.log1p(a/32768)-np.log1p(-a/32768)))
        else:
            fields.extend(np.log((a+.5)/(255.5-a)))
    for k,n in enumerate([63,17]):
        fields.extend(6. if j==obs["text"][k] else -6. for j in range(n))
    return np.array(fields)


scales={"image":255,"audio":32767,"video":255}
root=Path(sys.argv[1]); archive=Path(sys.argv[2]); out=Path(sys.argv[3])
assert not out.exists()
r=root/"study"
result=read(r/"RESULT.json")
assert result["status"]=="complete"
inv=read(root/"DELIVERABLE.json")
assert len(inv)==sum(p.is_file() for p in root.rglob("*"))-1
for p,v in inv.items():
    f=root/p
    assert f.stat().st_size==v["bytes"] and digest(f)==v["sha256"]
assert digest(archive)=="bfb2ae45939de10897b2b81e643c6b250e6fa571e11e5f68f6c6996c4fcb0e13"
with tarfile.open(archive) as tar:
    meta=json.load(tar.extractfile("INDEX.json")); assert len(meta)==11
    stems=[x["stem"] for x in meta]
    src={}
    for ix in meta:
        b=tar.extractfile(ix["stem"]+".npz").read()
        assert hashlib.sha256(b).hexdigest()==ix["input_digest"]
        with np.load(io.BytesIO(b),allow_pickle=False) as n:
            src[ix["stem"]]=(n["audio"].copy(),n["video"].copy())
true={}
for stem in stems:
    a,v=src[stem]
    for order in range(2):
        x,y=(1,4) if order==0 else (4,1)
        real=verify_bundle(r/"targets"/stem/str(order))
        assert np.array_equal(real["image"],v[x,0])
        assert np.array_equal(real["video"],np.r_[v[x,:2],v[y,:2]])
        assert np.array_equal(real["audio"],np.rint(32767*np.r_[a[x,:512],a[y,:512]]).astype("int16"))
        assert list(real["text"])==([2,3] if order==0 else [3,2])
        true[stem,order]=real
paths=read(r/"PATHS.json"); fits=read(r/"FITS.json"); details=read(r/"DELIVERIES.json")
with np.load(r/"FEATURES.npz") as dat:
    features=dat["stopped"].copy();base=dat["base"].copy();contexts=dat["context"].copy()
idx={(v["arm"],v["clip"],v["order"],v["role"],v["rep"]):i for i,v in enumerate(paths)}
assert len(idx)==len(paths)==264 and features.shape==(264,32) and contexts.shape==(264,32) and base.shape==(264,4944)
assert all(len(x["transitions"])==2 and [y["action"] for y in x["transitions"]]==["shared","text"] for x in paths)
original=read(root/"legacy/PARITY.json")
assert len(original)==22
for v in paths:
    for j,t in enumerate(v["transitions"]):
        expected=int.from_bytes(hashlib.sha256(f"hepta.grid.order.v1|{v['role']}|{v['clip_index']}|{v['rep']}|core-{j}".encode()).digest()[:8],"big")>>1
        assert t["seed"]==expected
    if v["arm"]=="mean" and v["role"]=="TEST" and v["rep"]==0:
        before=original[f"{v['clip_index']}/{v['order']}"]
        assert {k:v[k] for k in before}==before
pair_geometry={}
for arm in ("mean","linear_position"):
    pre=[];post=[]
    for stem in stems:
        for role in ("FIT","TEST"):
            for rep in range(3):
                ix0=idx[arm,stem,0,role,rep];ix1=idx[arm,stem,1,role,rep]
                pre.append(float(np.max(np.abs(contexts[ix0]-contexts[ix1]))))
                post.append(float(np.max(np.abs(features[ix0]-features[ix1]))))
    pair_geometry[arm]={"pairs":len(pre),"context_nonzero":sum(x>0 for x in pre),"post_nonzero":sum(x>0 for x in post),
                        "context_range":[min(pre),max(pre)],"post_range":[min(post),max(post)]}
with np.load(r/"ADJUSTED_LOGITS.npz") as every:
    before_projection=every["raw_before_projection"].copy(); used=every["sampled_logits"].copy()
assert before_projection.shape==(132,4944) and np.all(np.clip(before_projection,-20,20)==used)
rowsby={(v["arm"],v["clip"],v["order"],v["rep"]):i for i,v in enumerate(details)}
assert len(rowsby)==132
mx=0.
for f in fits:
    arm,stem=f["arm"],f["heldout"]
    cases=[(a,o,p) for a in stems if a!=stem for o in range(2) for p in range(3)]
    assert f["fit_case_ids"]==[list(c) for c in cases]
    loc=[idx[arm,a,o,"FIT",p] for a,o,p in cases]
    x=features[loc]; mean=np.mean(x,axis=0); scale=np.sqrt(np.mean((x-mean)**2,axis=0))+1e-8
    x=np.column_stack([np.ones(60),(x-mean)/scale])
    y=np.stack([vectorize(true[a,o]) for a,o,p in cases])-base[loc]
    # Solve through the 60x60 data Gram; the producer solved the 33x33 feature Gram.
    w=x.T@np.linalg.solve(x@x.T+6*np.eye(60),y)
    path=r/"fits"/arm/stem/"HEAD.npz"
    assert digest(path)==f["head_sha"]
    with np.load(path) as data:
        assert np.array_equal(mean,data["feature_mean"]) and np.array_equal(scale,data["feature_scale"])
        err=float(np.max(abs(w-data["coefficients"])))
        assert err<1e-10,err
        mx=max(mx,err)
    for o in range(2):
        for p in range(3):
            k=idx[arm,stem,o,"TEST",p]; j=rowsby[arm,stem,o,p]
            guess=base[k]+np.r_[1,(features[k]-mean)/scale]@w
            err=float(np.max(abs(guess-before_projection[j])))
            assert err<5e-10,err
            mx=max(mx,err)
scores=defaultdict(list);pop=defaultdict(list);rows=[]
for v in details:
    arm,stem,o,p=[v[k] for k in ("arm","clip","order","rep")]
    media=r/"deliveries"/arm/stem/f"order-{o}"/f"sample-{p}"
    dec=verify_bundle(media)
    assert {x.stem:digest(x) for x in media.iterdir()}==v["media"]
    t,other=true[stem,o],true[stem,1-o]
    delta={}
    for m,scale in scales.items():
        d=[np.linalg.norm((dec[m].astype(float)-g[m].astype(float)).ravel()/scale)**2/dec[m].size for g in [t,other]]
        assert abs(d[0]-v[m]["correct_mse"])<1e-12 and abs(d[1]-v[m]["reverse_mse"])<1e-12
        # Compare original sum of integer squares, excluding numerical ties from false wins.
        ai=dec[m].astype("int64")
        z=[int(np.sum((ai-k[m].astype("int64"))**2)) for k in (t,other)]
        delta[m]=(z[1]-z[0])/(scale*scale*ai.size)
        win=(delta[m]>0)+.5*(delta[m]==0)
        assert win==v[m]["win"]
    x=sum(delta.values()); pw=(x>0)+.5*(x==0)
    tc=bool(np.array_equal(dec["text"],t["text"]))
    assert tc==v["text_correct"] and pw==v["physical_win"]
    assert (tc and all(x>0 for x in delta.values()))==v["all_correct"]
    assert abs(kernel(dec,t)-v["target_kernel"])<1e-12
    pop[arm,stem,o].append(dec)
    rows.append({"arm":arm,"clip":stem,"order":o,"rep":p,"text":tc,"physical":pw,**{m:float(y>0)+.5*float(y==0) for m,y in delta.items()}})
for r0 in read(r/"JOINT_SCORES.json"):
    arm,stem,o=r0["arm"],r0["clip"],r0["order"]
    vals=pop[arm,stem,o]
    assert len(vals)==3
    d=1+sum(kernel(vals[i],vals[j]) for i in range(3) for j in range(i))/3-2*sum(kernel(v,true[stem,o]) for v in vals)/3
    assert abs(d-r0["mmd2"])<1e-13
    scores[arm].append(d)
assert len(scores)==2 and all(len(v)==22 for v in scores.values())
out.mkdir()
(out/"REVIEW.json").write_text(json.dumps({"success":True,"original_files_hashed":len(inv),"reconstructed_targets":22,
    "legacy_parity_hepta_paths":22,"model_fit_recomputed":22,"paired_geometry":pair_geometry,
    "complete_case_count":132,"delivered_files_read":528,"joint_mmd_cells":44,
    "max_ridge_and_prediction_abs_error":mx,"means":{k:float(np.mean(v)) for k,v in scores.items()},
    "no_model_or_autograd_execution":True,"scope":"recomputed retained post-core regression and byte-level task scoring; no second neural or PRNG/autograd execution"},indent=2)+'\n')
(out/"CASES.json").write_text(json.dumps(rows,sort_keys=True,indent=2)+'\n')
print((out/"REVIEW.json").read_text())
