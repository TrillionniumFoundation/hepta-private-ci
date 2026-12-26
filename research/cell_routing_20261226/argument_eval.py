"""Evaluate exact parameter objects with either logged actions or independent frozen routing."""
import json
from pathlib import Path
import sys

import numpy as np

from argument_fit import recover
from argument_model import ARMS,all_true,decode
from argument_route import FILES as ROUTE
from argument_stage import load,KINDS
from lexical_fit import clock
from method_data import NONE,sha
from method_eval import paired
from method_stage import sources
from prefix import HERE,require

FITS = ("argument_fit1.json","argument_fit2.json")
FILES = (*ROUTE,*FITS,"argument_eval.py","method_eval.py")


def read(path,work):
    r = json.loads((path/"test.json").read_text())
    require(r["code"]==sources(ROUTE),"route source")
    d = load(path,"test",r["identity"])
    route = np.load(path/"route.npy",allow_pickle=False)
    require(r["route"]==sha(route),"route")
    trained = []
    for f in FITS:
        a = json.loads((HERE/f).read_text())
        b = json.loads((work/f).read_text())
        a.pop("ns")
        b.pop("ns")
        require(a==b,"frozen weights")
        trained.append(a)
    require(trained[0]==trained[1],"training order")
    return d,route,r


def episode(d,route,ok):
    call = d.truth!=NONE
    take = route!=NONE
    exact = np.zeros(len(call),bool)
    used = d.chosen==route[d.call]
    require(np.array_equal(d.call[used],np.flatnonzero(take)),"predicted rows")
    exact[take] = ok[used]&(d.chosen[used]==d.truth[take])
    good0 = ~take&~call
    count = lambda mask:np.bincount(d.group[mask],minlength=int(d.group[-1])+1)
    success = count(~(exact|good0))==0
    details = np.column_stack([count(~call),count(call),count(good0),count(exact),success.astype(int)])
    return dict(exact=int(exact.sum()),correct_skip=int(good0.sum()),perfect=int(success.sum()),
                balanced=float((exact.sum()/call.sum()+good0.sum()/(~call).sum())/2) if call.any() and (~call).any() else None,
                all_decisions=int((exact|good0).sum())),details


def diagnose(d,route,ix):
    orig = d.chosen==d.truth[d.call]
    predicted = d.chosen==route[d.call]
    aligned = orig&predicted
    assoc = np.repeat(np.arange(len(orig)),np.diff(d.field_end))
    correct = (ix==d.target)&(d.target>=0)
    possible = d.target>=0
    obj = all_true(correct,d.field_end)&(d.extra==0)&orig
    upper = all_true(possible,d.field_end)&(d.extra==0)&orig
    omitted = ix==d.bound[:-1]
    missing = d.target==d.bound[:-1]
    required = d.optional==0
    empty = all_true(omitted,d.field_end)
    actual_empty = all_true(missing,d.field_end)&(d.extra==0)
    valid = all_true(~required|~omitted,d.field_end)
    valid_true = all_true(~required|~missing,d.field_end)&(d.extra==0)
    require(np.all(obj<=upper) and np.all(np.where(orig,True,d.extra==0)) and
            np.all((ix>=d.bound[:-1])&(ix<d.bound[1:])),"fields")
    def parts(m):
        return dict(total=int(m.sum()),correct=int((m&correct).sum()),supported=int((m&possible).sum()),
                    actual_present=int((m&~missing).sum()),written=int((m&~omitted).sum()),
                    written_correct=int((m&correct&~missing).sum()))
    def req(m):
        return dict(n=int(m.sum()),exact=int((m&obj).sum()),max_exact=int((m&upper).sum()),
                    empty_schema=int((m&(np.diff(d.field_end)==0)).sum()),out_of_schema=int((m&(d.extra>0)).sum()),
                    empty_target=int((m&actual_empty).sum()),invalid_target=int((m&~valid_true).sum()),
                    exact_nonempty=int((m&obj&~actual_empty).sum()),exact_valid=int((m&obj&valid).sum()),
                    proposed_empty=int((m&empty).sum()),invalid=int((m&~valid).sum()))
    parts0 = dict(all=parts(orig[assoc]),required=parts(orig[assoc]&required),optional=parts(orig[assoc]&~required))
    for j,k in enumerate(KINDS):
        parts0[k] = parts(orig[assoc]&(d.kind==j))
    sections = dict(all=req(orig),seen=req(orig&(d.known==1)),unseen=req(orig&(d.known==0)),
                    routed=req(aligned),routed_seen=req(aligned&(d.known==1)),routed_unseen=req(aligned&(d.known==0)))
    extra = dict(issued=int(predicted.sum()),empty=int((empty&predicted).sum()),
                 invalid=int((predicted&~valid).sum()),wrong_method_or_extra=int((predicted&~orig).sum()))
    totals = {}
    for k,a in (("routed",route),("given",d.truth)):
        s,t = episode(d,a,obj)
        z,_ = episode(d,a,upper)
        totals[k] = s,z,t
    require(totals["routed"][0]["exact"]==sections["routed"]["exact"] and
            totals["given"][0]["exact"]==sections["all"]["exact"],"episode")
    return dict(fields=parts0,requests=sections,emissions=extra,
                scores={k:v for k,(v,_,_) in totals.items()},bound={k:v for k,(_,v,_) in totals.items()},
                choices=sha((ix-d.bound[:-1]).astype("<i4"))),{k:v for k,(_,_,v) in totals.items()}


def evaluate(path,work,reverse):
    d,pred,record = read(path,work)
    heads = recover(work/FITS[int(reverse)])
    doc = dict(code=sources(FILES),stage=record,models={},pairs={},ns={})
    doc["ns"]["stage"] = record.pop("ns")
    totals = {}
    for k in reversed(ARMS) if reverse else ARMS:
        a = clock()
        ix,ties = decode(d,heads[k])
        b = clock()
        report,totals[k] = diagnose(d,pred,ix)
        doc["models"][k] = dict(ties=ties,**report)
        doc["ns"][k] = dict(predict=(b-a).tolist(),measure=(clock()-b).tolist())
    for split in ("routed","given"):
        for arm in ("direct","softmax","default"):
            a,b = totals[arm][split],totals["bp"][split]
            paired0 = paired(a,b,52848)
            # Resample dialogue clusters, retaining every decision from each sampled dialogue.
            delta = a[:,3]-b[:,3]
            rng = np.random.default_rng(52848)
            draws = np.concatenate([delta[rng.integers(len(a),size=(100,len(a)))].sum(axis=1) for _ in range(20)])
            paired0.update(exact_delta=int(delta.sum()),exact_interval=np.quantile(draws,[0.025,0.975]).tolist())
            doc["pairs"][split+"/"+arm+" minus bp"] = paired0
    return doc


if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3]))),
                     sort_keys=True,separators=(",",":")))
