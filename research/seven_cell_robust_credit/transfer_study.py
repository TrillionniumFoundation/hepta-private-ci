"""Does a pooled response model transfer out of place and time? Old panels only."""
import json
from pathlib import Path
import sys

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from deferred_check import wire
from lag_study import signals
from scale_audit import check
from settle_split_check import digest
from shrink_study import dataset,ordinal


def context(req):
    days,anchor,f,_ = signals(req)
    aux = []
    for day,idx in days:
        v = f[idx]
        norm = v[:,1].mean()+2
        raw = v[:,0]*4
        data = np.asarray([int(req[k][0][11:]) for k in idx])
        weekend = (day-1)%7>=5
        cols = [v[:,:9]/norm,np.column_stack((np.full(len(v),weekend),data,np.full(len(v),(day-1)%7),
                raw/(raw.mean()+1),v[:,2]/(v[:,1]+1),(v[:,0]*4-v[:,3])/(raw+1),
                (v[:,0]-v[:,8])/(v[:,1]+1),np.sqrt(raw+1),np.full(len(v),norm),
                (v[:,1]+1)/(v[:,5]+2),v[:,3]/(v[:,2]+1),v[:,0]/(v[:,5]+1),
                v[:,0]/(v[:,1]+1),np.full(len(v),v[:,1].mean()/(v[:,0].mean()+1))))]
        aux.append(np.column_stack(cols))
    return days,anchor,np.column_stack((f[:,:9],np.vstack(aux)))


def target(anchor,y):
    return np.asarray(y,dtype=np.float64)/(anchor/4096+2)-1


def training(rows):
    X = np.vstack([f for _,a,f,y in rows])
    Y = np.hstack([target(a,y) for _,a,f,y in rows])
    check(np.isfinite(X).all() and np.isfinite(Y).all())
    return X,Y


def fit(rows,params):
    x,y = training(rows)
    return HistGradientBoostingRegressor(**params).fit(x,y)


def actions(model,d,a,f):
    prediction = model.predict(f)
    check(np.isfinite(prediction).all())
    alpha = np.array([0,1,2,4,6,8],np.float64)/8
    score = np.maximum(0,a+np.rint(np.outer(alpha,(a+8192)*prediction)))
    return ordinal(score,d)


def grade(actions,errors):
    paid = np.asarray(errors)[actions]
    saved = paid.sum(1)
    hit = 2*(paid>20).sum(1)
    return np.column_stack((saved-saved[0],hit-hit[0]))


def study(root,out):
    archive = []
    all_data = [(c,n,*context(r),t) for c,n,b,(r,t),cost in dataset(root)]
    for opening in (2018,2020,2022,2024):
        for city in (0,1):
            test = [(n,row) for c,n,*row in all_data if c==city and opening<=int(n[-4:])<opening+2]
            for cohort in ("other","both"):
                train = [row for c,n,*row in all_data if (c!=city or cohort=="both") and int(n[-4:])<opening]
                for k in (32,96):
                    params = dict(max_iter=k,max_leaf_nodes=15,min_samples_leaf=80,learning_rate=0.1,
                                  l2_regularization=1,early_stopping=False,random_state=0)
                    model = fit(train,params)
                    for name,(d,a,f,y) in test:
                        result = grade(actions(model,d,a,f),y)
                        archive.append([opening,city,cohort,k,name,result.tolist()])
    with out.open("xb") as fld:
        fld.write(wire(archive))
    summary = {}
    for cohort in ("other","both"):
        for k in (32,96):
            panels = []
            for city in (0,1):
                scores = np.array([s[-1] for s in archive if s[1:4]==[city,cohort,k]])
                panels.append(dict(total=scores.sum(0).tolist(),wins=(scores[:,:,0]>0).sum(0).tolist(),
                                   losses=(scores[:,:,0]<0).sum(0).tolist()))
            summary[f"{cohort}_{k}"] = panels
    return dict(summary=summary,archive=digest(wire(archive)))


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(study(*map(Path,sys.argv[1:])),separators=(",",":")))
