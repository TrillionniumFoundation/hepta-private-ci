"""Separate threshold coverage from error ranking for locked action/value/risk rows."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from evaluate_compact import locked
from head_fit import gap, heads, panel
from head_profile import Q
from prefix import DOMAINS,HERE,require

PIN = "5b3ca5a15fcc34f17599d25e98eaac1a040ce1e2519408e5ff5e3c9881c77342"


def register():
    raw = (HERE/"head_lock.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"head registration")
    report = json.loads(raw)
    for name,h in report["code"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==h,"source file")
    return report


def prepare(root,folder,d,record):
    m = np.load(folder/(d+".npy"),allow_pickle=False)
    meta = record[d]
    require(m.shape==(len(m),65) and m.dtype==np.int64,"weights")
    roster = {}
    for level,(r,_) in meta["thresholds"].items():
        h = heads(d,meta["profile"],m,r)
        require(h.key.hex()==meta["heads"][level],"parameter digest")
        roster[level] = h
    prior = locked()[d]
    p,x = panel(root,d,prior["columns"],"score")
    require(prior["manifest"]==meta["profile"] and m.shape[0]==p.actions+2,"manifest")
    scores = x.astype(np.int64)@m.T
    require((np.abs(scores)<=8*Q).all() and
            ((scores[:,-2:]>=0)&(scores[:,-2:]<=Q)).all(),"Q24 scores")
    return roster,p,x,scores


def summarize(p,y,keep):
    wrong = y!=p.y
    accepted = int(keep.sum())
    missed = keep & (p.y!=0) & (y==0)
    false_call = keep & (p.y==0) & (y!=0)
    bad = int((keep & wrong).sum())
    groups = []
    for g in np.unique(p.group):
        where = p.group==g
        a = int((where&keep).sum())
        c = int((where&keep&wrong).sum())
        groups.append([int(where.sum()),a,c])
    return dict(accepted=accepted,errors=bad,coverage=accepted/len(y),
                error_rate=bad/accepted if accepted else None,
                tools_accepted=int((keep & (p.y!=0)).sum()),
                missed_tool=int(missed.sum()),false_call=int(false_call.sum()),
                group_counts=groups)


def label_stats(p,scores,meta):
    y = scores[:,:-2].argmax(axis=1)
    margins = gap(scores)
    risks = scores[:,-1]
    value = scores[:,-2]
    r = {"all":summarize(p,y,np.ones(len(y),bool))}
    for label,target,estimate,average in (("risk",y!=p.y,risks,meta["crossfit_errors"]),
                                        ("value",p.success,value,meta["train_success"])):
        r[label+"_brier"] = {"model":float(np.mean((estimate/Q-target)**2)),
                              "constant":float(np.mean((average/meta["rows"]-target)**2))}
    for level,(u,m) in meta["thresholds"].items():
        selected = risks<=u
        k = int(selected.sum())
        same = np.zeros(len(y),bool)
        same[np.argsort(-margins,kind="stable")[:k]] = True
        r[level] = {"head":summarize(p,y,selected),
                    "gap_calibrated":summarize(p,y,margins>=m),
                    "gap_matched":summarize(p,y,same)}
    a = r["50"]["head"]
    b = r["50"]["gap_matched"]
    r["pass"] = bool(a["tools_accepted"]>0 and a["accepted"]==b["accepted"] and
                     a["errors"]*len(y)<r["all"]["errors"]*a["accepted"] and
                     a["errors"]<=b["errors"])
    return r


def main(root,folder):
    record = register()
    report = {"lock":PIN,"code":sha256((HERE/"head_eval.py").read_bytes()).hexdigest()}
    flags = []
    for d in DOMAINS:
        _,p,_,scores = prepare(root,folder,d,record)
        report[d] = {}
        for tag,keep in (("all",np.ones(len(p.y),bool)),("o4",p.source==3)):
            row = label_stats(p.subset(keep),scores[keep],record[d])
            report[d][tag] = row
            flags.append(row["pass"])
    report["pass"] = all(flags)
    print(json.dumps(report,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(*(Path(a) for a in sys.argv[1:]))
