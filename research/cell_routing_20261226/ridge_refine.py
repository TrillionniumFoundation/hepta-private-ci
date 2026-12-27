"""Revisit the rare ambiguous native decisions from overlaps, without seeing the test answers."""
from base64 import b64decode,b64encode
from pathlib import Path
import sys

from native_life import need
from ridge_gram import VIEWS,canonical,digest,recover
from ridge_margin import Margin,select
from ridge_overlap import validate
from ridge_peer import read
from ridge_solve import WINDOWS,bridge,solve


def unpack(req,answers,mode,gram,indices):
    rows = req["requests"][mode]
    validate(rows)
    n = len(indices)
    need(len(answers)==4 and all(type(a["view"]) is int for a in answers) and
         sorted(a["view"] for a in answers)==list(VIEWS),"incomplete or repeated")
    total = [1]*(n*len(rows))
    for a in answers:
        v = a["view"]
        need(set(a)=={"view","answer","request"} and a["request"]==digest(req)
             and set(a["answer"])==set(req["requests"]),"wrong request")
        payload = a["answer"][mode]
        data = b64decode(payload,validate=True)
        need(len(data)==len(total) and b64encode(data).decode()==payload,"wrong length")
        for i,x in enumerate(data):
            need(x<=len(range(v,245,4)),"width")
            total[i] += x
    for i,x in enumerate(total):
        j = indices[i%n]
        need(x<=gram[j][j],"training overlap")
    return [total[i*n:(i+1)*n] for i in range(len(rows))]


def compare(cross,d,t,u):
    # q = true score - 1/2. Compare 2*q*d to -d/2**24 using integer arithmetic.
    z = 2*sum(x*r[u] for x,r in zip(cross,t,strict=True))-d
    return int((z<<24)>=-d),int(z>=0)


def rescue(req,retained,answers,gram,train):
    out = {}
    stats = {}
    for mode,rows in req["requests"].items():
        _,(ids,d,t) = solve(gram,train,mode)
        count = len(ids)
        overlaps = unpack(req,answers,mode,gram,ids)
        plans = retained[mode].copy()
        need(len(plans)==2638 and all(type(p) is int and 0<=p<16 for p in plans),"base decisions")
        frozen = []
        for (i,flags),cross in zip(rows,overlaps,strict=True):
            first = plans[i]
            exact = first
            for u in VIEWS:
                if flags>>u&1:
                    bit,real = compare(cross,d,t,u)
                    plans[i] = (plans[i]&~(1<<u))|(bit<<u)
                    exact = (exact&~(1<<u))|(real<<u)
            frozen.append([i,flags,first,plans[i],exact])
        out[mode] = dict(original=plans[:78],earlier=plans[78:590],fresh=plans[590:])
        stats[mode] = dict(events=frozen,marked=len(rows),queries=len(plans),bytes_up=4*count*len(rows),
                           changes=sum((a^b).bit_count() for i,f,a,b,e in frozen),
                           exact_changes=sum((a^e).bit_count() for i,f,a,b,e in frozen),
                           decisions={name:digest(v) for name,v in out[mode].items()})
    return out,stats


def main(lib,remote,prefix,folder):
    triggers = read(folder/"queries.json")
    train = read(folder/"train.json")
    records = [read(remote/f"{prefix}_{j}.json") for j in VIEWS]
    grams = [read(folder/f"gram_{j}.json") for j in VIEWS]
    messages = [read(folder/f"answer_{j}.json") for j in VIEWS]
    broadcast,_ = bridge(grams,train,WINDOWS[int("free" in train)])
    req,retained = select(Margin(lib),records,digest(broadcast))
    need(req==triggers,"same decisions")
    plans,stats = rescue(req,retained,messages,recover(grams,train),train)
    report = dict(plan=digest(plans),source=digest(req),replies=list(map(digest,messages)),results=stats)
    (folder/"resolved.json").write_bytes(canonical(plans)+b"\n")
    (folder/"refine.json").write_bytes(canonical(report)+b"\n")
    print(canonical(stats).decode())


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))
