"""Independent accounting of both compiled images and the frozen sequence panels."""
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
from statistics import mean,median
import sys

from sequence_cell import (PLAN,SOURCE,LOWER,HEADER,SOFT,initial,EMBED,JOINT,HEAD,need)
SIZES,SEEDS = (16,64,256),(2801,2802,2803)
DEV,LANG = ("shared","excluded"),("en-US","fr-FR","it-IT","de-DE")
PRIOR = "7d3c7877172d17a35ae206f337d36625a0b422667e8d4408cd35f4c6d02ab268"
QUAL = "0ce0a8caf2e7b6ea009d6beb534db14f714b6cbcaa16e05f62fcceed6f6ef61c"

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return sha256(raw).hexdigest()


def load(name):
    return json.loads((ROOT/name).read_bytes())


def digest(name):
    return sha((ROOT/name).read_bytes())


def valid(x):
    return isinstance(x,str) and len(x)==64 and all(c in "0123456789abcdef" for c in x)


def qualification(q):
    need(q["plan"]==PLAN and q["source"]==digest("sequence_qualify.py"),"plan")
    a,b = q["hardware"],q["native"]["native"]
    need(digest("sequence.hepta")==a["source"]==SOURCE,"entry")
    need(a["lowerer"]==LOWER and a["header"]==HEADER and
         a["objects"]["first"]==a["objects"]["second"],"hardware")
    need(not b["fallback_used"] and not b["python_emitter_used"] and
         b["artifact_sha256"]==SOFT,"native")
    need(q["cross_exact"]==[True]*4,"replay")
    for tag in ["strict","self"]:
        r = q[tag]
        need(r["rejected"]==28 and len(r["modes"])==4,"cases")
        for mode,c in enumerate(r["modes"]):
            other = q["strict"]["modes"][mode]
            need(mode==c["mode"] and c["length"]==32 and c["exact_scalar_state"],"mode")
            need(all(c[k]==other[k] and valid(c[k]) for k in ("state","events")),"equality")
            keys = {"scalar","autograd"} if mode in (HEAD,JOINT) else {"scalar"}
            need(set(c["errors"])==keys,"reference")
            for errors in c["errors"].values():
                need(set(errors)=={"nll","state","probability"} and
                     all(0<=x<=1e-10 for x in errors.values()),"gradient")


def check(record,backend):
    q = load("sequence_qualify.json")
    qualification(q)
    r = record
    need(r["plan"]==PLAN and r["model"]==SOURCE and r["backend"]==backend,"trial")
    need(r["source"]==digest("sequence_trial.py") and r["api"]==digest("sequence_cell.py"),"code")
    need(r["boot"]==QUAL==digest("sequence_qualify.json"),"qual")
    need(r["image"]==(SOFT if backend=="self" else q["hardware"]["objects"]["first"]),"image")
    need(r["lang"]==list(LANG) and digest("matched_content.json")==PRIOR and
         r["meta"]==load("matched_content.json")["meta"],"panel")
    need(r["active"] is r["settlement"] is False,"scope")
    sizes = {}
    def score(name,rec,model=True):
        lengths = rec["lengths"]
        need(len(lengths)==len(rec["languages"])==4 and all(type(v) is int and v>0 for v in lengths),
             "lengths")
        need(sum(lengths)==rec["n"] and sizes.setdefault(name,lengths)==lengths,"counts")
        losses = rec["languages"]
        need(all(math.isfinite(x) and x>=0 for x in losses) and max(losses)==rec["worst"],"worst")
        avg = math.fsum(n*x for n,x in zip(lengths,losses,strict=True))/sum(lengths)
        need(abs(avg-rec["mean"])<1e-12,"weighted")
        if model:
            need(0<=rec["log_gap"]<1e-10 and valid(rec["event_digest"]),"NLL")
    def dev(panel,model=True):
        need(set(panel)==set(DEV),"split")
        for name in DEV:
            score(name,panel[name],model)
    need([v["seed"] for v in r["initial"]]==list(SEEDS),"initializations")
    for z in r["initial"]:
        need(z["state"]==sha(initial(z["seed"])),"initial state")
        dev(z["dev"])
    need([v["n"] for v in r["baselines"]]==list(SIZES),"prefixes")
    for base in r["baselines"]:
        need(set(base["dev"])=={"unigram","bigram"},"baselines")
        for c in base["dev"].values():
            dev(c,False)
    runs = r["runs"]
    need(sorted((v["n"],v["seed"],v["mode"]) for v in runs)==
         list(product(SIZES,SEEDS,[JOINT,HEAD])),"experiments")
    for v in runs:
        n,seed,op = v["n"],v["seed"],v["mode"]
        original = initial(seed)
        frozen = sha(original[:EMBED*8])
        need([p["epoch"] for p in v["epochs"]]==[1,2,3],"epochs")
        previous = sha(original)
        for p in v["epochs"]:
            need(valid(p["state"]) and p["state"]!=previous and valid(p["embed"]) and
                 (p["embed"]==frozen)==(op==HEAD),"update")
            previous = p["state"]
            t = p["train"]
            need(valid(t["events"]) and type(t["ns"]) is int and t["ns"]>0,"train")
            need(r["baselines"][SIZES.index(n)]["steps"]==t["online"]["n"],"steps")
            score(n,t["online"],False)
            need(("dev" in p)==(p["epoch"]!=2),"checkpoints")
            if "dev" in p:
                dev(p["dev"])
        need(len(v["generation"])==4,"languages")
        for g in v["generation"]:
            need(g["steps"]==256 and 0<=g["eos"]<=256 and 0<=g["coverage"]<=min(29,256-g["eos"])
                 and valid(g["draws"]) and valid(g["events"]),"symbols")
    return summarize(r,sizes)

def summarize(r,sizes):
    stats = []
    runs = r["runs"]
    beats = {"head":0,"bigram":0}
    total = 0
    for base,epoch,split in product(r["baselines"],[1,3],DEV):
        n = base["n"]
        sel = [v for v in runs if v["n"]==n]
        controls = {k:c[split]["mean"] for k,c in base["dev"].items()}
        pending = {}
        for i,k in [(HEAD,"head"),(JOINT,"joint")]:
            scores = [v["epochs"][epoch-1]["dev"][split] for v in sel if v["mode"]==i]
            controls[k] = mean(c["mean"] for c in scores)
            controls[k+"_worst"] = max(c["worst"] for c in scores)
            pending[k] = [c["mean"] for c in scores]
        controls["initial"] = mean(z["dev"][split]["mean"] for z in r["initial"])
        stats.append(dict(n=n,epoch=epoch,split=split,**controls))
        total += len(pending["joint"])
        beats["head"] += sum(u<v for u,v in zip(pending["joint"],pending["head"],strict=True))
        beats["bigram"] += sum(u<controls["bigram"] for u in pending["joint"])
    dt = []
    for n,i in product(SIZES,[HEAD,JOINT]):
        ns = [sum(e["train"]["ns"] for e in v["epochs"])
              for v in runs if v["n"]==n and v["mode"]==i]
        dt.append(dict(n=n,mode=i,min_ns=min(ns),median_ns=median(ns),max_ns=max(ns)))
    draws = [g for v in runs for g in v["generation"]]
    return dict(backend=r["backend"],comparisons=total,joint_lower=beats,
                lengths={str(k):v for k,v in sizes.items()},timings=dt,
                generated=sum(g["steps"] for g in draws),ends=sum(g["eos"] for g in draws),
                coverage=[min(g["coverage"] for g in draws),max(g["coverage"] for g in draws)],
                steps=sum(p["train"]["online"]["n"] for v in runs for p in v["epochs"]),
                scores=stats)


def replay(x,y):
    def stripped(record):
        copy = json.loads(json.dumps(record))
        for k in ("image","backend"):
            del copy[k]
        for run in copy["runs"]:
            for row in run["epochs"]:
                del row["train"]["ns"]
        return copy
    need(stripped(x)==stripped(y),"different state, scores or event paths")
    return dict(exact=True,weights=len(x["runs"])*3,
                scores=(len(x["runs"])*2+len(SEEDS))*2,
                generation=len(x["runs"])*4)


if __name__=="__main__":
    first = load("sequence_strict.json")
    out = {"strict":check(first,"strict")}
    if sys.argv[1:]==["--both"]:
        second = load("sequence_self.json")
        out.update(self=check(second,"self"),comparison=replay(first,second))
    else:
        need(len(sys.argv)==1,"usage")
    print(json.dumps(out,sort_keys=True,separators=(",",":"),allow_nan=False))
