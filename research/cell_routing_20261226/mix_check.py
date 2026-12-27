"""Rebuild all local Grams, native scores and controls. Never use test answers in fitting."""
from base64 import b64decode
from hashlib import sha256
import json
from pathlib import Path
import sys
from struct import unpack
from time import perf_counter_ns as clock

import numpy as np

from circuit_choice_check import check as previous,metrics
from circuit_panel import prepare,questions
from four_audit import one_head,score,tally
from four_input import mask
from four_sum import Four,VIEWS
from mix_decision import Decoder,apply,mask as decision
from mix_panel import make,novel,overlap
from open_admit import bp,decisions,direct
from open_decoder import body,require


def features(words):
    # Drop unused tail positions and the three repeated constants.
    columns = []
    for i,rows in enumerate(words):
        width = len(range(i,245,4))
        columns.append(np.array([[(x>>(k+1))&1 for k in range(width)] for x in rows],np.int64))
    return np.column_stack([*columns,np.ones(len(words[0]),np.int64)])


def fit(packets,receipts,mode):
    labels = packets[0]["base"]["train"][mode]
    require(all(p["base"]["train"][mode]==labels for p in packets),"same terminal events")
    codes = np.array([a or b for a,b in labels])
    x = features([p["base"]["words"][:64] for p in packets])[codes!=0]
    y = np.array([[(c>>j)&1 for j in VIEWS] for c in codes if c],np.int64).reshape(-1,4)
    n = len(y)
    sums = y.sum(axis=0)
    d = n*(y.T@y)-np.outer(sums,sums)
    u = n*(x.T@y)-np.outer(x.sum(axis=0),sums)
    h = u.T@u
    pieces = []
    offset = 0
    for i,r in enumerate(receipts):
        width = len(range(i,245,4))
        a = u[offset:offset+width]
        offset += width
        g = a.T@a
        require(g[np.triu_indices(4)].tolist()==r["panels"][mode]["gram"],"remote moments")
        pieces.append(g)
    require(offset==245 and not u[-1].any() and np.array_equal(sum(pieces),h),"aggregate")
    decoder = Decoder(n,sums.tolist(),d.tolist(),h.tolist())
    stats = dict(n=n,count=sums.tolist(),D=d.tolist(),H=h.tolist(),active=decoder.enabled,
                 coefficient_rows=decoder.integer())
    return decoder,x,y,u,stats


def native(p,r,prior,mode):
    require(p["view"]==r["view"]==prior["view"] and
            sha256(body(p)+b"\n").hexdigest()==r["input"],"pinned")
    base = p["base"]
    labels = [a or b for a,b in base["train"][mode]]
    values,proof = [],[]
    for k,cell in zip(VIEWS,r["panels"][mode]["cells"],strict=True):
        first = prior["panels"][mode]["cells"][k]["panels"][3][:3]
        require(cell["tool"]==k and len(cell["panels"])==4 and
                all(panel[:3]==first and panel[-1]==0 for panel in cell["panels"]),"reuse")
        w,_,stamp = one_head(base["words"],labels,k)
        raw = b64decode(cell["scores"],validate=True)
        v = list(unpack("<2048i",raw))
        require([score(w,t) for t in p["queries"]]==v and first[2]==stamp,"native")
        values.append(v)
        proof.append([sha256(raw).hexdigest(),[z[3] for z in cell["panels"]]])
    return list(zip(*values,strict=True)),proof


def more_metrics(goals,pred):
    widths = [g.bit_count() for g in goals]
    stats = {}
    for k in (3,4):
        g,p = zip(*((g,p) for g,p,w in zip(goals,pred,widths,strict=True) if w==k),strict=True)
        stats[str(k)] = tally(g,p)
    good = 4*stats["3"][1]+stats["4"][1]
    return dict(raw=tally(goals,pred),groups=stats,good=good,weight=5120)


def backends(x,y,z):
    train,labels,queries = [a.astype(np.float64) for a in (x,y,z)]
    times = {}
    scores = {}
    for tag,fn in (("ridge",direct),("bp",bp)):
        durations = []
        raw = fn(train,labels,queries)
        for j in range(5):
            start = clock()
            f = fn(train,labels,queries)
            durations.append(clock()-start)
            require(np.array_equal(f,raw),"same outputs")
        times[tag] = sorted(durations)[2]
        scores[tag] = [mask(a) for a in decisions(raw)]
    return scores,times


def evaluate(engine,sources,z,decoder,x,y,u,goals,is_new):
    require(len(sources)==4 and len(z)==len(goals),"positions")
    scores,times = backends(x,y,z)
    n = len(y)
    centered = n*z-x.sum(axis=0)
    nz = (centered@u).tolist()
    err = (4*n+np.abs(centered).sum(axis=1)).tolist()
    cert = flips = changed = maximum = 0
    coeff = decoder.integer()
    peak_accum = 0
    start = clock()
    for i,cols in enumerate(zip(*sources,strict=True)):
        direct_prediction,raw = engine.score(cols,15)
        row,known = decoder.certify(raw,nz[i],err[i])
        require(direct_prediction==row["direct"],"same threshold")
        if coeff is not None:
            value = apply(coeff,[*raw,1])
            require(decision(value)==row["corrected"],"integer comparisons")
            maximum = max(maximum,max(abs(v) for v in value))
            peak_accum = max(peak_accum,max(sum(abs(v*w) for v,w in zip(a,[*raw,1],strict=True))
                                            for a in coeff))
        for k,v in row.items():
            scores.setdefault(k,[]).append(v)
        cert += sum(known)
        flips += (row["corrected"]^row["exact"]).bit_count()
        changed += int(row["corrected"]!=row["exact"])
    times["audit"] = clock()-start
    scores["all"] = [15]*len(goals)
    scores["abc"] = [7]*len(goals)
    if is_new:
        results = {k:more_metrics(goals,v) for k,v in scores.items()}
    else:
        results = {k:metrics(goals,v,0) for k,v in scores.items()}
    audit = dict(certified=cert,positions=len(goals),changes=changed,flips=flips,
                 terminal_bits=1+maximum.bit_length(),accumulator_bits=1+int(peak_accum).bit_length(),
                 predictions={k:sha256(body(v)).hexdigest() for k,v in scores.items()})
    return scores,dict(measures=results,audit=audit,ns=times)


def compare(engine,mode,current,prior,results,old_frames,old_outputs):
    decoder,x,y,u,stats = fit(current,results,mode)
    streams,proof = zip(*(native(p,r,t,mode) for p,r,t in zip(current,results,prior,strict=True)),strict=True)
    z = features([p["queries"] for p in current])
    outputs,fresh = evaluate(engine,streams,z,decoder,x,y,u,[mask(g) for a,t,g in novel()],True)
    history = [previous(p,b,r,mode)[0] for p,b,r in zip(old_frames,prior,old_outputs,strict=True)]
    before = features([p["queries"] for p in old_frames])
    _,old = evaluate(engine,history,before,decoder,x,y,u,[mask(g) for a,t,g in questions()],False)
    win = fresh["measures"]["corrected"]["good"]>max(fresh["measures"][k]["good"]
                                                   for k in ("direct","all","abc","ridge","bp"))
    keep = old["measures"]["corrected"]["good"]>=old["measures"]["direct"]["good"]
    return dict(training=stats,fresh=fresh,earlier=old,scores=proof,clear=bool(win and keep)),outputs


def main(inputs,original,source,lib,out):
    prior = [json.loads((original/f"ram_{j}.json").read_bytes()) for j in VIEWS]
    old_outputs = [json.loads((original/f"newgroups_{j}.json").read_bytes()) for j in VIEWS]
    new_outputs = [json.loads((source/f"mixgroups_{j}.json").read_bytes()) for j in VIEWS]
    current = make(inputs)
    old_frames = [prepare(inputs,j) for j in VIEWS]
    engine = Four(lib)
    results = {}
    for mode in ("script","single"):
        results[mode],actions = compare(engine,mode,current,prior,new_outputs,old_frames,old_outputs)
        if mode=="script":
            plans = {k:actions[k] for k in ("direct","corrected")}
    result = dict(catalog=current[0]["catalog"],counts=overlap(novel()),runs=results,
                  actions=sha256(body(plans)).hexdigest())
    out.mkdir(mode=0o700)
    (out/"mix_score.json").write_bytes(body(result)+b"\n")
    (out/"mix_plans.json").write_bytes(body(plans)+b"\n")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
