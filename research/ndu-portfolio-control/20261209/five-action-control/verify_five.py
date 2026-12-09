"""Read delivered media and original prefixes. No neural/model imports or forward calls."""
import hashlib
import io
import json
import math
import re
import sys
import tarfile
import wave
from fractions import Fraction as F
from pathlib import Path

import numpy as np
import torch
from PIL import Image


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def decode(path):
    with Image.open(path/"image.png") as image:
        assert image.mode=="RGB" and image.format=="PNG"
        still=np.asarray(image).copy().transpose(2,0,1)
    with Image.open(path/"video.apng") as movie:
        frames=[]
        for i in range(movie.n_frames):
            movie.seek(i)
            ticks=F(movie.info["duration"])/120
            assert ticks.denominator==1 and 1 <= ticks <= 4
            frames.extend([np.array(movie.convert("RGB")).transpose(2,0,1)]*int(ticks))
        assert len(frames)==4
    with wave.open(str(path/"audio.wav"),"rb") as wav:
        assert (wav.getnframes(),wav.getsampwidth(),wav.getnchannels(),wav.getframerate())==(1024,2,1,2048)
        audio=np.frombuffer(wav.readframes(1024),dtype="<i2").copy()
    labels=re.fullmatch(r"action=(\d+);sound=(\d+)\n",(path/"text.txt").read_text())
    assert labels is not None
    return {"text":np.array([int(x) for x in labels.groups()]),"audio":audio,"image":still,"video":np.stack(frames)}


from decimal import Decimal, localcontext, ROUND_HALF_EVEN


SCALE = 10**15


def independent_kernel(rows):
    """Recover physical squared distances in integer units before taking exponentials."""
    tokens=np.stack([y["text"] for y in rows])
    mismatch=(tokens[:,None,:]!=tokens[None,:,:]).sum(axis=2)
    parts=[(mismatch,1)]
    for name,scale in (("image",255),("video",255),("audio",32767)):
        v=np.stack([y[name].reshape(-1) for y in rows]).astype(np.float64)
        # Each product and every possible intermediate sum has magnitude below
        # 2**53, so these dot products are exactly Representable as integers.
        assert np.max(np.abs(v))**2*v.shape[1]<2**52
        dots=v@v.T
        diag=np.diag(dots)
        squared=(diag[:,None]+diag[None,:]-2*dots).astype(np.int64)
        assert np.min(squared)>=0
        parts.append((squared,v.shape[1]*scale*scale))
    den=math.lcm(*(n for _,n in parts))
    coeff=[den//n for _,n in parts]
    K=np.empty((len(rows),len(rows)),dtype=np.int64)
    with localcontext() as ctx:
        ctx.prec=50
        for i in range(len(rows)):
            for j in range(i+1):
                d=sum(int(arr[i,j])*c for (arr,_),c in zip(parts,coeff,strict=True))
                value=Decimal(d)/Decimal(den)
                total=sum((-value*rate).exp() for rate in (Decimal(50),Decimal(50)/9,Decimal(1)/2))
                K[i,j]=K[j,i]=int((total*SCALE/3).to_integral_value(rounding=ROUND_HALF_EVEN))
    return K


def verify(study,data,out):
    root=study/"originals"
    out.mkdir(exist_ok=False)
    collection=read(root/"COLLECTION.json")
    inventory=read(root/"ORIGINALS.json")
    assert sha(root/"ORIGINALS.json")==collection["index_sha"]
    assert {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}==set(inventory)|{"COLLECTION.json","ORIGINALS.json"}
    for n,pin in inventory.items():
        f=root/n
        assert f.stat().st_size==pin["bytes"] and sha(f)==pin["sha256"]
    target=decode(data/"templates/config-000/media")
    results={}
    for fold,N in (("fit",96),("test",128)):
        model=read(root/f"{fold}-MODEL.json")
        rows=[]
        groups=[[] for _ in range(10)]
        for j in range(N):
            prefix=set()
            for a,name in enumerate(model["actions"]):
                d=root/fold/f"prefix-{j:03d}"/name
                path=read(d/"PATH.json")
                assert path["history_word"][0][0]=="shared" and path["history_word"][1][0]==name
                assert path["service_account"]["spent_service_credits"]==(145 if a==0 else 130)
                for step in (0,1):
                    original=torch.load(d/f"CORE-{step:02d}.pt",weights_only=True,map_location="cpu")
                    event=int(original["after_state"]["core"][0]["event"][0,0].item())
                    assert event==path["history_word"][step][1]
                b=path["history_word"][0][1]
                assert b==model["bits"][j]
                prefix.add(sha(d/"CORE-00.pt"))
                rows.append(decode(d/"media"))
                groups[5*b+a].append(len(rows)-1)
            assert len(prefix)==1
        K=independent_kernel(rows+[target])
        np.save(out/f"{fold}-KERNEL-SCALED.npy",K,allow_pickle=False)
        replay=np.load(root/f"{fold}-JOINT_KERNEL.npy",allow_pickle=False)
        kernel_max=float(np.max(abs(replay-K.astype(np.float64)/SCALE)))
        assert kernel_max<5e-14
        p=[F(model["bits"].count(b),N) for b in (0,1)]
        dq=np.zeros((10,10),dtype=object)
        dm,dz=[],[]
        for i,group in enumerate(groups):
            for j,others in enumerate(groups):
                subtotal=sum(int(x) for x in K[np.ix_(group,others)].sum(axis=1,dtype=np.int64))
                q=F(subtotal,SCALE*N*N)
                dq[i,j]=abs(q-F(str(model["gram"][i][j])))
            kt=[int(K[k,-1]) for k in group]
            dm.append(abs(F(sum(kt),SCALE*N)-F(str(model["target"][i]))))
            z=sum(F(SCALE,SCALE+k) for k in kt)/len(kt)
            dz.append(abs(z-F(str(model["child"][i//5][i%5]))))
        # All exact per-kernel errors <= 1e-15 after the 50-digit Decimal
        # operations and final nearest rounding. Derivatives of 1/(1+k) and
        # both g's are at most one on the nonnegative domains used here.
        eps=F(1,SCALE)
        er=3*eps+sum(max(dq[5*b:5*b+5,5*c:5*c+5].flat) for b in (0,1) for c in (0,1))
        er+=2*sum(max(dm[5*b:5*b+5]) for b in (0,1))
        ew=eps+sum(p[b]*max(dz[5*b:5*b+5]) for b in (0,1))
        results[fold]={"N":N,"core_packets":N*10,"physical_media":N*20,"paired_prefixes":N,
                      "unique_symmetric_kernel_entries":len(K)*(len(K)+1)//2,
                      "kernel_array_sha256":sha(out/f"{fold}-KERNEL-SCALED.npy"),
                      "max_displayed_kernel_abs_difference":kernel_max,
                      "uniform_R_error_upper":math.nextafter(float(er),math.inf),
                      "uniform_W_error_upper":math.nextafter(float(ew),math.inf),
                      "uniform_J_error_upper":math.nextafter(float(er+ew),math.inf)}
        print(fold,results[fold],flush=True)
    result=dict(full_original_payloads=len(inventory),original_bytes=sum(v["bytes"] for v in inventory.values()),
                collection_sha256=sha(root/"COLLECTION.json"),results=results)
    (out/"REVIEW.json").write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    verify(*(Path(p) for p in sys.argv[1:]))
