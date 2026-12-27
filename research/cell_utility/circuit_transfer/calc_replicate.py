"""A locked zero-sum transfer schedule and public cross-corpus learning experiment."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha1,sha256
from pathlib import Path
import json
import os
import re
import sys

import numpy as np
import calc_actions as a

p = a.p
check = p.check
SOURCE = "23ee9f8525a080a010174a06f421c2da8f3160bd"
EVENTS = (11,10,9,3)
FOUR = (15,14,13,11,7)
MASKS = tuple(sorted(set(EVENTS+FOUR)))
PAY = (433,-200,-663,430)
SCALE = 100000
BASES = ("difference","sum","product","ratio")
TAGS = ("source","reverse","shuffled")


def norm(text):
    return " ".join(text.lower().split())


def split(text):
    cleaned = text.strip()
    cuts = list(re.finditer(r"(?<=[.!])\s+",cleaned))
    if not cuts:
        return cleaned,""
    return cleaned[:cuts[-1].start()],cleaned[cuts[-1].end():]


def answers(row):
    values = set()
    for z in row["lSolutions"]:
        try:
            if type(z) in (int,str):
                values.add(F(z.strip().replace(",","") if isinstance(z,str) else z))
        except (ZeroDivisionError,ValueError):
            pass
    return values


def selected(rows,seen):
    out,internal,why = [],set(),Counter(example=0,previous=0,duplicate=0)
    for i,row in enumerate(rows):
        text = row["sQuestion"]
        key = norm(text)
        if row["iIndex"]==1232857298:
            why["example"] += 1
        elif key in seen:
            why["previous"] += 1
        elif key in internal:
            why["duplicate"] += 1
        else:
            internal.add(key)
            out.append((i,text))
    check(len(out)+sum(why.values())==len(rows))
    return out,why


def checked_actions(text):
    # Preserve the original 18-character scalar bound. Invalid operations count as failures.
    try:
        return a.actions(text)
    except ValueError as err:
        if str(err)!="number":
            raise
        return [None]*4


def frozen(svamp):
    rows,truth = a.read(svamp)
    ids = [j for j in range(len(rows)) if j%4!=2]
    x = np.stack([a.vector(*rows[j]) for j in ids])
    y = np.asarray([a.reward(rows[j][0],truth(j)) for j in ids])
    state = a.Moments()
    state.add(x,y)
    return rows,a.merge([state]),len(ids)


def simulate(order,x,truth,w0,seal):
    n = len(x)
    check(sorted(order)==list(range(n)))
    peers = [a.Moments() for _ in range(4)]
    y = np.zeros((n,4),dtype=int)
    log = {m:np.full(n,-1,dtype=int) for m in MASKS}
    old = a.pick(x,w0)
    extra = np.zeros(4,dtype=int)
    summaries = []
    for b in range(8):
        ids = np.array([j for pos,j in enumerate(order) if pos*8//n==b])
        for m in MASKS:
            model = a.merge([s for k,s in enumerate(peers) if (m>>k)&1])
            log[m][ids] = a.pick(x[ids],model)
        batch = [[int(i),int(old[i]),[int(log[m][i]) for m in MASKS]] for i in ids]
        digest = p.digest(batch)
        seal(b,batch)
        check(p.digest(batch)==digest)
        summaries.append(digest)
        for j in ids:
            y[j] = truth(int(j))
        if b==7:
            break
        for k in range(4):
            at = ids[ids%4==k]
            peers[k].add(x[at],y[at,:])
            extra[k] += 3*len(at)
    check(all(min(z)>=0 for z in log.values()))
    base = y[:,0]
    def score(picked,mask):
        delta = picked-base
        earned = [int(picked[k::4].sum()) for k in range(4)]
        spent = [int(extra[k]) if (mask>>k)&1 else 0 for k in range(4)]
        gross = [int(delta[k::4].sum()) for k in range(4)]
        net = [SCALE*g-500*c for g,c in zip(gross,spent,strict=True)]
        return dict(hits=sum(earned),owners=earned,extra=spent,net=net,
                    new=int((delta>0).sum()),lost=int((delta<0).sum()))
    outputs = {str(m):score(y[np.arange(n),choices],m) for m,choices in log.items()}
    simple = {name:int(y[:,k].sum()) for k,name in enumerate(BASES)}
    return dict(masks=outputs,policies=simple,baseline_by_owner=[int(base[k::4].sum()) for k in range(4)],
                frozen=score(y[np.arange(n),old],0),oracle=int(y.max(axis=1).sum()),seals=summaries)


def evaluate(panels,masks,n):
    cases = [panel["masks"][str(m)] for panel in panels.values() for m in masks]
    floor = [min(c["net"][k] for c in cases) for k in range(4)]
    fixed = [p*n for p in PAY]
    check(sum(fixed)==0)
    after = [x+v for x,v in zip(floor,fixed,strict=True)]
    total = min(sum(c["net"]) for c in cases)
    check(sum(floor)==sum(after)<=total)
    top = max(panels["source"]["policies"].values())
    frozen_hits = panels["source"]["frozen"]["hits"]
    return dict(cases=len(cases),gross_floor=floor,fixed=fixed,after=after,
        new_agreement_possible=sum(floor)>=0,worst_surplus=total,
        worst_vs_best_constant=min(c["hits"] for c in cases)-top,
        worst_vs_frozen=min(c["hits"] for c in cases)-frozen_hits,
        passes=total>0 and min(after)>=0)


def report(gsm,svamp,path,folder=None):
    raw = path.read_bytes()
    check(len(raw)==598951 and sha1(b"blob 598951\0"+raw).hexdigest()==SOURCE)
    data = json.loads(raw,parse_float=str)
    source = p.data(gsm)
    prior,w0,examples = frozen(svamp)
    known = {norm(json.loads(v)["question"]) for file in ("train","test") for v in source[file]}
    known.update(norm(t+" "+q) for t,q in prior)
    rows,reasons = selected(data,known)
    x = np.stack([a.vector(*split(text)) for _,text in rows])
    def truth(j):
        i,text = rows[j]
        ok = answers(data[i])
        return [int(value in ok) for value in checked_actions(text)]
    n = len(rows)
    ids = list(range(n))
    ordered = sorted(ids,key=lambda j:sha256(split(rows[j][1])[0].encode()).digest())
    if folder is not None:
        folder.mkdir(exist_ok=False,mode=0o700)
    panels = {}
    for label,order in zip(TAGS,(ids,ids[::-1],ordered),strict=True):
        def seal(b,records):
            if folder is not None:
                with (folder/(label+str(b)+".json")).open("xb") as f:
                    f.write(p.canonical(records).encode())
                    f.flush()
                    os.fsync(f.fileno())
        panels[label] = simulate(order,x,truth,w0,seal)
        for k in ("policies","frozen","oracle","baseline_by_owner"):
            check(panels[label][k]==panels["source"][k])
    primary = evaluate(panels,EVENTS,n)
    return dict(n=n,excluded=reasons,rows=len(data),panels=panels,primary=primary,
              four=evaluate(panels,FOUR,n),frozen_sources=examples,frozen_prior_actions=4*examples,
              missing_answer=sum(not answers(data[i]) for i,t in rows),
              insufficient=sum(len(re.findall(p.DIGITS,t))<2 for i,t in rows),
              out_of_range=sum(any(len(v)>18 for v in re.findall(p.DIGITS,t)[:2]) for _,t in rows),
              scale=SCALE,passed=primary["passes"],production=False,settlement=False)


if __name__=="__main__":
    print(p.canonical(report(*map(Path,sys.argv[1:]))))
