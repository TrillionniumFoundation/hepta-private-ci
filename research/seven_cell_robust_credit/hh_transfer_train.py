"""One transfer arm per invocation. Fixed arms pay for no search at all."""
from collections import Counter
from datetime import timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np
import sklearn

from coverage_choices import run_engine
from retention_index import sample
from sklearn.ensemble import ExtraTreesRegressor
from exchangeable_train import WEIGHT
from household_risk import LOCK,route
from london_index import from_time
from memory_dev import matrix
from meter_rules import fit
from meter_source import HERE,check,packed
from quarter_bare import mapped
from retention_search import IMAGE,ORDER,engine
from weekly_data import examples
from weekly_dev import score
from weekly_enrich import fitted,values
from weekly_frozen import encode,load,infer
from weekly_swap import LOCK as WEEK,select

ARMS = "GHQJFL"
FIXED = {"F":"flat","L":"slow"}
INPUTS = ("HOUSEHOLD_TRANSFER_PLAN.md","hh_transfer_train.py","hh_transfer_meter.py","household_meter.py",
          "household_risk.py","household_cells.hepta","household_kernel.json","exchangeable_train.py",
          "exchangeable_cells.hepta","exchangeable_kernel.json","retention_index.json","retention_index.py",
          "coverage_choices.py","retention_search.py","meter_rules.py","meter_source.py","weekly_frozen.py",
          "weekly_data.py","weekly_dev.py","weekly_enrich.py","weekly_swap.py","weekly_cells.hepta",
          "weekly_kernel.json","memory_dev.py","memory_context.py","quarter_bare.py","london_index.py")


def digest(data):
    return sha256(data).hexdigest()


def sources():
    return {k:digest((HERE/k).read_bytes()) for k in INPUTS}


def group(folder,root,wave,g,arm,gepa,rank,price,weight):
    start = from_time(wave).date()
    a,b = [sample(folder,wave,g,part) for part in "AB"]
    scales = {col:fit(samples) for col,samples in a.items()}
    schedule = [[col,d["p"],d["shared"]["cut"]] for col,d in scales.items()]
    check([t[0] for t in schedule]==list(range(g+1,371,10)),"cohort order")
    left = matrix([(a,7)],scales,start)
    right = matrix([(b,42)],scales,start)
    _,y = examples(a,scales,start+timedelta(days=7))
    seed = 32150+g
    if arm in FIXED:
        search = tape = marks = None
        views = [FIXED[arm]]*37
        first = {}
    else:
        predictions = {}
        first = {}
        for view in ORDER:
            model = fitted("extra_direct",left[view],y,seed)
            first[view] = digest(encode(model))
            predictions[view] = values("extra_direct",model,right[view]).reshape(37,3,28)
        tape = {key:[None]*74 for key in ORDER}
        def cost(view,index):
            w,h = divmod(index,37)
            col,p,cut = schedule[h]
            rows = b[col][28*w:28*(w+1)]
            cache = [x for _,x,_ in rows]
            base = [int(x>cut) for x in cache]
            choice,_ = select(rank,predictions[view][h,w].tolist(),[0]*28,base)
            value = score(cache,[y for _,_,y in rows],p,choice)[0]
            if index<74:
                check(tape[view][index] in (None,value),"inconsistent evaluation")
                tape[view][index] = value
            return value
        search = run_engine(gepa,cost,g,"old")
        check(all(None not in row for row in tape.values()),"both search weeks")
        if arm in "GQ":
            views = [search["winner"]]*37
            marks = None
        else:
            views,marks = route(tape,search["winner"],2,price)
    # One matrix with one 35-column view per household for both fit segments.
    design = np.vstack([bank[view][h*n:(h+1)*n] for bank,n in [(left,112),(right,84)]
                        for h,view in enumerate(views)])
    _,later = examples(b,scales,start+timedelta(days=42))
    labels = np.vstack([y,later])
    check(design.shape==(7252,35) and labels.shape==(7252,4),"fit size")
    weeks = []
    if weight is not None:
        for bank in (a,b):
            for col,rows in bank.items():
                cut = scales[col]["shared"]["cut"]
                for j in range(0,len(rows),28):
                    n = sum(v>cut for _,v,_ in rows[j:j+28])
                    k = weight(n,1)
                    check(k==1+min(n,28-n),"training weight")
                    weeks.append(k)
        check(len(weeks)==259,"training length")
        model = ExtraTreesRegressor(n_estimators=48,min_samples_leaf=12,max_features=0.75,
                                    random_state=seed,n_jobs=1)
        model.fit(design,labels[:,1],sample_weight=np.repeat(np.asarray(weeks,dtype=float),28))
    else:
        model = fitted("extra_direct",design,labels,seed)
    data = encode(model)
    path = root/f"group{g}"
    with path.open("xb") as f:
        f.write(data)
    cold = load(path,digest(data),35)
    check(np.array_equal(values("extra_direct",model,design),infer("extra_direct",cold,design)),"reopen")
    return dict(group=g,prices=schedule,seed=seed,initial=first,search=search,views=views,
                panel=digest(packed(tape)) if tape else None,risks=marks,features=digest(design.astype("<f4").tobytes()),
                weights=digest(packed(weeks)),artifact=digest(data),size=len(data))


def train(folder,root,wave,arm,weekly,native,weights,wheel):
    check(wave in range(3) and arm in tuple(ARMS),"trial")
    frozen = sources()
    root.mkdir()
    gepa = engine(wheel) if arm not in FIXED else None
    fds = []
    count = Counter()
    def billed(fn,name):
        def invoke(*args):
            count[name] += 1
            return fn(*args)
        return invoke
    try:
        rank = risk = weight = None
        if gepa is not None:
            rank = billed(mapped(weekly,WEEK,"weekly",fds)["weekly_key"],"rank")
        if arm in "HJ":
            risk = billed(mapped(native,LOCK,"household",fds)["household_risk"],"risk")
        if arm in "QJ":
            weight = billed(mapped(weights,WEIGHT,"exchangeable",fds)["exchangeable_weight"],"weight")
        groups = [group(folder,root,wave,g,arm,gepa,rank,risk,weight) for g in range(10)]
    finally:
        while fds:
            os.close(fds.pop())
    calls = sum(r["search"]["calls"] for r in groups if r["search"] is not None)
    check(count["rank"]==28*calls and count["risk"]==2220*(arm in "HJ"),"billing")
    check(count["weight"]==2590*(arm in "QJ") and frozen==sources(),"weight and code")
    return dict(frozen=frozen,wave=wave,arm=arm,groups=groups,gepa=IMAGE if gepa is not None else None,
                numpy=np.__version__,sklearn=sklearn.__version__,metric_calls=calls,native=count,
                trees=[2880*int(gepa is not None),480])


if __name__=="__main__":
    os.umask(0o077)
    folder,root,wave,arm,*paths = sys.argv[1:]
    result = train(Path(folder),Path(root),int(wave),arm,*map(Path,paths))
    sys.stdout.buffer.write(packed(result))
