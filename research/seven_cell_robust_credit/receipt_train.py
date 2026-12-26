"""Train on Beijing only. The evaluation worker opens fixed integer tables, never pickles."""
import csv
from datetime import datetime
import json
from pathlib import Path
import sys
import time

from joint_views import SOURCE, fit, bucket
from share_core import HERE, W, digest, encode, require, save


def inputs(path):
    require(digest(path)==SOURCE, "A identity")
    with path.open(encoding="ascii") as stream:
        series = []
        for i,row in enumerate(csv.DictReader(stream)):
            if row["year"]=="2013":
                break
            require(int(row["No"])==i+1, "A order")
            x = row["pm2.5"]
            series.append(None if x=="NaN" else int(x))
    require(len(series)==24*(datetime(2013,1,1)-datetime(2010,1,1)).days,"A cutoff")
    return series


def pair(x,z):
    u = min(x,160)
    v = 0 if z is None else max(-24,min(24,u-min(z,160)))
    return u,v


def feat(u,v):
    return (u-75)/25,v/12


def train(source, out):
    import numpy as np
    import sklearn
    from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits

    require((np.__version__,sklearn.__version__)==("2.3.5","1.8.0"), "versions")
    out.mkdir(mode=0o700)
    data = inputs(source)
    original = fit(data)
    require(json.loads((HERE/"joint_views.json").read_bytes())["training"] == original["pairs"],"baseline")
    x,y = [],[]
    bins = [[] for _ in range(6)]
    for i in range(len(data)-1):
        if data[i] is None or data[i+1] is None:
            continue
        xx = data[i]
        bins[bucket(xx)].append(xx)
        x.append(feat(*pair(xx,data[i-1] if i else None)))
        y.append(int(data[i+1] >= 75))
    medians = [sorted(v)[(len(v)-1)//2] for v in bins]
    config = dict(rates=original["rates"],median=medians)
    save(out/"config.json",encode(config))
    features = np.asarray(x, dtype=np.float64)
    grid = np.asarray([feat(u,v) for u in range(161) for v in range(-24,25)],dtype=np.float64)
    def logit():
        return LogisticRegression(C=1.0,solver="lbfgs",tol=1e-10,max_iter=2000)
    models = dict(level=logit(),motion=logit(),
                  boost=HistGradientBoostingClassifier(max_iter=100,learning_rate=0.08,max_leaf_nodes=15,
                                        min_samples_leaf=40,early_stopping=False,random_state=394),
                  extra=ExtraTreesClassifier(n_estimators=96,min_samples_leaf=40,max_features=1.0,
                                             random_state=394,n_jobs=1))
    info,clock = {},{}
    with threadpool_limits(limits=1):
        for k,model in models.items():
            columns = 1 if k=="level" else 2
            t = time.monotonic_ns()
            model.fit(features[:,:columns],y)
            mid = time.monotonic_ns()
            p = model.predict_proba(grid[:,:columns])[:,1]
            require(len(p)==161*49 and np.isfinite(p).all() and min(p)>=0 and max(p)<=1,"forecast")
            q = np.rint(p*W).astype("<u4")
            clock[k]=dict(fit=mid-t,table=time.monotonic_ns()-mid)
            if k in ("level","motion"):
                require(model.n_iter_.max()<2000,"convergence")
            if k == "level":
                require((q.reshape(161,49)==q.reshape(161,49)[:,24,None]).all(),"direction-free")
            a = out/(k+".bin")
            save(a,q.tobytes())
            info[k] = dict(sha256=digest(a),bytes=a.stat().st_size,
                           high=int((q>=W//2).sum()),cells=int(q.size))
    save(out/"time.json",encode(clock))
    return dict(training_source=SOURCE, dates=[20100101,20121231],pairs=len(y),hits=sum(y),
                config=digest(out/"config.json"), models=info,versions=[np.__version__,sklearn.__version__])


if __name__=="__main__":
    sys.stdout.buffer.write(encode(train(*map(Path,sys.argv[1:]))))
