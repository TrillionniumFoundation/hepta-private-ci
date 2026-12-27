"""Fit in the span of 30 fixed visible training phrases. No evaluation examples in training."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns as clock
import zlib

import numpy as np

from desk_cell import WIRING,bp,collect,direct,pick
from desk_languages import OBS,TEXT,stamp
from desk_panel import COLORS,TEACHERS,VISIBLE,body,digest,episodes,require
from desk_trial import NAMES as COHORTS,accepted,streams
from open_decoder import BASE
from open_tasks import extract,normalized

LOCK = {
    "desk_s_raw.json": "54fe3031a1441f3e675dc23bb4e66abc3b6d52a3f37074a6d6f00f1275419ef4",
    "desk_s_chat.json": "24bd5f9cd5dc953aa51acf3597136628e0868725bae9b68276ace297e405d49d",
    "desk_q_raw.json": "730524726d424431268c64cfd82f8280a50975e41accbaca7aeb6a5bccf1f2e8",
    "desk_q_chat.json": "df45a98a4b8668da8748cac6510cd4eeafe773cca598f6b59f338e7dfe5265df",
    "desk_m_raw.json": "155ec0df385bd58f0157715d8e7666c561dec3f92e713362b000fec612808d5f",
    "desk_m_chat.json": "89822e7f39393094b11fc105e58c376387749b815617360a8aae5c3e817e41c2"
}
CONFIGS = ("raw","center","rank")


def feature(pinned,root=BASE):
    registry = stamp()
    matrices = {}
    metadata = {}
    decisions = {}
    for k in TEACHERS:
        for mode in ("raw","chat"):
            name = f"desk_{k}_{mode}.json"
            raw = (root/name).read_bytes()
            if pinned:
                require(sha256(raw).hexdigest()==LOCK[name],"observation change")
            doc = json.loads(raw)
            p,a = doc["profile"],doc["basis"]
            require(p["key"]==k and p["mode"]==mode and p["program"]==registry and
                    len(p["checks"])==6 and all(d<.001 for j,n,d in p["checks"]),"feature source")
            b = zlib.decompress(base64.b64decode(a["matrix"],validate=True))
            require(sha256(b).hexdigest()==a["hash"] and len(b)==120*30*8,"inner products")
            z = np.frombuffer(b,dtype="<f8").reshape(120,30)
            require(np.array_equal(z[:30],z[:30].T) and np.max(np.abs(z))<16.0000001,"symmetric")
            matrices[mode+"_"+k] = z
            metadata[mode+"_"+k] = [a["width"],a["hash"],p["tokens"],p["ns"],p["kernel_ns"]]
            if mode=="chat":
                decisions[k] = np.asarray(list(map(int,p["decisions"])),dtype=int)
    terms = [extract(t) for t in TEXT]
    vocab = sorted(set().union(*terms[:30]))
    text = normalized([[w in row for w in vocab] for row in terms])[:,:-1]
    matrices["text"] = text@text[:30].T
    for mode in ("raw","chat"):
        total = sum(matrices[mode+"_"+k] for k in TEACHERS)
        matrices[mode+"_three"] = total/3
        matrices[mode+"_four"] = (total+matrices["text"])/4
    return matrices,decisions,metadata


def space(K):
    w,b = np.linalg.eigh(K[:30])
    require(w[0]>-1e-9 and w[-1]>0,"positive kernel")
    use = w>1e-9
    a = b[:,use]
    # Sign lock for the shared BP initialization. Different numerical backends can vary.
    for j in range(a.shape[1]):
        if a[np.argmax(np.abs(a[:,j])),j]<0:
            a[:,j]*=-1
    x = (K@a)/np.sqrt(w[use])[None,:]
    error = float(np.max(np.abs(x@x[:30].T-K)))
    require(error<1e-8 and np.isfinite(x).all(),"span error")
    return np.column_stack([x,np.ones(len(x))]),[int(use.sum()),error]


def indices(rule,visible):
    return np.array([TEXT.index(row[1+WIRING[rule][COLORS.index(row[0])]]) for row in visible])


def samples(mode,origin=BASE):
    flags,policies = streams(origin,mode)
    paths = list(episodes("train"))
    metadata = json.loads((origin/f"desk_{mode}_learning.json").read_bytes())["models"]
    for name in COHORTS:
        training = list(accepted(paths,flags,policies,name))
        require(digest(training)==metadata[name]["source"],"same demonstrations")
        rule = metadata[name]["learning"]["forward"]["chosen"]
        ids = indices(rule,VISIBLE[:240])
        count,value = collect(training)
        n = np.zeros(30,dtype=int)
        r = np.zeros((30,5),dtype=int)
        np.add.at(n,ids,count)
        np.add.at(r,ids,value)
        require(n.sum()==r.sum()==metadata[name]["examples"],"multiplicity")
        yield name,rule,n,r


def readout(K,x,n,r):
    # Work directly with the original kernel as well as its lower-dimensional realization.
    ids = np.flatnonzero(n)
    need = K[:,ids]+1
    h = need[ids]+np.diag(4/n[ids])
    y = r[ids]/n[ids,None]
    score = need@np.linalg.solve(h,y)
    fitted = direct(x,n,r)
    require(float(np.max(np.abs(fitted-score)))<1e-8 and np.array_equal(pick(score),pick(fitted)),
            "dual and span")
    return pick(score)


def encode(prediction,rule):
    require(prediction.shape==(120,) and set(prediction.tolist())<=set(range(5)),"phrases")
    s = "".join(map(str,prediction.tolist()))
    return str(rule)+s


def decode(s,visible=OBS):
    require(len(s)==121 and s[0] in "0123" and set(s[1:])<=set("01234"),"controller")
    return [int(s[1+j]) for j in indices(int(s[0]),visible)]


def fit(pinned=True,root=BASE):
    tables,untrained,pins = feature(pinned,root)
    basis = {k:space(v) for k,v in tables.items()}
    summary = {k:v[1] for k,v in basis.items()}
    observed = {}
    for mode in CONFIGS:
        layer = {}
        for name,route,n,r in samples(mode,root):
            for key,gram in tables.items():
                matrix = basis[key][0]
                tick = clock()
                value = readout(gram,matrix,n,r)
                ridge = clock()-tick
                tick = clock()
                baseline = pick(bp(matrix,n,r))
                backprop = clock()-tick
                layer[name+"/"+key] = [encode(t,route) for t in (value,baseline)]
                if mode=="rank" and name=="7":
                    observed[key] = [ridge,backprop]
            # The lexical control must match every original slot on both earlier panels.
            d = json.loads((root/("desk_"+mode+"_policies.json")).read_bytes())
            s = layer[name+"/text"][0]
            require("".join(map(str,decode(s,VISIBLE)))==d[name]["learnt"],"lexical transfer")
        yield mode,layer
    yield "reference",dict(pins=pins,spaces=summary,cost=observed,
                           no_demo={k:encode(v,1) for k,v in untrained.items()})


if __name__=="__main__":
    root = Path(sys.argv[1])
    root.mkdir(mode=0o700)
    for k,table in fit():
        b = body(table)+b"\n"
        (root/("desk_sem_"+k+".json")).write_bytes(b)
        print(k,len(b),sha256(b).hexdigest(),flush=True)
