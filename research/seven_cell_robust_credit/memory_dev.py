"""Retrospective representation ablation on the four disclosed London waves."""
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np

from london_index import sample,from_time
from memory_context import MODES,features
from meter_source import HERE,check
from quarter_bare import mapped
from weekly_data import windows,build
from weekly_dev import score
from weekly_enrich import fitted,values
from weekly_swap import LOCK,select


def matrix(blocks,models,first):
    pool = {k:[] for k in MODES}
    for origin,days in blocks:
        for col,rows in origin.items():
            past = []
            for x,_ in windows(rows,first+timedelta(days=days)):
                inputs = features(x,past,models[col]["p"],first.weekday())
                for key in MODES:
                    pool[key].append(inputs[key])
                past.append(x)
    return {k:np.vstack(v) for k,v in pool.items()}


def group(folder,w,g,fn):
    first = from_time(w).date()
    a,b,c = [sample(folder,w,g,key) for key in ("A","B","C")]
    x,y,models = build([a,b],first)
    trained = matrix([(a,7),(b,42)],models,first)
    query = matrix([(c,70)],models,first)
    check(np.array_equal(trained["old"][:,:21],x),"identity")
    tasks = []
    for col,rows in c.items():
        m = models[col]
        for old,actual in windows(rows,first+timedelta(days=70)):
            ref = [int(v>m["shared"]["cut"]) for v in old]
            tasks.append((old,actual,m["p"],ref))
    reports = {}
    for key in MODES:
        model = fitted("extra_direct",trained[key],y,32150+g)
        predictions = values("extra_direct",model,query[key])
        tape = sha256()
        summary = Counter()
        for row,(old,actual,p,ref) in zip(predictions,tasks,strict=True):
            bits,_ = select(fn,row.tolist(),[0]*28,ref)
            check(sum(bits)==sum(ref),"meter")
            tape.update(bytes(bits))
            amount,hits = score(old,actual,p,bits)
            summary.update(loss=amount,hits=hits,reads=sum(bits))
        reports[key] = dict(**summary,actions=tape.hexdigest())
    return reports


def main(folder,native,w):
    handles = []
    check(0<=w<=3,"exposed waves only")
    try:
        fn = mapped(native,LOCK,"weekly",handles)["weekly_key"]
        parts = [group(folder,w,g,fn) for g in range(10)]
    finally:
        while handles:
            os.close(handles.pop())
    reference = json.loads((HERE/f"london_results{w}.json").read_bytes())
    for group_row,original in zip(parts,reference["groups"],strict=True):
        check(all(group_row["old"][field]==original["D"][field] for field in ("loss","hits","reads")),
              "prior D")
    sums = {}
    for tag in MODES:
        sums[tag] = {field:sum(t[tag][field] for t in parts) for field in ("loss","hits","reads")}
        sums[tag]["wins"] = sum(t[tag]["loss"]<t["old"]["loss"] for t in parts)
    return dict(groups=parts,totals=sums,wave=w,calls=51800*len(MODES))


if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3])),
                     sort_keys=True,separators=(",",":")))
