"""Frozen E2 rollout features with the original joint law and target mask."""
import inspect
import json
import math
from pathlib import Path
import tarfile
from typing import NamedTuple

import numpy as np
import torch
from suffix_inputs import normalize, sha, ARCHIVE, check
from model import InitialStatePortfolio, PATHS, root_loss, feature_loss
from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients


LANG = ("en-US", "fr-FR", "it-IT", "de-DE")
C = 0.02
L2 = 0.001
TOL = 2e-6
WIDTH = 6
SEEDS = (2801, 2802, 2803)
PINS = {
    InitialStatePortfolio: "524ca1199a8e190e3b02030d2f411d7ac315d85baa948c441400adb0de0a32fb",
    affine_coefficients: "ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26",
    normalize: "c5e7207ab25259f3d44576f28045a038947f4492401fdab6b5f637a58b3e8544",
}


def vector(line):
    return np.r_[np.bincount(list(line), minlength=29)/len(line), math.log(len(line))]


def choose(rows):
    seen = set()
    order = sorted(rows, key=lambda i: (sha(f"e2-fixed-readout/{i}".encode()), i))
    result = []
    for part, size in (("train", 64), ("dev", 32)):
        chosen = []
        for i in order:
            split, _, seq = rows[i]
            if split != part or min(map(len, seq)) < 16 or any(s in seen for s in seq):
                continue
            check(len(seq)==4, "translation coverage")
            seen.update(seq)
            chosen.append(i)
            if len(chosen)==size:
                break
        check(len(chosen)==size, "small split")
        result.append(chosen)
    return result


def normalize_bank(x):
    center = x[:64].mean(axis=0)
    centered = x - center
    rms = np.sqrt((centered[:64]**2).mean(axis=(0,2), keepdims=True))
    check((rms>0).all() and np.isfinite(x).all(), "RMS")
    return centered/rms


def load(archive):
    for obj,pin in PINS.items():
        check(sha(Path(inspect.getfile(obj)).read_bytes())==pin, "source")
    check(sha(Path(archive).read_bytes())==ARCHIVE, "archive")
    rows = {}
    with tarfile.open(archive, mode="r:gz") as source:
        for j,lang in enumerate(LANG):
            ids = set()
            for line in source.extractfile(f"1.0/data/{lang}.jsonl"):
                v = json.loads(line)
                if v["partition"] not in ("train", "dev"):
                    continue
                i = int(v["id"])
                check(v["locale"]==lang and i not in ids, "key")
                ids.add(i)
                group,task,seq = rows.setdefault(i, (v["partition"], v["scenario"], []))
                check(group==v["partition"] and task==v["scenario"] and len(seq)==j, "parallel")
                seq.append(normalize(v["utt"]))
            check(ids==set(rows), "aligned keys")
    train,dev = choose(rows)
    x = np.array([[vector(s) for s in rows[i][2]] for i in train+dev], dtype="<f8")
    z = normalize_bank(x)
    check(z.shape==(96,4,30), "bank")
    meta = dict(counts=[len(train),len(dev)], order=LANG, archive=ARCHIVE,
                ids=sha(json.dumps([train,dev],separators=(",",":")).encode()),
                raw=sha(x.tobytes()), bank=sha(z.astype("<f8").tobytes()))
    return requests(z[:64]), requests(z[64:]), meta


def requests(z):
    return torch.from_numpy(z).repeat_interleave(4,0), torch.arange(4).repeat(len(z))


def initial(model):
    return torch.stack([torch.column_stack([h.weight, h.bias]).T for h in model.readouts]).detach()


@torch.no_grad()
def assign(model,w):
    for m,h in enumerate(model.readouts):
        h.weight.copy_(w[m,:-1].T)
        h.bias.copy_(w[m,-1])


class Cache(NamedTuple):
    x: torch.Tensor  # 4 x (requests * paths) x (width * 2 + 1)
    y: torch.Tensor
    hidden: torch.Tensor
    log_weights: torch.Tensor
    steps: torch.Tensor


@torch.no_grad()
def rollout(model,z):
    values,obs = z
    c,r = model.encode(values,obs)
    first = model.log_policy(c,r,0)
    children = [model.refine(c,r,a,0) for a in range(4)]
    law = [model.log_policy(c,t,1) for t in children]
    states = [r]+children
    logp = [first[:,0]]+[first[:,a+1]+law[a][:,0] for a in range(4)]
    for a in range(4):
        for b in range(4):
            states.append(model.refine(c,children[a],b,1))
            logp.append(first[:,a+1]+law[a][:,b+1])
    n = len(values)
    p = len(PATHS)
    z = torch.stack(states,1).reshape(n*p,4,-1).transpose(0,1)
    x = torch.cat((z,torch.ones_like(z[:,:,:1])), dim=-1).contiguous()
    y = values.transpose(0,1).repeat_interleave(p,dim=1)
    mask = 1.-torch.nn.functional.one_hot(obs,4).T.to(x.dtype)
    mask = mask.repeat_interleave(p,dim=1).unsqueeze(-1)
    masses = torch.stack(logp,1).reshape(-1)-math.log(n)
    check(abs(float(masses.exp().sum())-1.)<2e-14, "mass")
    depth = torch.tensor([len(route) for route in PATHS],dtype=x.dtype).repeat(n)
    return Cache(x,y,mask,masses,depth)


def terms(cache,w,eta):
    err = (cache.x.bmm(w)-cache.y)*cache.hidden
    costs = err.square().sum((0,2))/(3*w.shape[-1]) + C*cache.steps
    if eta==0:
        p = cache.log_weights.exp()
        return p.dot(costs), p, err
    if eta==1:
        a = cache.log_weights+costs
        return a.logsumexp(0), a.softmax(0), err
    raise ValueError("eta")


def objective(cache,w,eta):
    return terms(cache,w,eta)[0]+(L2/2)*w.square().sum()


def manual(cache,w,eta):
    unreg,p,err = terms(cache,w,eta)
    grad = cache.x.transpose(1,2).bmm(err*p[None,:,None])*(2/(3*w.shape[-1])) + L2*w
    return unreg+(L2/2)*w.square().sum(), grad, p
