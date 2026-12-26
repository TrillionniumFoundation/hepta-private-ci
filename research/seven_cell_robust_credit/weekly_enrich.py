"""Matched 48-tree baselines and local calendar conditioning, on disclosed data."""
from datetime import timedelta
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor

from meter_source import check
from weekly_data import features,windows
from weekly_swap import UNIT

NAMES = ("raw","rf_raw","relative","weekly_weight","extra_raw","extra_direct",
         "extra_relative","rf_extra","extra_weight","extra_no_memory")


def more(x,prev,p,weekday):
    basic = features(x,prev,p,weekday)
    z = np.array(x,dtype=float).reshape(7,4)/p
    level = z.ravel()
    workday = (np.arange(7)+weekday)%7<5
    local = np.zeros_like(z)
    spread = np.zeros_like(z)
    for mask in (workday,~workday):
        local[mask] = np.median(z[mask],axis=0)
        spread[mask] = np.std(z[mask],axis=0)
    med = local.ravel()
    before = np.array(prev,dtype=float).reshape(7,4)/p if prev is not None else z
    delta = np.abs(before-z)
    dynamics = [np.tile(delta.mean(axis=0),7),np.repeat(delta.mean(axis=1),4),
                before.mean()*np.ones(28),np.abs(before.ravel()-med)]
    structural = [med,spread.ravel(),np.abs(level-med),level-med,
                  (1+level)/(1+med),np.repeat(np.ptp(z,axis=1),4)]
    for j in range(4):
        structural.append(np.repeat(z[:,j],4))
    columns = np.column_stack([basic,*structural,*dynamics]).astype(np.float32)
    check(columns.shape==(28,35),"enriched features")
    return columns


def matrix(groups,models,start):
    rows = []
    for col,samples in groups.items():
        prev = None
        for x,_ in windows(samples,start):
            rows.append(more(x,prev,models[col]["p"],start.weekday()))
            prev = x
    return np.vstack(rows)


def both(groups,models,origin):
    return np.vstack([matrix(v,models,origin+timedelta(days=t))
                      for t,v in zip((7,42),groups,strict=True)])


def features_for(name,x):
    if name=="extra_no_memory":
        return np.column_stack([x[:,:16],x[:,21:31]])
    return x if "extra" in name else x[:,:21]


def fitted(name,design,y,seed):
    target = y[:,3]
    weights = None
    if name.endswith("relative"):
        target = target/(1+design[:,0])
    elif name.endswith("weight"):
        weights = np.repeat(1/(28+target.reshape(-1,28).sum(axis=1)),28)
    elif name=="extra_direct":
        target = y[:,0]
    method = RandomForestRegressor if name.startswith("rf") else ExtraTreesRegressor
    reg = method(n_estimators=48,max_features=0.75,min_samples_leaf=12,
                 random_state=seed,n_jobs=1)
    reg.fit(features_for(name,design),target,sample_weight=weights)
    return reg


def values(name,reg,design):
    x = features_for(name,design)
    prediction = np.stack([tree.predict(x) for tree in reg.estimators_]).mean(axis=0)
    if name.endswith("relative"):
        prediction *= (1+design[:,0])
    if name!="extra_direct":
        prediction = prediction/(1+prediction)
    check(np.min(prediction)>=0 and np.max(prediction)<=1,"value")
    return np.rint(prediction*UNIT).astype(np.int64).reshape(-1,28)
