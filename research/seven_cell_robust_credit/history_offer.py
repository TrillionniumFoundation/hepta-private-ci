"""Finite adaptation game. All deployment choices precede release of the test panels."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import time

import numpy as np

S = 2**32
L = 3865470566
U = 2**17
GRID = np.array(list(product((-L,-S//16,0,S//16,L),repeat=2)),dtype=np.int64)
ZERO = 12
G = 4
N = 4096


def check(ok):
    if not ok:
        raise ValueError("split comparison")


def packed(array):
    return np.ascontiguousarray(array,dtype="<i8").tobytes()


def inputs(n,seed,gen,section):
    # Stable latent common and contrast preferences. The common/contrast noise
    # scales stay fixed within a lineage, while each generation shifts both means.
    rng = np.random.Generator(np.random.PCG64(seed))
    def draw(b,s=1,w=1):
        return rng.integers(-b,b+1,size=(n,w,s),dtype=np.int64)
    group = np.arange(n).reshape(n,1,1)%4
    common = draw(22)
    contrast = draw(22)
    base = draw(40,2)
    center = 512+draw(144,2)
    delta = draw(136,2)
    gamma = np.where(np.arange(n).reshape(n,1,1)%8<4,-0.125,0.125)
    rng = np.random.Generator(np.random.PCG64(seed+100+gen))
    common += draw(4)
    contrast += draw(4)
    rng = np.random.Generator(np.random.PCG64(seed+500+gen*10+section))
    w = (12,12,32,32)[section]
    ec = np.where(group<2,draw(56,1,w),draw(10,1,w))
    ed = np.where(group%2==0,draw(56,1,w),draw(10,1,w))
    p = common+ec+(contrast+ed)*np.array([1,-1])+draw(3,2,w)
    r = base+draw(16,2,w)
    q = center+draw(60,2,w)
    d = delta+draw(36,2,w)
    terminal = draw(112,2,w)
    prior = 512+draw(320,1,w)
    check(np.min(q-abs(d))>=0 and np.max(q+abs(d))<=1024)
    return [x[:,None,:,:]/1024 for x in (r,p,q,d,terminal,prior)]+[gamma[:,None,:,:]]


def panel(data,cuda):
    if cuda:
        import torch
        def cast(a):
            return torch.as_tensor(a,dtype=torch.float64,device="cuda")
    else:
        def cast(a):
            return a
    x = cast(GRID[None,:,None,:]/S)
    r,p,q,d,v,prior,gamma = map(cast,data)
    prob,reward = q+d*x,r+p*x
    for _ in range(10):
        z = v[...,1:2]+prob*(v[...,0:1]-v[...,1:2])
        v = reward+z*(0.625+gamma*z)
    result = (v[...,1]+prior[...,0]*(v[...,0]-v[...,1]))*U
    rounded = result.round()
    margin = abs(abs(result-rounded)-0.5).min()
    check(float(margin)>=0)
    if cuda:
        check(rounded.is_cuda)
        rounded = rounded.cpu().numpy()
    check(np.max(abs(rounded))<=U)
    return rounded.astype(np.int64)


def trial(seed, cuda=False):
    # Generate A/B reductions independently using NumPy or device binary64.
    train, assessment, frozen = sha256(), sha256(), sha256()
    def evaluate(g, section):
        y = panel(inputs(N, seed, g, section), cuda)
        (train if section < 2 else assessment).update(packed(y))
        return y.sum(2)
    hist = np.zeros((N, 25), dtype=np.int64)
    d = np.zeros(N, dtype=np.int64)
    s = np.zeros(N, dtype=np.int64)
    weight = np.full(N, 2, dtype=np.int64)
    parent = np.full((7, N), ZERO, dtype=np.int64)
    ids = np.arange(N)
    paths, swaps = [], []
    for g in range(4):
        a, b = evaluate(g, 0), evaluate(g, 1)
        y = a + b
        def pick(p, w, robust=False, require_b=False, history=True):
            av = a - a[ids, p, None]
            bv = b - b[ids, p, None]
            scores = 2*np.minimum(av, bv) if robust else av + bv
            z = scores * np.asarray(w, dtype=np.int64).reshape(-1, 1)
            if history:
                z += hist - hist[ids, p, None]
            if require_b:
                z = np.where(bv > 0, z, 0)
            j = z.argmax(1)
            return np.where((bv[ids, j] > 0) & (z[ids, j] > 0), j, p)
        made = np.stack([pick(p, w, j == 3, j in (4, 5), j != 5)
                         for j, (p, w) in enumerate(zip(parent, [2,1,3,2,2,1,weight]))])
        frozen.update(weight.astype("u1").tobytes())
        frozen.update(made.astype("u1").tobytes())
        if g >= 2:
            cross = np.stack([pick(p,w) for p in (prior, parent[-1]) for w in (preceding,weight)])
            check(np.array_equal(cross[-1], made[-1]))
            swaps.append(cross)
            frozen.update(cross.astype("u1").tobytes())
        preceding = weight.copy()
        noise = ((a - b - (a-b)[:, ZERO, None])**2).sum(1)
        now = y - y[:, ZERO, None]
        if g in (1, 2):
            d += ((now - lag)**2).sum(1)
            s += noise + last_noise
            check(max(d.max(),s.max()) <= 2**53)
            w = 1 + (2 * (g+2) * np.maximum(0, d-s) + s) // (2*np.maximum(1, s))
            weight = np.where(s == 0, 2, np.minimum(8, w))
        last_noise, lag = noise, now
        prior, parent = parent[-1], made
        paths.append(made)
        hist += y
    commit = frozen.hexdigest()
    r = evaluate(0, 3)
    c = np.stack([evaluate(g, 2) for g in range(4)])
    def score(j):
        v = np.stack([c[g, ids, paths[g][j]] for g in range(4)])
        return [int(v.sum()), int(r[ids, paths[-1][j]].sum()), int((v < c[:,:,ZERO]).sum())]
    diff = []
    for g, rows in enumerate(swaps):
        for j in (0, 2):
            delta = c[g+2,ids,rows[j+1]]-c[g+2,ids,rows[j]]
            diff.append([int(delta.sum()), int((delta**2).sum())])
    return dict(seed=seed, train=train.hexdigest(), assessment=assessment.hexdigest(),
                decisions=commit, results=[score(i) for i in range(7)], swaps=diff)


if __name__ == "__main__":
    import torch
    check(torch.cuda.is_available() and "T4" in torch.cuda.get_device_name())
    torch.cuda.reset_peak_memory_stats()
    start = time.monotonic_ns()
    report = [trial(seed, True) for seed in (7131151, 9217743)]
    torch.cuda.synchronize()
    peak = torch.cuda.max_memory_allocated()
    check(peak > 0)
    receipt = dict(result=report, gpu=torch.cuda.get_device_name(), torch=str(torch.__version__),
                   cuda=str(torch.version.cuda), numpy=np.__version__, wall_ns=time.monotonic_ns()-start,
                   peak_gpu_bytes=peak)
    with Path("history_device.json").open("x", encoding="utf-8") as out:
        out.write(json.dumps(receipt, sort_keys=True, allow_nan=False)+"\n")
