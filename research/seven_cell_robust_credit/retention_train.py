"""Fit on A, query the GEPA adapter on B, freeze all decisions, then fit on A+B."""
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import sklearn

from london_index import from_time
from memory_dev import matrix
from meter_rules import fit
from meter_source import HERE,check,packed
from quarter_bare import mapped
from retention_bound import LEVELS,LOCK
from retention_index import sample
from retention_search import IMAGE,ORDER,engine,judges,optimize
from weekly_data import examples
from weekly_dev import score
from weekly_enrich import fitted,values
from weekly_frozen import encode,load,infer
from weekly_swap import LOCK as WEEK,select

SOURCES = ("retention_bound.py","retention_index.py","retention_index.json","retention_search.py",
           "retention_train.py","retention_worker.py","retention_service.py","retention_check.py",
           "retention_kernel.json","retention_cells.hepta","RETENTION_PLAN.md","memory_context.py",
           "memory_dev.py","meter_rules.py","meter_source.py","quarter_bare.py","london_index.py",
           "weekly_kernel.json","weekly_cells.hepta","weekly_swap.py","weekly_data.py",
           "weekly_frozen.py","weekly_enrich.py","weekly_dev.py","weekly_verify.py","london_check.py")


def digest(data):
    return sha256(data).hexdigest()


def source_lock():
    return {p:digest((HERE/p).read_bytes()) for p in SOURCES}


def path(root,g,name):
    check(g in range(10) and name in ORDER,"path")
    return root/f"{g}-{name}.nodes"


def chain(wave):
    k = 1
    links = []
    totals = Counter()
    last = 1
    for z in range(wave):
        fp = (HERE/f"retention_fit{z}.json").read_bytes()
        rp = (HERE/f"retention_results{z}.json").read_bytes()
        fit,settled = json.loads(fp),json.loads(rp)
        check(fit["sequence"]==links and fit["k"]==k and settled["training"]==digest(fp),"sequence")
        check(settled["wave"]==fit["wave"]==z and len(settled["groups"])==10,"scope")
        for block,table in zip(fit["training"],settled["groups"],strict=True):
            for anchor in ("D","G"):
                for level,key in zip(LEVELS,block["search"]["choices"][anchor],strict=True):
                    totals[level] += table[key]["loss"]
        h = LEVELS.index(k)
        possible = LEVELS[max(h-1,0):h+2]
        last,k = k,min(possible,key=lambda v:(totals[v],v!=k,v))
        links.append([digest(fp),digest(rp)])
    return links,last,k


def learn(folder,root,wave,g,gepa,rank,judge,stats):
    start = time.process_time_ns()
    first = from_time(wave).date()
    a,b = (sample(folder,wave,g,t) for t in ("A","B"))
    models = {col:fit(rows) for col,rows in a.items()}
    table = [[col,m["p"],m["shared"]["cut"]] for col,m in models.items()]
    check([row[0] for row in table]==list(range(g+1,371,10)),"series")
    left = matrix([(a,7)],models,first)
    right = matrix([(b,42)],models,first)
    _,y = examples(a,models,first+timedelta(days=7))
    check(y.shape==(4144,4),"A")
    seed = 32150+g
    prediction = {}
    a_models = {}
    stats["prepare"] += time.process_time_ns()-start
    for name in ORDER:
        start = time.process_time_ns()
        reg = fitted("extra_direct",left[name],y,seed)
        a_models[name] = digest(encode(reg))
        prediction[name] = values("extra_direct",reg,right[name]).reshape(37,3,28)
        stats["fit_A"] += time.process_time_ns()-start
    def measure(name,i):
        w,pos = divmod(i,37)
        col,price,cut = table[pos]
        block = b[col][28*w:28*w+28]
        x = [row[1] for row in block]
        ref = [int(u>cut) for u in x]
        picked,_ = select(rank,prediction[name][pos,w].tolist(),[0]*28,ref)
        return score(x,[row[2] for row in block],price,picked)[0]
    start = time.process_time_ns()
    panel,info = optimize(gepa,measure,g)
    stats["GEPA"] += time.process_time_ns()-start
    start = time.process_time_ns()
    info.update(judges(panel,info["gepa"],judge))
    info["household_commitment"] = digest(packed(panel))
    stats["Hepta"] += time.process_time_ns()-start
    locked = digest(packed(info))
    start = time.process_time_ns()
    _,later = examples(b,models,first+timedelta(days=42))
    data = np.vstack((y,later))
    check(data.shape==(7252,4),"fit")
    files = {}
    for name in ORDER:
        full = np.vstack((left[name],right[name]))
        reg = fitted("extra_direct",full,data,seed)
        content = encode(reg)
        artifact = path(root,g,name)
        with artifact.open("xb") as f:
            f.write(content)
        cold = load(artifact,digest(content),35)
        check(np.array_equal(values("extra_direct",reg,full),infer("extra_direct",cold,full)),"cold")
        files[name] = dict(sha256=digest(content),bytes=len(content),width=35)
    check(digest(packed(info))==locked,"decision")
    stats["refit_and_check"] += time.process_time_ns()-start
    return dict(group=g,seed=seed,prices_and_cuts=table,search=info,files=files,initial=a_models)


def train(folder,root,retention,weekly,wheel,wave):
    check(wave in range(3),"wave")
    links,old,k = chain(wave)
    frozen = source_lock()
    root.mkdir()
    stats = Counter()
    gepa = engine(wheel)
    handles = []
    calls = Counter()
    def count(fn,key):
        def call(*args):
            calls[key] += 1
            return fn(*args)
        return call
    try:
        judge = count(mapped(retention,LOCK,"retention",handles)["retention_score"],"judge")
        rank = count(mapped(weekly,WEEK,"weekly",handles)["weekly_key"],"rank")
        groups = [learn(folder,root,wave,g,gepa,rank,judge,stats) for g in range(10)]
    finally:
        while handles:
            os.close(handles.pop())
    n = sum(item["search"]["calls"] for item in groups)
    check(calls["rank"]==28*n and calls["judge"]==10*sum(
        len(item["search"]["accepted"]) for item in groups),"native calls")
    check(frozen==source_lock() and (links,old,k)==chain(wave),"pins")
    (root/"timing_ns").write_bytes(packed(stats))
    return dict(frozen=frozen,k=k,previous=old,sequence=links,wave=wave,phase="A+B",
                numpy=np.__version__,sklearn=sklearn.__version__,package=IMAGE,
                training=groups,metric_calls=n,native=calls)


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(train(*map(Path,sys.argv[1:6]),int(sys.argv[6])),sort_keys=True,separators=(",",":")))
