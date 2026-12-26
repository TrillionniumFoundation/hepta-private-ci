"""Freeze predictions from a train-only table and causal features before controller scoring."""
from bisect import bisect_right
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from datetime import datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import io
import math
from pathlib import Path
import struct
import sys
import time
import zipfile

import numpy as np
import sklearn
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from share_core import PLAN, Q, digest, encode, require, save

INPUTS = {
    360: "d4a64013fb385288a8a48d9d193ca7079b2e1bbddf6f8d458feb8c08ab2b8a2a",
    501: "b04da438b2f331ac0ffd45aebdfec0d20d2367feb5f6948c4b1f7ce1191e33c4",
}
ITALY = ("CO(GT)", "C6H6(GT)", "NOx(GT)", "NO2(GT)")
SEED = 264811
LAGS = (0, 1, 2, 3, 6, 12, 24)
# Causal data for one prediction. Feedback is kept separately.
PACK = struct.Struct(">3B7H")
HOUR = timedelta(hours=1)


def reading(s):
    t = s.strip().replace(",",".")
    if t in {"NA","NaN",""}:
        return None
    x = Decimal(t)
    if x == -200:
        return None
    z = x*1000
    require(x.is_finite() and z == int(z) and z >= 0, "units")
    return int(z)


def open_tables(root):
    for number, pin in INPUTS.items():
        require(digest(root/f"uci{number}.zip") == pin, "source identity")
    with zipfile.ZipFile(root/"uci360.zip") as z:
        data = z.read("AirQualityUCI.csv")
    rows = [r for r in csv.DictReader(io.StringIO(data.decode("latin-1")), delimiter=";")
            if r["Date"].strip()]
    require(len(rows) == 9357, "rows")
    dates = [datetime.strptime(r["Date"]+" "+r["Time"], "%d/%m/%Y %H.%M.%S") for r in rows]
    for i, column in enumerate(ITALY):
        yield ("it"+str(i), column, dates, [reading(r[column]) for r in rows],
               len(rows)*2//3, sha256(data).hexdigest())
    with zipfile.ZipFile(root/"uci501.zip") as z:
        table = z.read("PRSA2017_Data_20130301-20170228.zip")
    with zipfile.ZipFile(io.BytesIO(table)) as z:
        files = sorted(e.filename for e in z.infolist() if "__MACOSX/" not in e.filename
                       and e.filename.endswith(".csv"))
        require(len(files) == 12, "stations")
        begin = datetime(2013,3,1)
        for i, file in enumerate(files):
            raw = z.read(file)
            name = None
            dates, values = [], []
            for j, r in enumerate(csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))):
                t = datetime(*(int(r[k]) for k in ("year","month","day","hour")))
                if j == 0:
                    name = r["station"]
                require(t == begin+j*HOUR and int(r["No"]) == j+1 and r["station"] == name, "grid")
                dates.append(t)
                values.append(reading(r["PM2.5"]))
            require(len(values) == 35064 and name.isalpha(), "station extent")
            yield (f"bj{i:02}", name, dates, values, (datetime(2016,1,1)-begin)//HOUR,
                   sha256(raw).hexdigest())


def bins(sample, cut, n):
    # Split each side at its empirical inverse CDF. Equality moves to the higher bin.
    def limits(a):
        require(len(a) >= n, "side support")
        return [a[(j*len(a)-1)//n] for j in range(1,n)]
    return [limits([x for x in sample if x < cut]), limits([x for x in sample if x >= cut])]


def cell_keys(v, j, group, fine, cut, hour):
    x = v[j]
    z = v[j-1] if j else None
    def bucket(edges):
        n = len(edges[0])+1
        if x is None:
            return 2*n
        high = int(x >= cut)
        return high*n + bisect_right(edges[high], x)
    lag = 3 if x is None or z is None else 1+int(x > z)-int(x < z)
    return bucket(group), lag, hour//6, bucket(fine)


def representation(v, j, hour, median):
    raw = [v[j-k] if j >= k else None for k in LAGS]
    series = [(median if x is None else x)/1000 for x in raw]
    angle = 2*math.pi*hour/24
    return series + [int(x is None) for x in raw] + [series[0]-x for x in series[1:]] + [
        math.sin(angle), math.cos(angle)]


def ratio(parent, child=None):
    count, yes = parent
    p = Fraction(2*yes+1, 2*count+2)
    if child is not None:
        n,y = child
        p = (y+16*p)/(n+16)
    return max(1, min(Q-1, int(Q*p+Fraction(1,2))))


def table_key(k):
    b, lag, clock, fine = k
    return ("p",b), ("l",b,lag), ("h",b,clock), ("f",b,fine)


def fit_task(args):
    root, record = args
    tag, name, dates, v, split, source = record
    started = time.perf_counter()
    fit = sorted(x for x in v[:split] if x is not None)
    median = fit[(len(fit)-1)//2]
    cut = median if tag.startswith("it") else 75000
    group, fine = bins(fit,cut,16), bins(fit,cut,64)
    train = [j for j in range(split-1) if v[j+1] is not None]
    test = range(split,len(v)-1)
    require(max(train)+1 < min(test), "cut")
    counts = defaultdict(lambda: [0,0])
    def keys(j):
        return cell_keys(v,j,group,fine,cut,dates[j].hour)
    for j in train:
        for key in table_key(keys(j)):
            counts[key][0] += 1
            counts[key][1] += int(v[j+1] >= cut)
    seeds = [[counts["p",b], [counts["l",b,h] for h in range(4)]] for b in range(33)]
    view = np.array([representation(v,j,dates[j].hour,median) for j in range(len(v)-1)])
    y = np.array([int(v[j+1] >= cut) for j in train])
    fit_times = [time.perf_counter()-started]
    models = (
        make_pipeline(StandardScaler(), LogisticRegression(C=1, max_iter=1000, random_state=SEED)),
        HistGradientBoostingClassifier(max_iter=80, max_leaf_nodes=15, learning_rate=0.08,
                                      early_stopping=False, random_state=SEED),
        ExtraTreesClassifier(n_estimators=96, min_samples_leaf=15, max_features=1.0,
                             n_jobs=1, random_state=SEED),
    )
    predictions = []
    for model in models:
        start = time.perf_counter()
        model.fit(view[train],y)
        scores = model.predict_proba(view[split:])[:,1]
        require(len(scores) == len(test) and np.all(np.isfinite(scores)), "scores")
        predictions.append(np.clip(np.floor(scores*Q+0.5),1,Q-1).astype(int))
        fit_times.append(time.perf_counter()-start)
    require(max(models[0][-1].n_iter_) < 1000, "unconverged logit")
    raw = bytearray()
    for t,j in enumerate(test):
        row = keys(j)
        p, d, h, f = table_key(row)
        base = counts[p]
        raw.extend(PACK.pack(row[0],row[1],2 if v[j] is None else int(v[j] >= cut),
                             ratio(base),ratio(base,counts[d]),ratio(base,counts[h]),
                             ratio(base,counts[f]),*(int(model[t]) for model in predictions)))
    save(root/(tag+".inputs"),raw)
    save(root/(tag+".prior"),encode(seeds))
    # This file is created only after feature, prediction and prior outputs.
    target = bytes(2 if v[j+1] is None else int(v[j+1] >= cut) for j in test)
    save(root/(tag+".answers"),target)
    identity = {k:digest(root/(tag+"."+k)) for k in ("inputs","prior","answers")}
    return dict(tag=tag,name=name,table=source,rows=len(v),cutoff=split,threshold_milli=cut,
                last_training=max(train)+1,fit=len(train),grid_breaks=sum(
                t-s != HOUR for s,t in zip(dates,dates[1:])),queries=len(test),pins=identity),fit_times


def freeze(source, root, jobs):
    root.mkdir()
    require(1 <= jobs <= 8, "parallelism")
    tasks = [(root,k) for k in open_tables(source)]
    require(len(set(k[1] for _,k in tasks)) == len(tasks) == 16, "distinct tasks")
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        results = list(pool.map(fit_task,tasks))
    meta = dict(plan=PLAN,sources=INPUTS,sklearn=sklearn.__version__,
                numpy=np.__version__,tasks=[x for x,t in results])
    save(root/"timing.json",encode([t for x,t in results]))
    save(root/"bank.json",encode(meta))
    return meta


if __name__ == "__main__":
    meta = freeze(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
    sys.stdout.buffer.write(encode(meta))
