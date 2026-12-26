"""Exploratory action-only adaptation on the disclosed tapes. No change to the PRED state."""
from hashlib import sha256
from math import fsum,log,log1p
from pathlib import Path
import json
import struct
import sys

from share_core import HERE, Q, W, digest, encode, require
from share_action_build import load, reference

SCORE = "a540b0b6b9a4ee4f67ba454b9cb5e2501f9c784b6a9974286bbe758bbfff314e"
TAPE = struct.Struct(">8HQQ")
PRICES = (32,63)


def next_mass(fn,w,labels,y,b):
    require(len(labels)==len(w)==8 and b in PRICES and y in (0,1), "input")
    coeff = [64 if z==y else b for z in labels]
    total = sum(m*k for m,k in zip(w,coeff,strict=True))
    require(W<=sum(w)<=W+7 and b*W<=total<=64*(W+7), "state")
    fresh = [fn(m,k,total) for m,k in zip(w,coeff,strict=True)]
    require(fresh==[reference(m,k,total) for m,k in zip(w,coeff,strict=True)]
            and min(fresh)>0 and W<=sum(fresh)<=W+7, "HIA action")
    return fresh


def counter(fn,b):
    w = [W//8]*8
    steps = 0
    while 2*w[0]<=sum(w):
        w = next_mass(fn,w,[0]+[1]*7,0,b)
        steps += 1
        require(steps<1000,"crossing")
    return steps


def price(fn,b,tape,answers,record):
    w = [W//8]*8
    raw = sha256()
    verified, missing = 0,0
    deterministic, expected, projected = 0,[],[]
    flips = [0,0,0]
    for row,y in zip(TAPE.iter_unpack(tape),answers,strict=True):
        *cells,num,den = row
        choices = [int(2*z>=Q) for z in cells]
        total = sum(w)
        high = sum(m for m,z in zip(w,choices,strict=True) if z==1)
        route = int(2*high>=total)
        original = int(2*num>=den)
        deterministic += 1+int(route!=y)
        raw.update(struct.pack(">IIb",total,high,route))
        if original!=route:
            flips[2 if y==2 else int(route==y)] += 1
        if y==2:
            missing += 1
            continue
        verified += 1
        expected.append((total-high if y else high)/total)
        # A separate diagnostic forces inconsistent PRED values just inside the chosen half.
        p = num/den if original==route else (0.5 if route else (Q//2-1)/Q)
        projected.append((p-y)**2)
        w = next_mass(fn,w,choices,y,b)
    experts = ("parent","lag","clock","fine","online_lag","logit","hist","extra")
    n = verified+missing
    tab = record["table"]
    best = min(tab[k][0] for k in experts)
    eta = log(64/b)
    bound = (log(8)+(verified-1)*log1p(7/W))/eta + eta*verified/8
    cost = n+missing+fsum(expected)
    require(cost<=best+bound+1e-8, "first-read bound")
    require(n==record["n"] and missing==record["missing"] and
            deterministic-tab["share"][0]==flips[0]-flips[1], "differences")
    return dict(tag=record["tag"],n=n,valid=verified,actual_rule=deterministic,
           expected=cost,best=best,ceiling=bound,vs_share=flips,
           projected=fsum(projected),trace=raw.hexdigest(),end=w,
           beats_route=all(deterministic<values[0] for values in tab.values()))


def benchmark(bank,marks,built):
    require(digest(HERE/"share_results.json")==SCORE, "fixed results")
    scores = json.loads((HERE/"share_results.json").read_bytes())
    require(digest(bank/"bank.json")==scores["bank"],"bank")
    receipt = json.loads((HERE/"share_action_build.json").read_bytes())
    require(receipt["kernel"]==json.loads((built/"receipt.json").read_bytes()), "build")
    tasks = json.loads((bank/"bank.json").read_bytes())["tasks"]
    fn = load(built)
    out = {}
    for b in PRICES:
        rows = []
        for t,r in zip(tasks,scores["results"],strict=True):
            k = r["tag"]
            tape,labels = marks/(k+".raw"),bank/(k+".answers")
            require(t["tag"]==k and digest(labels)==t["pins"]["answers"]
                    and digest(tape)==r["tape"],"paired tapes")
            rows.append(price(fn,b,tape.read_bytes(),labels.read_bytes(),r))
        report = {}
        for key in ("bj","it"):
            cases = [x for x in rows if x["tag"].startswith(key)]
            valid = sum(r["valid"] for r in cases)
            report[key] = dict(reads=sum(r["actual_rule"] for r in cases),
                expected=fsum(r["expected"] for r in cases),valid=valid,
                projected_brier=fsum(r["projected"] for r in cases)/valid,
                flips=[sum(r["vs_share"][i] for r in cases) for i in range(3)],
                strict_wins=sum(r["beats_route"] for r in cases))
        out[b] = dict(counter=counter(fn,b),tasks=rows,groups=report,
            bound_slack=min(r["best"]+r["ceiling"]-r["expected"] for r in rows),
            calls=8*sum(r["valid"] for r in rows))
    return dict(source=SCORE,exploratory=True,policies=out)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(benchmark(*map(Path,sys.argv[1:]))))
