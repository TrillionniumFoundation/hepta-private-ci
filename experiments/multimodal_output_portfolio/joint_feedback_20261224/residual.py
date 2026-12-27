"""Restoration with a public input cache. This is a different information set."""
from collections import Counter
from math import exp,log,fsum
import io
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from analyze import (COST, EVAL, TRAIN, SCHEDULES, schedule, measure, summary, paired, plan, pooled)
from saved import check, decode, quality
from prepare import BANK, BANK_JSON, bound, sha, dump, write
from native_policy import Allocator
from test_bridge import run, oracle, structural_units

CODEC = "434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f"


def text_options(draft, corpus):
    # Left/right byte transitions, with space as the boundary symbol.
    alphabet = sorted(set(b" abcdefghijklmnopqrstuvwxyz"+b"".join(corpus)))
    unigram = Counter(b"".join(corpus))
    transitions = Counter((a,b) for w in corpus for a,b in zip(b" "+w,w+b" "))
    lexicon = Counter(t for w in corpus for t in w.split())
    def guess(i):
        before = draft[i-1] if i else 32
        after = draft[i+1] if i+1<len(draft) else 32
        def score(b):
            p = (unigram[b]+1)/(sum(unigram.values())+len(alphabet))
            if before != 95:
                p *= (transitions[before,b]+4*p)/p
            if after != 95:
                p *= (transitions[b,after]+.1)/(unigram[b]+2.)
            return p
        return max(alphabet,key=score)
    char = bytes(guess(i) if c==95 else c for i,c in enumerate(draft))
    i, matched, word = 0, 0, bytearray(char)
    for token in draft.split(b" "):
        if 95 in token:
            legal = [w for w in lexicon if len(w)==len(token)
                     and all(a==95 or a==b for a,b in zip(token,w))]
            if legal:
                word[i:i+len(token)] = min(legal,key=lambda w:(-lexicon[w],w))
                matched += token.count(95)
        i += len(token)+1
    confidence = matched/len(draft)
    return (draft,char,bytes(word)), confidence


def restore(x,corpus):
    opts,conf = text_options(x[0],corpus)
    image = x[1].reshape(32,32,3).astype(float)
    cross = image.copy()
    f = np.arange(1,17)[:,None,None]/17
    cross[8:24,8:24] = ((1-f)*image[7,8:24]+f*image[24,8:24]
       +(1-f.transpose(1,0,2))*image[8:24,7,None]+f.transpose(1,0,2)*image[8:24,24,None])/2
    harmonic = cross.copy()
    for _ in range(192):
        harmonic[8:24,8:24] = (harmonic[7:23,8:24]+harmonic[9:25,8:24]
                                 +harmonic[8:24,7:23]+harmonic[8:24,9:25])/4
    wave = x[2].copy()
    wave[4000:4064] = np.rint(wave[3999]*np.arange(64,0,-1)/65)
    wave[11936:12000] = np.rint(wave[12000]*np.arange(1,65)/65)
    frames = x[3].reshape(4,32,32,3)
    nearest = frames[[0,0,3,3]]
    video = frames.copy()
    video[1] = np.rint((frames[0]*2+frames[3])/3)
    video[2] = np.rint((frames[0]+frames[3]*2)/3)
    def flat(a):
        return np.rint(a).astype(np.int64).ravel()
    return [opts,(x[1],flat(cross),flat(harmonic)),(x[2],wave,x[2]),
            (x[3],flat(nearest),flat(video))],conf


def generate(i, packet, fetch, corpus, saved, codec, out):
    inp = [fetch(x) for x in packet["inputs"]]
    x = [decode(m,raw) for m,raw in enumerate(inp)]
    emb = np.frombuffer(fetch(packet["embedding"]),"<f4").astype(float).reshape(4,768)
    check(np.max(abs(np.linalg.norm(emb,axis=1)-1))<1e-5, "unit embeddings")
    with zipfile.ZipFile(io.BytesIO(saved(f"edited_{i:02d}.zip"))) as z:
        doc = json.loads(z.read("GENERATION.json"))
        check(doc["input"]["embedding_sha256"]==packet["embedding"]["sha256"], "HCSN input")
        h = np.frombuffer(bytes.fromhex(doc["policy_nodes"][0]["state"]["readout_f32_le_hex"]),
                          "<f4").astype(float)
        h = h/max(np.linalg.norm(h),1e-14)
    options,conf = restore(x,corpus)
    digests, mapping = {}, {}
    with zipfile.ZipFile(out/f"media_{i:02d}.zip","x") as z:
        for m,vals in enumerate(options):
            for k,v in enumerate(vals):
                if not k:
                    raw = inp[m]
                elif m == 0:
                    raw = codec.emit(0,list(v)+[256]*(64-len(v)))
                elif m == 2:
                    raw = inp[m][:44]+v.astype("<i2").tobytes()
                else:
                    raw = codec.emit(m,(v/127.5-1).tolist())
                check(np.array_equal(v,decode(m,raw)) and codec.decode(m,raw)[0], "round trip")
                digests[m,k] = sha(raw)
                mapping[digests[m,k]] = v
                z.writestr(zipfile.ZipInfo(f"m{m}_v{k}"),raw)
    root = sha(b''.join(inp)+fetch(packet["embedding"]))
    rows = []
    for j in range(73):
        actions, cache, key = (), [digests[m,0] for m in range(4)],root
        if j:
            k,m,sign = (j-1)//8,(j-1)%8//2,(j-1)%2
            par = rows[k]
            cache = par["cache"].copy()
            actions = par["actions"]+(m,)
            idx = 2 if m in par["actions"] else sign+1
            cache[m] = digests[m,idx]
            key = sha(dump([par["key"],m,cache[m]]))
        text = mapping[cache[0]]
        changed = sum(a!=b for a,b in zip(text,options[0][1]))/len(text)
        meta = np.array([len(text)/32,x[0].count(95)/len(text),conf,changed])
        rows.append(dict(key=key,cache=cache,actions=actions,emb=emb,h=h,meta=meta,
                         text=bool(text),valid=True))
    return rows,mapping


def score(tree,mapping,target):
    q = {}
    for row in tree:
        for m,k in enumerate(row["cache"]):
            if (m,k) not in q:
                q[m,k] = quality(m,mapping[k],target[m])
        scores = [q[m,k] for m,k in enumerate(row["cache"])]
        row["q"] = scores
        row["gross_value"] = sum(scores)/8+min(scores)/2


def predict(tree,training,mode):
    # Condition only on public features. Average sign histories with the same action tape.
    groups = {}
    for donor in training:
        init = donor[0]["gross_value"]
        for r in donor:
            groups.setdefault(r["actions"],[]).append((r,float(r["gross_value"]-init)))
    values = []
    for r in tree:
        num,den = [],[]
        for d,delta in groups[r["actions"]]:
            dist = 0.
            if mode != "uniform":
                dist = (np.square(r["emb"]-d["emb"]).sum()/4
                        +np.square(r["h"]-d["h"]).sum()/2
                        +np.square((r["meta"]-d["meta"])*[2.,4.,8.,6.]).sum())
            w = exp(-float(dist))
            num.append(w*(delta if mode=="neutral" else exp(-delta)))
            den.append(w)
        v = fsum(num)/fsum(den)
        values.append(.5+(v if mode=="neutral" else -log(v)))
    check(min(values)>=0 and max(values)<=1, "shift domain")
    return values


def neutral(values):
    best = []
    v = [a-b for a,b in zip(values,COST)]
    for i in reversed(range(9)):
        z = [v[i]]+[(v[i*8+1+2*k]+v[i*8+2+2*k])/2 for k in range(4)]
        chosen = max(range(5),key=z.__getitem__)
        v[i] = z[chosen]
        best.insert(0,chosen-1)
    p = Counter()
    for code in range(4):
        i = 0
        for d in (0,1):
            if best[i]<0:
                break
            i = 8*i+1+2*best[i]+((code>>d)&1)
        p[i] += .25
    return dict(p)


def choose(tree,training,binary,kernel):
    decisions,err = {},0.
    for mode in ("conditional","uniform","neutral"):
        v = predict(tree,training,mode)
        if mode == "neutral":
            decisions[mode] = neutral(v)
            continue
        rows = [(r["key"],a,r["cache"]) for r,a in zip(tree,v)]
        value,used,routes = run(binary,rows)
        want,paths = oracle(v)
        check(used==structural_units(rows) and routes==paths and abs(value-want)<2e-14, "MP1")
        err = max(err,abs(value-want))
        decisions[mode] = {k:n/4 for k,n in Counter(routes).items()}
        if mode == "conditional":
            _,decisions["count16"],_,_ = kernel.solve(v)
    return decisions,err


def summarize(trees,decisions,cases,selected):
    def records(s):
        return [measure(trees[i],i,schedule(s)) for i in cases]
    static = records(selected)
    obs = {k:[measure(trees[i],i,decisions[i][k]) for i in cases]
           for k in ("conditional","uniform","neutral","count16")}
    obs.update(copy=records(()),static=static)
    obs["informed"] = [measure(trees[i],i,plan(trees[i],i)[1]) for i in cases]
    def counts(key):
        outcomes = [decisions[i][key] for i in cases]
        def root(j):
            if j>8:
                j=(j-1)//8
            return (j-1)//2 if j else 4
        return [fsum(w for p in outcomes for j,w in p.items() if root(j)==m) for m in range(5)]
    return dict(n=len(cases),policies={k:summary(r) for k,r in obs.items()},
                root_counts=counts("conditional"),conditional_minus_static=paired(static,obs["conditional"]),
                conditional_minus_copy=paired(obs["copy"],obs["conditional"]),
                conditional_minus_uniform=paired(obs["uniform"],obs["conditional"]),
                conditional_minus_neutral=paired(obs["neutral"],obs["conditional"]),
                hindsight_minus_static=paired(static,obs["informed"]),
                schedules=[(s,pooled(records(s))) for s in SCHEDULES])


def experiment(bank,trained,binary,kernel_path,out):
    start = time.monotonic()
    out.mkdir(mode=0o700)
    codec_path, = (trained/"source").rglob("neural_media_codecs.py")
    bound(codec_path.read_bytes(),CODEC)
    sys.path.insert(0,str(codec_path.parent.resolve()))
    import neural_media_codecs as codec
    kernel = Allocator(kernel_path)
    manifest = json.loads((trained/"private_manifest.json").read_bytes())
    def saved(name):
        return bound((trained/name).read_bytes(),manifest[name])
    panel = zipfile.ZipFile(io.BytesIO(bound(bank.read_bytes(),BANK)))
    packets = json.loads(bound(panel.read("BANK_MANIFEST.json"),BANK_JSON))["packets"]
    def fetch(x):
        return bound(panel.read(x["name"]),x["sha256"])
    def target(i):
        return [decode(m,fetch(p)) for m,p in enumerate(packets[i]["targets"])]
    # Training labels only. No evaluation label is decoded in this experiment until decisions are sealed.
    train = {i:target(i) for i in TRAIN}
    trees,output = {},{}
    for i,p in enumerate(packets):
        corpus = [t[0] for j,t in train.items() if j!=i]
        trees[i],output[i] = generate(i,p,fetch,corpus,saved,codec,out)
    generated = time.monotonic()
    for i in TRAIN:
        score(trees[i],output[i],train[i])
        for r in trees[i]:
            r["gross"] = {i:r["gross_value"]}
    selected = max(SCHEDULES,key=lambda s:pooled([measure(trees[i],i,schedule(s)) for i in TRAIN]))
    decisions,err = {},0.
    start_control = time.monotonic()
    for i in range(16):
        decisions[i],e = choose(trees[i],[trees[j] for j in TRAIN if j!=i],binary,kernel)
        err=max(err,e)
    control_seconds = time.monotonic()-start_control
    write(out/"actions.json",dump(dict(selected=selected,policies=decisions)))
    for i in EVAL:
        score(trees[i],output[i],target(i))
        for r in trees[i]:
            r["gross"] = {i:r["gross_value"]}
    result = dict(static=selected,train=summarize(trees,decisions,TRAIN,selected),
                  evaluation=summarize(trees,decisions,EVAL,selected),native_error=err,
                  native_tables=16*2*9,work_unit_range=[f(structural_units([(r["key"],) for r in t]) for t in trees.values()) for f in (min,max)],hia_calls=kernel.calls,generation_storage_s=generated-start,
                  estimation_and_control_s=control_seconds,wall_seconds=time.monotonic()-start)
    return result


if __name__=="__main__":
    import argparse
    ap = argparse.ArgumentParser()
    for k in ("bank","trained","binary","kernel","out","result"):
        ap.add_argument(k,type=Path)
    a = ap.parse_args()
    r = experiment(a.bank,a.trained,a.binary.resolve(),a.kernel,a.out)
    with a.result.open("x") as f:
        print(json.dumps(r,allow_nan=False,indent=2,sort_keys=True),file=f)
