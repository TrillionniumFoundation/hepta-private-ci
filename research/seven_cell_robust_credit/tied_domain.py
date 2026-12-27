"""Cover the full tied-policy integer domain, without generating new native proposals."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

from curvature_interval import BITS,W,plus,times,scale,minus,point,product,word
from curvature_offer import L,S

MODEL = "52075c9e6f0ee8e01348e46eefa0e8af8c03ec27b41731d6d081662ff5498503"
REGRESSION = "37ef52db191f298738fae1050183af1eeb6b4f9e399e81ebded2427c7a66e47d"
FIT = "1086459783417fa7909ad771cce55c27241c3a338c718dbe21e7a9edfb157a09"
TRAIN = "a9a92d69a3a0f197110b61412fadac4ebad9169485ee4f612eed1ccb164ab6a1"
FUTURE = "eab7c22fc8687d26ee6e75bf631562f778560f74e8216c428a77ecf85dec1478"
STATES = (0,1)
SEEDS = tuple(range(276001,276025))


def require(ok):
    if not ok:
        raise ValueError("tied interval coverage")


def pin(path,digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest()==digest)
    return data


def encoded(data):
    return (json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def affine(x,y):
    a,b = word(x),word(y)
    require((a+b)%2==0)
    return (a+b)//2,(b-a)//2


def segment(pair,lo,hi):
    a,b = pair
    u,v = a+product(b,lo),a+product(b,hi)
    return (v,u) if b<0 else (u,v)


def prepare(w):
    r = [affine(*row) for row in w["reward"]]
    # Saved binary64 transition columns and initial entries are independent.
    # Do not enforce an exact 1-p replacement for their rounded complements.
    q = [[affine(a,b) for a,b in zip(*row,strict=True)] for row in w["transition"]]
    return r,q,list(map(word,w["initial"])),list(map(word,w["terminal"])),word(w["beta"]),word(w["gamma"])


def estimate(rows,lo,hi):
    total = slope = (0,0)
    for r,q,prior,terminal,beta,gamma in rows:
        c = [segment(t,lo,hi) for t in r]
        p = [[segment(t,lo,hi) for t in row] for row in q]
        v = [point(v0) for v0 in terminal]
        d = [(0,0),(0,0)]
        for _ in range(10):
            next_v,next_d = [],[]
            for j in STATES:
                row = p[j]
                z = plus(times(row[0],v[0]),times(row[1],v[1]))
                tmp = plus(scale(q[j][0][1],v[0]),scale(q[j][1][1],v[1]))
                dz = plus(tmp,plus(times(row[0],d[0]),times(row[1],d[1])))
                k = plus(point(beta),scale(2*gamma,z))
                next_d.append(plus(point(r[j][1]),times(k,dz)))
                next_v.append(plus(c[j],times(z,plus(point(beta),scale(gamma,z)))))
            v,d = next_v,next_d
        for j in STATES:
            total = plus(total,scale(prior[j],v[j]))
            slope = plus(slope,scale(prior[j],d[j]))
    return total,slope


def cover(data,observed):
    rows = list(map(prepare,data))
    unit = W*len(rows)
    values = {}
    def value(x):
        if x not in values:
            values[x] = estimate(rows,x,x)[0]
        return values[x]
    def sign(a):
        return 1 if a[0]>0 else -1 if a[1]<0 else 0
    checks = sha256()
    pieces = []
    count = 0
    exact_edges = 0
    pending = [(-L,L)]
    while pending:
        lo,hi = pending.pop()
        count += 1
        require(count<=16384 and -L<=lo<hi<=L)
        _,slope = estimate(rows,lo,hi)
        direction = sign(slope)
        if not direction and hi-lo>1:
            mid = (lo+hi)//2
            pending.extend([(mid,hi),(lo,mid)])
            continue
        if not direction:
            exact_edges += 1
            direction = sign(minus(value(hi),value(lo)))
        require(direction!=0)
        checks.update(encoded([lo,hi,*slope,direction]))
        if pieces:
            require(pieces[-1][1]==lo)
        if pieces and pieces[-1][-1]==direction:
            pieces[-1][1] = hi
        else:
            pieces.append([lo,hi,direction])
    require(pieces[0][0]==-L and pieces[-1][1]==L and sum(v-u for u,v,_ in pieces)==2*L)
    peaks = {hi if s>0 else lo for lo,hi,s in pieces}
    best = max(peaks,key=lambda x:value(x)[0])
    require(all(value(best)[0]>value(x)[1] for x in peaks if x!=best))
    gap = minus(value(best),value(observed)) if observed!=best else (0,0)
    gain = minus(value(observed),value(0))
    require(gap[0]>=0 and sign(gain)!=0)
    return dict(worlds=len(rows),cells_checked=count,direct_edges=exact_edges,pieces=pieces,
                maximum=best,observed=observed,regret=gap,gain=gain,
                regret_upper=gap[1]/unit,gain_lower=gain[0]/unit,intervals=checks.hexdigest())


def main(root):
    path = root/"t4/source/ndu_model.py"
    pin(path,MODEL)
    spec = importlib.util.spec_from_file_location("frozen_ndu",path)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    results = json.loads(pin(root/"t6/local/RESULT.json",
                        "0ffe7e020341974bb7ba89f8a4dc41890df51503849f25adc106de9ee128c224"))
    fits = json.loads(pin(root/"t6/local/FIT_RESULTS.json",FIT))
    old = json.loads(pin(root/"t6/REGRESSION_INPUTS.json",REGRESSION))["worlds"]
    require(len(fits)==51 and len(old)==3 and S==2**32 and L==3865470566 and BITS==160)
    require(sum(f["native_calls"] for f in fits)==3120 and sum(f["candidate_proposals"] for f in fits)==1560)
    require(all(f["native_calls"]==2*f["candidate_proposals"] and
                f["accepted_proposals"]+f["rejected_proposals"]+f["unused_candidate_budget"]==48 for f in fits))
    require(all(f["parameters_q32"][0]==f["parameters_q32"][1] for f in fits))
    specs = {s:model.family(s) for s in SEEDS}
    train = {s:model.worlds(specs[s],s+17000000,12) for s in SEEDS}
    require(sha256(encoded(dict(families=specs,worlds=train,new_family_data=True))).hexdigest()==TRAIN)
    def find(seed):
        values = [f["parameters_q32"][0] for f in fits if f["seed"]==seed]
        require(len(values)==(2 if seed in SEEDS else 1) and len(set(values))==1)
        return values[0]
    reg = {s:cover(w,find(int(s))) for s,w in old.items()}
    training = {s:cover(train[s],find(s)) for s in SEEDS}
    test = {s:model.worlds(specs[s],s+51000000,32) for s in SEEDS}
    require(sha256(encoded(test)).hexdigest()==FUTURE)
    future = {s:cover(test[s],find(s)) for s in SEEDS}
    for v in results["new_family_results"]:
        require(all(abs(entry["gain_over_initial"]-future[v["seed"]]["gain_lower"])<1e-14
                    for entry in v["arms"].values()))
    def stats(group):
        return dict(covered=len(group),maximized=sum(v["observed"]==v["maximum"] for v in group.values()),
                    monotone=sum(len(v["pieces"])==1 for v in group.values()),
                    adverse=sum(v["gain"][1]<0 for v in group.values()),
                    cells_checked=sum(v["cells_checked"] for v in group.values()),
                    direct_edges=sum(v["direct_edges"] for v in group.values()))
    return dict(bits=BITS,points=2*L+1,regression=reg,training=training,assessment=future,
                summary={k:stats(v) for k,v in zip(("regression","training","assessment"),
                                                 (reg,training,future),strict=True)})


if __name__=="__main__":
    sys.stdout.buffer.write(encoded(main(Path(sys.argv[1]))))
