"""Matched public four-language character experiment. No user text or generated text is written."""
from hashlib import sha256
from pathlib import Path
from statistics import mean
from struct import pack,Struct
from time import perf_counter_ns as tick
import json
import math
import random
import sys
import tarfile

from sequence_cell import (PLAN,SOURCE,SOFT,EMBED,BOS,V,EVENT,FRAME,ROW,MODEL,SCORE,JOINT,HEAD,GENERATE,
                           Cell,capacity,encode,initial,need,packet)
from suffix_inputs import normalize,ARCHIVE

QUAL = "0ce0a8caf2e7b6ea009d6beb534db14f714b6cbcaa16e05f62fcceed6f6ef61c"
PRIOR = "7d3c7877172d17a35ae206f337d36625a0b422667e8d4408cd35f4c6d02ab268"
ROOT = Path(__file__).resolve().parent
LANG = ("en-US","fr-FR","it-IT","de-DE")
HOLD = {"calendar","music","transport","weather"}
SIZES = (16,64,256)
SEEDS = (2801,2802,2803)
DEV = ("shared","excluded")


def digest(raw):
    return sha256(raw).hexdigest()


def package(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def pin(file,expected):
    raw = Path(file).read_bytes()
    need(digest(raw)==expected,"pin "+str(file))
    return raw


def inputs(archive,prior):
    import inspect
    pin(inspect.getfile(normalize),"c5e7207ab25259f3d44576f28045a038947f4492401fdab6b5f637a58b3e8544")
    pin(archive,ARCHIVE)
    meta = json.loads(pin(prior,PRIOR))["meta"]
    rows = {}
    with tarfile.open(archive,"r:gz") as f:
        for j,loc in enumerate(LANG):
            found = set()
            for line in f.extractfile("1.0/data/"+loc+".jsonl"):
                v = json.loads(line)
                part = v["partition"]
                if part not in ("train","dev"):
                    continue
                i = int(v["id"])
                need(v["locale"]==loc and i not in found,"row")
                found.add(i)
                p,sc,seq = rows.setdefault(i,(part,v["scenario"],[]))
                need((p,sc,len(seq))==(part,v["scenario"],j),"keys")
                seq.append(normalize(v["utt"]))
            need(found==set(rows),"align")
    def ordered(prefix):
        return sorted(rows,key=lambda i:(digest(f"{prefix}/{i}".encode()),i))
    used = set()
    occupied = set()
    def choose(order,part,n,shift=None):
        values = []
        for i in order:
            p,scenario,seq = rows[i]
            if p!=part or i in occupied or min(map(len,seq))<16 or used.intersection(seq):
                continue
            if shift is not None and (scenario in HOLD)!=shift:
                continue
            occupied.add(i)
            used.update(seq)
            values.append(i)
            if len(values)==n:
                break
        need(len(values)==n,"partition size")
        return values
    for p,n in [("train",64),("dev",32)]:
        choose(ordered("e2-fixed-readout"),p,n)
    order = ordered("joint-readout-match-528c")
    panels = []
    for ref in meta:
        ids = choose(order,ref["part"],ref["count"],ref["shift"])
        need(digest(package(ids))==ref["ids"],"IDs")
        raw = [rows[i][2] for i in ids]
        feats = b"".join(pack("<30d",*(s.count(v)/len(s) for v in range(29)),math.log(len(s)))
                         for case in raw for s in case)
        need(digest(feats)==ref["features"],"feature parity")
        panels.append([tuple(tuple(encode(s,j)) for j,s in enumerate(group)) for group in raw])
    need(len(occupied)==608 and list(map(len,panels))==[256,128,128],"full set")
    return panels,meta


def flat(panel):
    return [r for case in panel for seq in case for r in seq]


def summarize(rows,nll):
    losses = [[] for _ in LANG]
    for (lang,_,_,_),v in zip(rows,nll,strict=True):
        need(math.isfinite(v) and v>=0.,"loss")
        losses[lang].append(v)
    per = [mean(x) for x in losses]
    return dict(n=len(rows),lengths=list(map(len,losses)),mean=mean(nll),languages=per,
                worst=max(per))


def baseline(train,dev,conditional):
    counts = {}
    for lang,_,a,y in train:
        key = (lang,a if conditional else None)
        counts.setdefault(key,[.5]*V)[y] += 1
    losses = []
    for lang,_,a,y in dev:
        c = counts.get((lang,a if conditional else None),[.5]*V)
        losses.append(-math.log(c[y]/sum(c)))
    return summarize(dev,losses)


def evaluation(cell,x,tests):
    out = {}
    for name,rows in tests.items():
        new,events = cell.process(x,SCORE,rows)
        need(x==new and all(y==v[-1] for v,(y,_,_) in zip(rows,events,strict=True)),"score")
        rec = summarize(rows,[e[2] for e in events])
        rec["event_digest"] = digest(b"".join(EVENT.pack(*r) for r in events))
        rec["log_gap"] = max(abs(math.log(p)+loss) for _,p,loss in events)
        need(rec["log_gap"]<1e-10,"loss")
        out[name] = rec
    return out


def generation(cell,x,seed):
    result = []
    for lang in range(4):
        rng = random.Random(7919*seed+lang)
        tape = [rng.random() for _ in range(256)]
        context = (lang,BOS,BOS)
        y,events = cell.process(x,GENERATE,tape,context=context)
        need((y,events)==cell.process(x,GENERATE,tape,context=context,limit=73) and y==x,"rollout")
        symbols = bytes(r[0] for r in events)
        result.append(dict(steps=len(symbols),eos=symbols.count(BOS),
                           coverage=len(set(symbols)-{BOS}),draws=digest(symbols),
                           events=digest(b"".join(EVENT.pack(*v) for v in events))))
    return result


def train_one(cell,x,mode,records,block=1024):
    elapsed = 0
    losses = []
    trace = sha256()
    for i in range(0,len(records),block):
        rows = records[i:i+block]
        wire = packet(x,mode,rows,.01)
        cap = capacity(len(rows))
        start = tick()
        code,out = cell.invoke(wire,*cap)
        elapsed += tick()-start
        need(code==0,"training")
        x = out[:MODEL.size]
        events = out[MODEL.size:]
        trace.update(events)
        losses.extend(event[2] for event in EVENT.iter_unpack(events))
    return x,dict(ns=elapsed,online=summarize(records,losses),events=trace.hexdigest())

def run(archive,prior,qualified,images,backend,out):
    boot = json.loads(pin(qualified,QUAL))
    need(all(boot["cross_exact"]) and boot["hardware"]["source"]==SOURCE,"short vectors")
    if backend=="self":
        image,identity = "output/kernel.so",SOFT
    else:
        need(backend=="strict","backend")
        image,identity = "hw/a.so",boot["hardware"]["objects"]["first"]
    cell = Cell(images/image,identity)
    panels,meta = inputs(archive,prior)
    tests = {k:flat(v) for k,v in zip(DEV,panels[1:],strict=True)}
    results = dict(plan=PLAN,source=digest(Path(__file__).read_bytes()),
                   api=digest((ROOT/"sequence_cell.py").read_bytes()),
                   boot=QUAL,model=SOURCE,meta=meta,backend=backend,image=identity,lang=LANG,
                   active=False,settlement=False,initial=[],baselines=[],runs=[])
    for seed in SEEDS:
        raw = initial(seed)
        results["initial"].append(dict(seed=seed,state=digest(raw),dev=evaluation(cell,raw,tests)))
        print(backend,"init",seed,flush=True)
    for n in SIZES:
        train = flat(panels[0][:n])
        controls = {tag:{name:baseline(train,panel,cond) for name,panel in tests.items()}
                    for tag,cond in [("unigram",False),("bigram",True)]}
        results["baselines"].append(dict(n=n,steps=len(train),dev=controls))
        for seed in SEEDS:
            modes = [JOINT,HEAD] if (n.bit_length()+seed)%2 else [HEAD,JOINT]
            for mode in modes:
                raw = x = initial(seed)
                states = []
                for epoch in [1,2,3]:
                    x,train_info = train_one(cell,x,mode,train)
                    need(raw[EMBED*8:]!=x[EMBED*8:] and (raw[:8*EMBED]!=x[:8*EMBED])==(mode==JOINT),
                         "changed tensor")
                    state = dict(epoch=epoch,state=digest(x),embed=digest(x[:8*EMBED]),train=train_info)
                    if epoch!=2:
                        state["dev"] = evaluation(cell,x,tests)
                    states.append(state)
                    print(backend,n,seed,mode,epoch,train_info["ns"],flush=True)
                result = dict(n=n,seed=seed,mode=mode,epochs=states,
                              generation=generation(cell,x,seed))
                results["runs"].append(result)
                with (out.parent/f"case-{n}-{seed}-{mode}.json").open("xb") as f:
                    f.write(package(result))
    with out.open("xb") as f:
        f.write(package(results))


if __name__=="__main__":
    a,b,c,d,backend,out = sys.argv[1:]
    run(Path(a),Path(b),Path(c),Path(d),backend,Path(out))
