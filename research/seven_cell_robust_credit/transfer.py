"""Frozen identity splits, isolated fitting and pin-checked future scoring."""
from collections import Counter
import csv
import ctypes
from fractions import Fraction
from hashlib import sha1, sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from circuit import Circuit, digest, encode
from evaluate import THRESHOLDS, MAX, gain, require
from factorial import stats
from paid import write

SOURCES = (
    ("ISLR/Auto", "459c288c945b301eda52d981d1c5a120690ab01f", "origin", range(1,8), None),
    ("ISLR/Carseats", "0ff961b9dbaf6a4980deff5f68d4c1ac9c4d3457", "Sales", (2,3,4,5,6,8,9), 8),
    ("ISLR/College", "e83af175da4c94bdfa24addc48cd2364a47802fb", "Private", range(2,19), None),
    ("ISLR/Hitters", "73195a4b1ca5175c3cf09786c6554778ecd8e53f", "League", (*range(1,14),16,17,18), None),
    ("Stat2Data/Diamonds", "d862dfa99df209d56f68ccb3c6ccdb8a4c063ffc", "Clarity", (1,4,5), None),
    ("datasets/airquality", "4d09b4489e44c323e44a75c2af9187cb2ca631eb", "Ozone", range(2,7), 40),
)
WEIGHTS = (0,2,8,32)
ARMS = ("never","always","parent","protected","combined","local","by_vote","pool","outer")
BASE = ARMS.index("combined")
OFFSET = 69632
HERE = Path(__file__).resolve().parent


def source(folder, index):
    name, pin, target, selected, threshold = SOURCES[index]
    raw = (folder/(name+".csv")).read_bytes()
    require(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==pin, "catalog mismatch")
    fields, *data = csv.reader(raw.decode().splitlines())
    j = fields.index(target)
    require(j not in selected, "target in features")
    rows = {}
    missing = duplicates = 0
    for row in data:
        if any(row[k] in ("","NA") for k in (*selected,j)):
            missing += 1
            continue
        x = tuple(float(row[k]) for k in selected)
        if x in rows:
            duplicates += 1
            continue
        rows[x] = row[j] if threshold is None else str(int(float(row[j])>threshold))
    x = np.asarray(list(rows))
    y = np.asarray(list(rows.values()))
    require(np.isfinite(x).all() and len(y)>=40, "nonfinite")
    order = np.random.default_rng(958450+100*index).permutation(len(y))
    r,a,b = [len(y)*p//100 for p in (35,55,75)]
    meta = dict(raw=sha256(raw).hexdigest(), identity=sha256(order.astype("<i8").tobytes()).hexdigest(),
                inputs=[fields[k] for k in selected], target=target, missing=missing, duplicates=duplicates,
                lengths=[r,a-r,b-a,len(y)-b])
    return x[order], y[order], (r,a,b), meta


def view(x,y,sizes,index,seed):
    r,a,b = sizes
    fields = np.random.default_rng(1000000+100*index+seed).permutation(x.shape[1])
    z = x[:,fields]
    z = z-z[:r].min(0)
    span = z[:r].max(0)
    z = np.divide(z,span,out=np.zeros_like(z), where=span>0)
    # Class IDs only use the reference labels. An unknown class can never win.
    known = {label:i for i,label in enumerate(sorted(set(y[:r])))}
    labels = np.asarray([known.get(label,len(known)) for label in y])
    return np.floor(0.5+255*np.clip(z,0,1)).astype("u1"), labels, r,a,b


def score(rows, mask):
    return gain([row[:4] for row in rows],mask)


def combine(api, own, others, weight):
    n,w,l = own[:3]
    m,p,q = others[:3]
    s, t = 16*(w-l)-n, 16*(p-q)-m
    bit = api.call("pool_credit", s+OFFSET,t+OFFSET,m,weight)
    reference = Fraction(s)+weight*Fraction(t-8,m+8)
    require(bit==int(reference>0), "independent signed calculation")
    return bit


def mix(api, data, weight):
    groups = data.reshape(8,4,5).sum(1)
    total = 0
    for i,row in enumerate(data):
        bit = combine(api, row.tolist(), (groups[i//4]-row).tolist(), weight)
        total |= bit<<i
    return total


def policies(api, packed, ab):
    a,b = ab
    parent,_,protected = api.select(*packed)
    union = a+b
    net = union.tolist()
    merged = max(THRESHOLDS, key=lambda mask:score(net,mask))
    by_vote = 0
    for i,(n,w,l,*_) in enumerate(union.reshape(8,4,5).sum(1).tolist()):
        by_vote |= (15*int(16*(w-l)>n))<<(4*i)
    arms = [mix(api,a,h) for h in WEIGHTS]
    select = max(range(4),key=lambda j:score(b.tolist(),arms[j]))
    all_fit = [mix(api,union,h) for h in WEIGHTS]
    require(all_fit[0]==sum(int(16*(w-l)>n)<<i for i,(n,w,l,*_) in enumerate(net)), "local")
    masks = [0,2**32-1,parent,protected,merged,all_fit[0],by_vote,all_fit[2],all_fit[select]]
    return [masks,WEIGHTS[select]]


def load_api(artifacts, kernel):
    api = Circuit(artifacts)
    f = ctypes.CDLL(str(kernel.resolve())).pool_credit
    f.argtypes = [ctypes.c_uint64]*4
    f.restype = ctypes.c_uint64
    for arg in range(4):
        invalid = [0]*4
        invalid[arg] = (131073 if arg<2 else 4097)
        require(f(*invalid)==MAX, "invalid domain")
    for s,t,m,w in product((-69632,-1,0,1,61440),(-69632,-1,0,8,61440),(0,1,4096),(0,2,8,32,4096)):
        require(f(OFFSET+s,OFFSET+t,m,w)==int(s*(m+8)+w*(t-8)>0), "ABI")
    api.ops["pool_credit"]=f
    return api


def fit(root, artifacts, kernel, out):
    api = load_api(artifacts,kernel)
    metadata = {}
    decisions = []
    for i,(name,*_) in enumerate(SOURCES):
        x,y,sizes,metadata[name] = source(root,i)
        b = sizes[-1]
        # All fitted quantities and training stats see only this prefix.
        for seed in range(32):
            subset = view(x[:b],y[:b],sizes,i,seed)
            for metric in (0,1):
                packed, counts, _ = stats(api,subset,metric)
                require(not counts[2].any(), "future row in fit")
                decisions.append(policies(api,packed[:2],counts[:2]))
    write(out,encode(decisions))
    return dict(artifact=digest(kernel), code=digest(Path(__file__)), hia=digest(HERE/"pool_credit.hepta"),
                data=metadata, policy=digest(out), actions=len(decisions), arms=ARMS,
                tuned=Counter(t for _,t in decisions), calls=api.calls, libraries=api.libs)


def test(root,artifacts,path,lock):
    pin = json.loads(lock.read_bytes())
    api = Circuit(artifacts)
    require(digest(Path(__file__))==pin["code"] and digest(path)==pin["policy"]
            and api.libs==pin["libraries"] and list(ARMS)==pin["arms"], "pre-scoring lock")
    decisions = iter(json.loads(path.read_bytes()))
    scores = {}
    for i,(name,*_) in enumerate(SOURCES):
        x,y,sizes,meta = source(root,i)
        require(meta==pin["data"][name], "identities")
        totals = {key:[0,0,0] for key in ARMS}
        for seed in range(32):
            raw = view(x,y,sizes,i,seed)
            for metric in (0,1):
                masks,_ = next(decisions)
                _, counts, _ = stats(api,raw,metric)
                c = counts[2].tolist()
                for arm,mask in zip(ARMS,masks,strict=True):
                    correct = sum(hit+(w-l)*(mask>>g&1) for g,(_,w,l,hit,_) in enumerate(c))
                    paid = sum(n*(mask>>g&1) for g,(n,*_) in enumerate(c))
                    net = 16*correct-paid
                    require(net==score(c,mask)+16*sum(row[3] for row in c), "cost")
                    totals[arm] = [a+b for a,b in zip(totals[arm],(correct,paid,net),strict=True)]
        scores[name]=dict(exposures=meta["lengths"][-1]*64, totals=totals)
    require(next(decisions,None) is None, "extra policies")
    result = {}
    for arm in ARMS:
        delta = [Fraction(row["totals"][arm][2]-row["totals"][ARMS[BASE]][2],row["exposures"])
                 for row in scores.values()]
        total = sum(delta)
        p = sum(sum(d*s for d,s in zip(delta,signs,strict=True))>=total
                for signs in product((-1,1),repeat=len(delta)))/2**len(delta)
        win = sum(d>0 for d in delta)
        result[arm] = dict(mean=float(total/len(delta)),low=float(min(delta)),win=win,
                           loss=sum(d<0 for d in delta), p=p, passes=total>0 and win>=5 and min(delta)>=Fraction(-1,50),
                           raw=sum(row["totals"][arm][2]-row["totals"][ARMS[BASE]][2] for row in scores.values()))
    return dict(sources=scores, summary=result, pin=digest(lock),
                unique=sum(item["lengths"][-1] for item in pin["data"].values()))


if __name__=="__main__":
    run = {"fit":fit,"test":test}[sys.argv[1]]
    print(json.dumps(run(*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
