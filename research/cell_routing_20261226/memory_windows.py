"""Prefix tests keep sources, private per-window data and repeated seeds paired."""
from hashlib import sha256

import numpy as np
import torch

from memory_fit import check,losses,fused

LAGS = (0,32,128,256)
TYPES = ("correct","wrong","absent")


def groups(chapters,main,manifest):
    possible = []
    for j,row in chapters.items():
        for i in range(0,len(row)-384,385):
            possible.append((sha256(f"2961:{j}:{i}".encode()).digest(),j,i))
    possible.sort()
    check(len(possible)==manifest["candidates"]>129,"candidates")
    cases = {}
    for name,chunk in (("original",possible[:128]),("remaining",possible[128:])):
        w = np.stack([chapters[j][i:i+385] for _,j,i in chunk]).astype(np.int64)
        if name=="original":
            check(np.array_equal(w,main),"identity")
        cases[name] = w,np.array([j for _,j,i in chunk])
    return cases


def count_predictions(bank,windows,alpha):
    preds = []
    for v in range(3):
        prefix = [windows[:,:64],np.roll(windows[:,:64],1,axis=0),windows[:,:0]][v]
        p = []
        for a,b in zip(prefix,windows[:,64:],strict=True):
            seq = np.concatenate([a,b]).astype(np.uint8).tobytes()
            plain = bank.block(seq,alpha)
            cleared = bank.block(seq,alpha,len(a)) if len(a) else plain
            p.append(np.column_stack((plain[-320:],cleared[-320:,1])))
        preds.append(np.stack(p))
    cube = np.stack(preds)
    check(cube.shape==(3,len(windows),320,3),"shape")
    for i in (0,2):
        check(np.all(cube[:,:,4:,i]==cube[2:3,:,4:,i]),"prefix-free beyond five")
    return [cube[:,:,:,i] for i in range(3)]


@torch.no_grad()
def neural_predictions(model,windows):
    out = []
    wrong = np.roll(windows[:,:64],1,axis=0)
    for start in range(0,len(windows),8):
        w = torch.from_numpy(windows[start:start+8])
        correct = model(w[:,:64])["state"]
        other = model(torch.from_numpy(wrong[start:start+8]))["state"]
        x,y = w[:,64:-1],w[:,65:]
        pred = (model(x,correct)["logits"],model(x,other)["logits"],model(x)["logits"])
        out.append(torch.stack([losses(q,y).double() for q in pred],dim=0))
    return np.exp(-torch.cat(out,dim=1).numpy())


def delta(a,ids):
    per = [a[ids!=j].mean() for j in np.unique(ids)]
    return [float(a.mean()),int((a>0).sum()),int((a<0).sum()),float(min(per)),float(max(per))]


def stats(p,ids):
    check(p.shape==(3,len(ids),320) and np.all((p>0)&(p<=1)) and len(np.unique(ids))>1,"loss")
    data = np.stack([-np.log(p[:,:,lag:lag+64]).mean(axis=2) for lag in LAGS])
    lag_rows = []
    for a in data:
        lag_rows.append([float(a[0].mean()),*delta(a[1]-a[0],ids),*delta(a[2]-a[0],ids)])
    return lag_rows,data


def validate(data,previous):
    error = 0.
    for lag,r,a in zip(LAGS,previous,data,strict=True):
        check(lag==r["lag"] and len(r["cases"])==128,"lag")
        ref = np.array([[x[k] for x in r["cases"]] for k in TYPES])
        diff = float(np.abs(ref-a).max())
        error = max(error,diff)
    check(error<2.e-7,"replay")
    return error
