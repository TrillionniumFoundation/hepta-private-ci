"""Freeze two real Energy4 coefficient snapshots and two causal gain checkpoints."""
import csv
from datetime import datetime
from hashlib import sha1, sha256
import json
from math import fsum, isfinite, sqrt, sumprod
import os
from pathlib import Path
import stat
import struct

from linear import Agent, CUTS, H, check, clip, direction, mean, ridge_stats, solve, squash

N, T, S = 628, 4032, 25
META = "b2d3f9ff9de21b246355cddfcc5a48f7db155af1f5bf9af19fe81ee8928d8791"


def sha(b):
    return sha256(b).hexdigest()


def dump(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def raw(path, size):
    p = Path(path).absolute()
    fd = os.open(os.sep,os.O_RDONLY|os.O_DIRECTORY)
    try:
        for part in p.parts[1:-1]:
            check(part not in (".",".."),"path")
            sub = os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd)
            fd = sub
        file = os.open(p.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    finally:
        os.close(fd)
    with os.fdopen(file,"rb") as f:
        st = os.fstat(file)
        check(stat.S_ISREG(st.st_mode) and 0 < st.st_size <= size,"size")
        data = f.read(size+1)
        check(len(data)==st.st_size,"changed")
        return data


def metadata(docs):
    data = raw(docs/"INPUTS.json",4096)
    check(sha(data)==META,"input metadata")
    return json.loads(data)


def bound(path, ref):
    data = raw(path,ref.get("size",ref.get("bytes")))
    check(sha(data)==ref["sha256"] and
          sha1(b"blob %d\x00"%len(data)+data).hexdigest()==ref["sha"],"input identity")
    return data


def records(files, old, meta):
    feeds = [bound(files/f"{k}.csv",info).replace(b"\r",b"")
             for k,info in enumerate(meta["old_sources"])]
    check(len(feeds)==2 and feeds[0]==feeds[1],"historical mirrors")
    head,*rows = feeds[0].splitlines()
    idx = next(csv.reader([head.decode("utf-8-sig")])).index("Appliances")
    blob = raw(old/"ISSUED.json",60000)
    check(sha(blob)==meta["old_issued"] and len(rows)==19735,"issuer")
    issued = json.loads(blob)
    receipt = issued["receipt"]
    check(issued["plan"]==meta["old_plan"] and issued["methods"][26]=="hidden_continuous"
          and issued["methods"][30]=="continuous","historical semantics")
    stream = raw(old/"stream"/"sealed.bin",receipt["bytes"])
    check(sha(stream)==receipt["stream"] and len(stream)==2912*N,"physical receipts")
    chain,prefix,target = sha256(),sha256(),sha256()
    count = 0
    previous = None
    def consume(n):
        nonlocal count,previous
        vals = []
        for row in rows[count:count+n]:
            parts = next(csv.reader([row.decode("ascii")],strict=True))
            now = datetime.fromisoformat(parts[0])
            check(previous is None or (now-previous).total_seconds()==600,"old clock")
            previous = now
            prefix.update(row+b"\n")
            count += 1
            vals.append(float(parts[idx]))
        return vals
    consume(T)
    for j in range(N):
        data = stream[j*2912:(j+1)*2912]
        check(count==T+j*S and struct.unpack_from("<II32s32s",data)==
              (j,count,prefix.digest(),chain.digest()),"old seal order")
        sig = sha256(data[:-32]).digest()
        check(data[-32:]==sig and sig.hex()==receipt["seals"][j],"seal")
        chain.update(sig)
        rows_j = [struct.unpack_from("<117d",data,72+i*936) for i in range(3)]
        check(all(all(map(isfinite,r)) for r in rows_j),"finite")
        yield j, rows_j
        observed = consume(24 if j==N-1 else S)
        vals = [observed[h-1] for h in H]
        target.update(struct.pack("<3d",*vals))
        yield j,[squash(y,r[0],r[1]) for r,y in zip(rows_j,vals,strict=True)]
    check(prefix.hexdigest()==receipt["prefix"] and chain.hexdigest()==receipt["chain"] and
          target.hexdigest()==issued["digest"]["targets"],"source accounting")


def capped(v):
    d = max(1.,4*fsum(map(abs,v)))
    return [x/d for x in v]


def features(r):
    return [x-.5 for x in r[81:93]] + list(r[24:40]) + list(r[64:72])


def row_score(coeffs,values):
    return .5+sumprod(coeffs,values)


def snapshot(history, r):
    # Equal 4I prior on both correction groups. Only the two specified source cuts.
    matrix = [features(v)[12:] for v,y in history]
    columns = list(zip(*matrix,strict=True))
    residual = [y-v[100] for v,y in history]
    gram = [[sumprod(a,b)+4*(i==j) for j,b in enumerate(columns)]
            for i,a in enumerate(columns)]
    rhs = [sumprod(a,residual) for a in columns]
    a = [v[:16] for v in gram[:16]]
    joint = solve(gram,rhs)
    beta = capped(solve(a,rhs[:16]))
    gamma = capped(joint[16:])
    # Solve A times adjustment = C gamma without inverting the matrix.
    sub = solve(a,[sumprod(v[16:],gamma) for v in gram[:16]])
    alpha = min(1.,max(0.,(1/256+fsum(v[79]*(y-v[80]) for v,y in history)) /
                             (1/128+fsum(v[79]**2 for v,y in history))))
    check(abs(alpha-r[75])<1e-10,"transfer scale")
    coef = list(r[12:24])+[u-alpha*v for u,v in zip(beta,sub)]+[alpha*x for x in gamma]
    check(len(coef)==36 and abs(fsum(coef[:12])-1.)<1e-10,"nominal model")
    out = clip(row_score(coef,features(r)))
    gap = abs(out-r[107])
    physical = abs(out-r[111])
    check(gap<1e-9 and physical<1e-5,"frozen anchor projection")
    return coef,gap,physical


def develop(files,old,meta):
    stream = iter(records(files,old,meta))
    history = [[] for _ in H]
    agents = {k:[Agent(k,ridge_stats()) for _ in H] for k in ("I1","search1")}
    models, rules, old_anchors, info = [], [], [], []
    trace = sha256()
    for j in range(N):
        i,vals = next(stream)
        check(i==j,"development")
        if j in CUTS:
            out = [snapshot(hist,r) for hist,r in zip(history,vals,strict=True)]
            M = [v[0] for v in out]
            I = {k:[list(a.stats) for a in group] for k,group in agents.items()}
            models.append(M)
            rules.append(I)
            info.append(dict(j=j,supervised=len(history[0]),model=sha(dump(M)),improvers=sha(dump(I)),
                analytic_gap=max(v[1] for v in out),physical_gap=max(v[2] for v in out),
                source_cost_per_lead={k:group[0].finish() for k,group in agents.items()}))
        candidates = [[agent.issue(j,r[111],direction(r[81:93],r[24:40]))
                       for agent,r in zip(group,vals,strict=True)] for group in agents.values()]
        trace.update(dump([j,candidates]))
        i,labels = next(stream)
        check(i==j,"settlement")
        anchor = j%32==31
        for group in agents.values():
            for a,y in zip(group,labels,strict=True):
                a.settle(j,y,anchor)
        if anchor:
            old_anchors.append([(features(r),direction(r[81:93],r[24:40]),y,r[111])
                                for r,y in zip(vals,labels)])
        else:
            for h,r,y in zip(history,vals,labels,strict=True):
                h.append((r,y))
    check(next(stream,None) is None and len(old_anchors)==19 and len(models)==len(rules)==2,
          "complete old replay")
    receipt = dict(cuts=info,development_trace=trace.hexdigest(),historical_steps=N,
                   per_lead={k:[a.finish() for a in group] for k,group in agents.items()})
    return models,rules,old_anchors,receipt
