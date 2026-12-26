"""Chronological feedback and read accounting. Rebuild static controls from exact likelihoods."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import sys
from time import perf_counter

from share_core import HERE, PLAN, Kernel, Q, W, digest, encode, require, save

BANK = "bdede857c5efd2b05ec9d2bbff22947f5e004ef9d416ead0eed3b3a01973f029"
PACK = struct.Struct(">3B7H")
NAMES = ("parent","lag","clock","fine","online_lag","logit","hist","extra",
         "persist","equal","leader","bayes","share")
MISS = 2


def online_p(table,b,k):
    (n,y),cells = table[b]
    count,yes = cells[k]
    a = (2*n+2)*yes + 16*(2*y+1)
    d = (2*n+2)*(count+16)
    return min(Q-1,max(1,(2*Q*a+d)//(2*d)))


def update(table,b,k,y):
    for pair in (table[b][0],table[b][1][k]):
        pair[0] += 1
        pair[1] += y


def dot(w,p):
    return sum(a*b for a,b in zip(w,p,strict=True)), sum(w)*Q


def gate_inputs(bank,meta):
    for k,s in meta["pins"].items():
        require(digest(bank/(meta["tag"]+"."+k)) == s, "bank")
    def read(k):
        return (bank/(meta["tag"]+"."+k)).read_bytes()
    data, answers = read("inputs"), read("answers")
    require(len(data) == PACK.size*len(answers) == PACK.size*meta["queries"], "length")
    return json.loads(read("prior")), list(PACK.iter_unpack(data)), answers


def outcome(prior,vector,weights):
    b,k,old,a,d,h,f,l,g,x = vector
    require(0 <= b <= 32 and 0 <= k < 4 and old in (0,1,MISS), "groups")
    ps = [a,d,h,f,online_p(prior,b,k),l,g,x]
    num,den = dot(weights,ps)
    require(0 < num < den, "mix")
    return ps,num,den


def run_task(args):
    bank,built,out,meta = args
    tag = meta["tag"]
    prior,features,answers = gate_inputs(bank,meta)
    native = Kernel(built)
    n = len(features)
    cold_at = n//2
    # Exact arbitrary-precision product for both comparator wealth and the leader.
    wealth,weights = [1]*8,[W//8]*8
    brier = [[] for _ in NAMES]
    logs = [[] for _ in NAMES]
    reads = Counter()
    changes = Counter()
    started = perf_counter()
    control_seconds = 0.0
    raw = bytearray()
    for i,feature in enumerate(features):
        b,k,last = feature[:3]
        if i == cold_at:
            save(out/(tag+".cold"), encode(dict(index=i,prior=prior,weights=weights)))
        p,num,den = outcome(prior,feature,weights)
        begin = perf_counter()
        lead = wealth.index(max(wealth))
        posterior = dot(wealth,p)
        control_seconds += perf_counter()-begin
        persist = Q//2 if last == MISS else (Q-1 if last else 1)
        all_p = [(v,Q) for v in p+[persist]] + [(sum(p),8*Q),(p[lead],Q),posterior,(num,den)]
        decisions = [int(2*u >= v) for u,v in all_p]
        y = answers[i]
        require(y in (0,1,MISS), "answer")
        raw.extend(struct.pack(">8H2Q",*p,num,den))
        for j,(name,(u,v)) in enumerate(zip(NAMES,all_p,strict=True)):
            reads[name] += 1+int(decisions[j]!=y)
            if y != MISS:
                truth = u if y else v-u
                brier[j].append(((v-truth)/v)**2)
                logs[j].append(-math.log(truth/v))
                if decisions[j] != decisions[-1]:
                    changes[name+("_win" if decisions[-1] == y else "_loss")] += 1
        if y != MISS:
            weights = native.next(weights,p,y)
            begin = perf_counter()
            wealth = [z*(r if y else Q-r) for z,r in zip(wealth,p,strict=True)]
            control_seconds += perf_counter()-begin
            update(prior,b,k,y)
    elapsed = perf_counter()-started
    verify = len(brier[-1])
    require(native.calls == 8*verify and verify == n-answers.count(MISS), "payments")
    report = {name:[reads[name], math.fsum(brier[j]), math.fsum(logs[j])]
              for j,name in enumerate(NAMES)}
    for name in NAMES[:-1]:
        require(reads[name]-reads["share"] == changes[name+"_win"]-changes[name+"_loss"], "paired")
    diff = report["share"][2]-min(report[k][2] for k in NAMES[:8])
    ceiling = math.log(8)+(verify-1)*(math.log1p(7/W)-math.log1p(-7/32768))
    require(diff <= ceiling+1e-9, "log bound")
    beats = {name:[report["share"][0] < report[name][0],
                   report["share"][1]+1e-9 < report[name][1]] for name in NAMES[:-1]}
    save(out/(tag+".raw"),raw)
    result = dict(tag=tag,n=n,verified=verify,missing=n-verify,calls=native.calls,
        head=sha256(encode([weights,prior])).hexdigest(),tape=sha256(raw).hexdigest(),
        restart=digest(out/(tag+".cold")),table=report,
        relative_log=diff,upper_log=ceiling,changed=dict(changes),
        passed=all(all(a) for a in beats.values()))
    return result,[elapsed,control_seconds]


def summary(tasks):
    stats = {}
    for region,size in (("it",4),("bj",12)):
        issues = [r for r in tasks if r["tag"].startswith(region)]
        require(len(issues) == size, "coverage")
        m = sum(r["verified"] for r in issues)
        ranked = {}
        for name in NAMES:
            rows = [r["table"][name] for r in issues]
            hits = sum(r["table"]["share"][0] < r["table"][name][0] and
                       r["table"]["share"][1]+1e-9 < r["table"][name][1] for r in issues)
            ranked[name] = [sum(u[0] for u in rows), math.fsum(u[1] for u in rows)/m,
                            math.fsum(u[2] for u in rows)/m,hits]
        stats[region] = dict(verified=m,missing=sum(t["missing"] for t in issues),
                 passed=sum(r["passed"] for r in issues),methods=ranked)
    return stats


def run(bank,built,out,jobs):
    require(digest(bank/"bank.json") == BANK == digest(HERE/"share_inputs.json"),"frozen predictions")
    pin = json.loads((HERE/"share_build.json").read_bytes())["build"]
    require(json.loads((built/"build.json").read_bytes()) == pin,"machine identity")
    out.mkdir()
    tasks = json.loads((bank/"bank.json").read_bytes())["tasks"]
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        records = list(pool.map(run_task,[(bank,built,out,r) for r in tasks]))
    rows = [r for r,t in records]
    save(out/"timing.json",encode([t for r,t in records]))
    score = summary(rows)
    return dict(plan=PLAN,bank=BANK,results=rows,groups=score,
                propose=score["bj"]["passed"] >= 9 and score["it"]["passed"] >= 3)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:4]),int(sys.argv[4]))))
