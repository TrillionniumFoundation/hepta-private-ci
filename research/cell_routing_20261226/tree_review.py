"""Independent audit from literal histories, flat counts and row weights."""
import hashlib
import json
import math
from pathlib import Path
import sys
import zlib
import numpy as np


def valid(ok,item):
    if not ok:
        raise ValueError(item)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def independent_fit(data):
    # Build every suffix as a literal byte string. Only its longest context
    # gets the target. No rolling bit keys or subtracting cumulative buffers.
    table = {b"":0}
    assigned = []
    for line in data:
        for pos,char in enumerate(line+b"\x1d"):
            name = line[max(0,pos-6):pos]
            assigned.append((table.setdefault(name,len(table)),char))
    for name in list(table):
        while len(name)>1:
            name = name[1:]
            table.setdefault(name,len(table))
    n = len(table)
    exclusive = np.zeros((n,30),np.int64)
    for i,y in assigned:
        exclusive[i,y] += 1
    cumulative = exclusive.copy()
    a = exclusive.sum(axis=1).astype(float)+8.
    b = exclusive.astype(float)
    edge = [(table[k],table[k[1:]]) for k in sorted(table,key=lambda z:(-len(z),z)) if k]
    for i,p in edge:
        cumulative[p] += cumulative[i]
        a[p] += 8.-64./a[i]
        b[p] += b[i]*(8./a[i])
    b[0] += 8./30
    b[0] /= a[0]
    top = np.empty_like(b)
    top[0] = (cumulative[0]+8./30)/(cumulative[0].sum()+8.)
    for i,p in reversed(edge):
        b[i] = (b[i]+8.*b[p])/a[i]
        top[i] = (cumulative[i]+8.*top[p])/(8.+cumulative[i].sum())
    for w in (top,b):
        valid(w.min()>0 and abs(w.sum(axis=1)-1).max()<1e-11,"probability")
    # Independently assemble each edge contribution to stationarity.
    g = exclusive.sum(axis=1)[:,None]*b-exclusive
    g[0] += 8*(b[0]-1/30)
    for i,p in edge:
        tmp = 8*(b[i]-b[p])
        g[i] += tmp
        g[p] -= tmp
    err = abs(g).max()
    valid(err<1e-8,"not stationary")
    return table,top,b,dict(nodes=n,events=len(assigned),gradient_max=float(err))


def lookup(table,h):
    while h not in table:
        h = h[1:]
    return table[h]


def recalc(data,models,which):
    w = np.ones((len(data),3))
    sums = np.zeros((len(data),5))
    lengths = np.array([len(s)+1 for s in data])
    # Unnormalized likelihoods, rescaled by the largest member. The
    # mixture used for scoring is a ratio of two sums, without a helper.
    def step(loc,h):
        pred = []
        for row in models:
            ids = [lookup(row[0],s) for s in h]
            pred.append(row[which][ids])
        pred = np.stack(pred,axis=1)
        return pred,(w[loc,:,None]*pred).sum(1)/w[loc].sum(1)[:,None]

    def roll(loc,model,token):
        u = w[loc]*model[np.arange(len(loc)),:,token]
        w[loc] = u/u.max(1)[:,None]

    for j in range(int(lengths.max())):
        loc, = np.nonzero(lengths>j)
        history = [data[i][max(0,j-6):j] for i in loc]
        y = np.array([data[i][j] if j<len(data[i]) else 29 for i in loc])
        if j==8:
            prefix = w.copy()
        model,p = step(loc,history)
        sums[loc,0] -= np.log(p[np.arange(len(loc)),y])
        sums[loc,2] += p.argmax(1)==y
        p[np.arange(len(loc)),y] -= 1
        sums[loc,1] += np.sum(p**2,axis=1)
        roll(loc,model,y)
    sums[:,:3] /= lengths[:,None]
    w[:] = prefix
    history = [s[2:8] for s in data]
    loc = np.arange(len(data))
    generated = np.full((8,len(data)),29,np.uint8)
    live = np.ones(len(data),bool)
    for j in range(8):
        model,p = step(loc,history)
        token = p.argmax(1)
        generated[j,live] = token[live]
        live &= token!=29
        roll(loc,model,token)
        history = [s[1:]+bytes([z]) for s,z in zip(history,token)]
    targets = np.array([list(s[8:16]) for s in data])
    hit = generated.T==targets
    sums[:,3] = hit.sum(1)/8
    sums[:,4] = hit.sum(1)==8
    return sums.reshape(-1,6,5),digest(generated.tobytes())


def audit(folder,panel,measurements,reference):
    panel = Path(panel).read_bytes()
    reference = Path(reference).read_bytes()
    valid(digest(panel)=="8e9301af6a9d5057db1d25ad7ae7f0824ccf336a7878af7b038e0c323425a50f" and
          digest(reference)=="e13c9fd26355d35940e0bab3a70e0267b24882a1d3daa49c6a0280514d625946","identity")
    baseline = json.loads(reference)
    panel = json.loads(panel)
    models = []
    seen = set()
    for lang in ("en-US","fr-FR","it-IT"):
        data = zlib.decompress((Path(folder)/(lang+".train")).read_bytes()).split(b"\xff")
        valid(len(set(data))==len(data)==8192,"input")
        models.append(independent_fit(data))
        seen.update(data)
    texts = []
    mask = []
    for _,s,row in panel:
        v = [bytes.fromhex(z) for z in row]
        valid(len(v)==6 and min(map(len,v))>=16 and seen.isdisjoint(v),"overlap")
        seen.update(v)
        texts.extend(v)
        mask.append(s in ("calendar","transport","cooking"))
    meta = json.loads((Path(measurements)/"run.json").read_bytes())
    summary = dict(nodes=[x[-1] for x in models],max_continuous_error={},discrete_differences={},
                   generated_stream_identical={},bound_errors={})
    values = []
    for i,tag in enumerate(("topdown","joint8"),1):
        est,stream = recalc(texts,models,i)
        obj, = [r for r in meta["records"] if r["size"]==8192 and r["arm"]==tag]
        saved = (Path(measurements)/("8192-"+tag+".bin")).read_bytes()
        valid(digest(saved)==obj["score_digest"],"score data")
        old = np.frombuffer(saved,dtype="<f8").reshape(est.shape)
        summary["max_continuous_error"][tag] = float(abs(est[:,:,:2]-old[:,:,:2]).max())
        summary["discrete_differences"][tag] = np.count_nonzero(est[:,:,2:]!=old[:,:,2:],axis=(0,1)).tolist()
        summary["generated_stream_identical"][tag] = stream==obj["free_digest"]
        values.append(est)
    delta = values[1]-values[0]
    for j,key in enumerate(("seen_represented","seen_withheld","unseen_represented","unseen_withheld")):
        z = delta[np.array(mask)==bool(j%2),3*(j//2):3*(1+j//2),:2].mean(1)
        n = len(z)
        rng = np.random.Generator(np.random.PCG64(528630+j))
        avg = []
        for _ in range(20480):
            weights = np.bincount(rng.integers(n,size=n),minlength=n)
            avg.append((weights@z)/n)
        u = np.partition(np.asarray(avg),20351,axis=0)[20351]
        summary["bound_errors"][key] = float(max(abs(u-np.asarray(baseline["contrasts"][key]["upper"]))))
    summary["losses_verified"] = (max(summary["max_continuous_error"].values())<1e-10 and
                                  max(summary["bound_errors"].values())<1e-10)
    return summary


if __name__=="__main__":
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,allow_nan=False))
