"""Matched tree budgets on normalized, centred, binary and raw rewards."""
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor

from meter_source import check
from weekly_swap import UNIT

# Number of columns restricts the input. Targets refer to weekly_data.examples.
ARMS = {"direct":(0,21),"contrast":(1,21),"hits":(2,21),"amount":(3,21),
        "static":(1,5),"context":(1,16),"rf":(1,21)}


def train(x,y,seed):
    for name,(k,cols) in ARMS.items():
        algo = RandomForestRegressor if name=="rf" else ExtraTreesRegressor
        est = algo(n_estimators=48,max_features=0.75,min_samples_leaf=12,n_jobs=1,
                   random_state=seed)
        est.fit(x[:,:cols],y[:,k])
        yield name,est


def predict(name,reg,inputs):
    k,columns = ARMS[name]
    features = inputs[:,:columns]
    values = np.stack([t.predict(features) for t in reg.estimators_])
    mean = values.mean(axis=0)
    dev = values.std(axis=0)
    if k==3:
        mean = mean/(1+mean)
        dev.fill(0)
    check(np.min(mean)>=-1e-8 and np.max(mean)<=1+1e-8,"score")
    return np.stack([np.rint(mean*UNIT),np.rint(dev*UNIT)],axis=-1).astype(np.int64)
