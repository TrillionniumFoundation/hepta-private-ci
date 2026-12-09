"""Independent raw data, finite policy fitting and physically delivered editing audit."""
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



scales={"image":255,"audio":32767,"video":255}
import csv
root=Path(sys.argv[1])/"actual"
raw=Path(sys.argv[2])
out=Path(sys.argv[3])
assert not out.exists()
assert digest(raw)=="bfb2ae45939de10897b2b81e643c6b250e6fa571e11e5f68f6c6996c4fcb0e13"
allfiles=read(root/"ALL_FILES.json")
assert set(allfiles)=={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}-{"ALL_FILES.json"}
for n,v in allfiles.items():
    assert (root/n).stat().st_size==v["bytes"] and digest(root/n)==v["sha256"]
with tarfile.open(raw) as t:
    metadata=json.load(t.extractfile("INDEX.json"))
    names=[r["stem"] for r in metadata]
    assert len(names)==len(set(names))==11
    truth={}
    for row in metadata:
        n=row["stem"];by=t.extractfile(n+".npz").read()
        assert hashlib.sha256(by).hexdigest()==row["input_digest"]
        with np.load(io.BytesIO(by)) as a,np.load(root/"memory"/(n+".npz")) as kept:
            source=a["video"][[1,4]]
            waveforms=a["audio"][[1,4]]
            pcm=np.rint(waveforms*32767).astype("<i2")
            assert np.array_equal(source,kept["source_video"]) and np.array_equal(source,kept["stored_video"])
            assert np.array_equal(kept["source_audio"],waveforms) and np.array_equal(kept["stored_pcm"],pcm)
            assert np.array_equal(kept["source_mask"],a["audio_mask"][[1,4]])
            assert np.max(abs(pcm.astype(float)/32767-waveforms))<=.5/32767+2e-16
        for j in (0,1):
            b=1-j
            target={"image":source[j,0],"video":np.r_[source[j,:2],source[b,:2]],"audio":np.r_[pcm[j,:512],pcm[b,:512]],"text":np.array([2+j,2+b])}
            truth[n,j]=target
            for folder in ("targets","available-operators"):
                dat=verify_bundle(root/folder/n/str(j))
                assert all(np.array_equal(target[k],dat[k]) for k in target)
off={n:kernel(truth[n,0],truth[n,1]) for n in names}
paths=read(root/"PATHS.json")
ind={(v["arm"],v["clip"],v["order"],v["role"],v["rep"]):j for j,v in enumerate(paths)}
assert len(ind)==len(paths)==264
feat=np.load(root/"TWO_SLOT_STATES.npz")["states"]
assert feat.shape==(264,4,32)
for k,path in enumerate(paths):
    assert np.array_equal((feat[k,0]+2*feat[k,1])/3,feat[k,2])
    assert path["left_sha"]!=path["right_sha"] and [e["action"] for e in path["transitions"]]==["shared","text"]
    for i,v in enumerate(path["transitions"]):
        addr=f'hepta.grid.two-slot.edit.v1|{path["role"]}|{path["clip_index"]}|{path["rep"]}|{i}'
        assert v["seed"]==int.from_bytes(hashlib.sha256(addr.encode()).digest()[:8],"big")>>1
fits=read(root/"POLICIES.json");assert len(fits)==33
peak=0.; nr=0;decisions={}
for row in fits:
    rule=row["policy"];held=row["heldout"];f=row["model"];arm="linear_position" if rule=="learned_position" else "mean"
    keys=[(n,j,r) for n in names if n!=held for j in (0,1) for r in range(3)]
    assert row["training_rows"]==[list(k) for k in keys]
    risk=np.array([[1/(1+(1. if j==a else off[n])-.008) for a in (0,1)] for n,j,r in keys])
    assert np.max(abs(risk-np.array(row["fit_moments_for_actions"])))<1e-15
    candidates=f["registered_candidates"];nr+=len(candidates)
    assert [x["value"] for x in candidates[:2]]==[0,1]
    score=np.zeros(60)
    if rule=="best_fixed_schedule":
        assert len(candidates)==2
    else:
        X=np.stack([feat[ind[arm,n,j,"FIT",r],3] for n,j,r in keys])
        labs=np.asarray([j for n,j,r in keys])
        a,b=X[labs==0],X[labs==1];m=(a.mean(0)+b.mean(0))/2
        centered=np.vstack([a-a.mean(0),b-b.mean(0)])
        lambdas,q=np.linalg.eigh(centered.T@centered/60)
        w=q@((q.T@(a.mean(0)-b.mean(0)))/(lambdas+.01))
        diff=float(max(np.max(abs(w-f["direction"])),np.max(abs(m-f["midpoint"]))))
        assert diff<2e-10;peak=max(peak,diff)
        wf=np.array(f["direction"]);mf=np.array(f["midpoint"])
        score=np.array([float((x-mf)@wf) for x in X])
        ordered=sorted(set(score))
        expect=list(dict.fromkeys([0.]+[(a+b)/2 for a,b in zip(ordered[:-1],ordered[1:])]))
        assert [c["threshold"] for c in candidates[2:]]==expect
    vals=[]
    for c in candidates:
        acts=[c["value"]]*60 if c["kind"]=="constant" else (score<c["threshold"]).astype(int)
        w=math.fsum(risk[i,j] for i,j in enumerate(acts))/60
        assert abs(w-c["moment"])<1e-15
        vals.append(w)
    assert vals[f["selected_index"]]<=min(vals)+1e-15 and candidates[f["selected_index"]]==f["selected"]
    v=f["selected"]
    for j in (0,1):
        for r in range(3):
            if v["kind"]=="constant":
                act=v["value"]
            else:
                x=feat[ind[arm,held,j,"TEST",r],3]
                act=int(float((x-np.array(f["midpoint"]))@np.array(f["direction"]))<v["threshold"])
            decisions[rule,held,j,r]=act
rows=read(root/"DELIVERIES.json")
recv=defaultdict(list)
assert len(rows)==264
for v in rows:
    p,n,j,r=v["policy"],v["clip"],v["order"],v["rep"]
    choice=j if p=="public_grammar" else decisions[p,n,j,r]
    assert choice==v["chosen"]
    folder=root/"delivered"/p/n/str(j)/str(r)
    obs=verify_bundle(folder)
    assert {f.stem:digest(f) for f in folder.iterdir()}==v["media_sha"]
    assert all(np.array_equal(obs[m],truth[n,choice][m]) for m in obs)
    matches={m:bool(np.array_equal(obs[m],truth[n,j][m])) for m in obs}
    assert matches==v["exact_modalities"] and all(matches.values())==v["all_exact"]
    k=kernel(obs,truth[n,j])
    assert abs(k-v["quality"])<1e-15
    cost=8 if p.startswith("learned") else 6
    assert cost==v["cost_units"] and abs(1/(1+k-.001*cost)-v["actual_price_W"])<1e-15
    assert abs(1/(1+k-.008)-v["matched_W"])<1e-15
    recv[p].append((n,j,r,choice,k,cost))
reports=read(root/"RESULT.json")["summaries"];result={}
for p,vals in recv.items():
    assert len(set((n,j,r) for n,j,r,d,k,c in vals))==66
    U=66/math.fsum(1/(1+k-.008) for n,j,r,d,k,c in vals)
    A=66/math.fsum(1/(1+k-.001*c) for n,j,r,d,k,c in vals)
    assert abs(U-reports[p]["matched_U"])<1e-14 and abs(A-reports[p]["actual_price_U"])<1e-14
    result[p]={"correct":sum(j==d for n,j,r,d,k,c in vals),"matched_U":U,"actual_price_U":A}
out.mkdir()
review=dict(status="complete",original_files_hashed=len(allfiles),clip_canonical_sources=11,
    original_two_full_public_windows_checked=22,reference_or_operator_bundles_read=44,
    true_fused_paths_checked=264,finite_candidate_moments_recomputed=nr,fisher_folds_recomputed=22,
    optimal_constant_folds_recomputed=11,heldout_bundles_reopened=264,
    actual_media_reread=1056,auxiliary_media_reread=176,max_independent_direction_error=peak,
    counts_and_utilities=result,no_neural_execution=True)
(out/"REVIEW.json").write_text(json.dumps(review,indent=2,sort_keys=True)+"\n")
with (out/"BY_CLIP.csv").open("w") as f:
    writer=csv.writer(f);writer.writerow(["policy","heldout","correct_of_six","matched_U","actual_price_U"])
    for p,vals in recv.items():
        for n in names:
            z=[r for r in vals if r[0]==n]
            writer.writerow([p,n,sum(r[1]==r[3] for r in z),6/math.fsum(1/(1+r[4]-.008) for r in z),6/math.fsum(1/(1+r[4]-.001*r[5]) for r in z)])
print(json.dumps(review))
