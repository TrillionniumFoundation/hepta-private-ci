"""Fit one registered A estimator. No B or future labels are read by this command."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import numpy as np
import sklearn

from dialogue_credit import apply_tree,fit_tree
from mixed_fit import pad
from sense_prepare import HERE,check,digest,dump,pin,put
from trace_state import pack_tree
from year_data import PLAN,ROW

MODELS = ("instant","recent","raw","slow","dual","wide")
PARENTS = ("skip","all")+MODELS[:4]


def features(records,model):
    check(records.ndim==2 and records.shape[1]==31,"schema")
    # Four metadata columns. No label, identifier or total length reaches a head.
    lag = records[:,4:19]
    common = np.column_stack((lag[:,:3],np.abs(lag[:,:3]-128),np.minimum(records[:,1],64)))
    if model=="instant":
        return np.pad(common,((0,0),(0,8)))
    if model=="recent":
        return np.column_stack((common,records[:,19:23],np.zeros((len(records),4),dtype=records.dtype)))
    if model=="raw":
        return lag.copy()
    if model=="slow":
        return np.column_stack((common,np.zeros((len(records),4),dtype=records.dtype),records[:,27:31]))
    if model=="dual":
        return np.column_stack((common,records[:,23:31]))
    check(model=="wide","model")
    return np.column_stack((lag,common,records[:,23:31]))


def records(file,spec):
    name = file.name
    check(spec["files"][name]==digest(file) and spec["row"]==ROW.size==62,"train channel")
    data = np.fromfile(file,dtype="<i2").reshape(-1,31)
    check(len(data)==spec["counts"][name] and data[:,4:].min()>=0 and data[:,4:].max()<=2048,"range")
    check(data[:,2].min()>=-1088 and data[:,2].max()<=960 and data[:,0].min()==1,"credit")
    if name=="A":
        check(np.all(data[:,1]<=data[:,3]-7),"A")
    else:
        check(name=="B" and np.all(data[:,1]>=data[:,3]-5) and np.all(data[:,1]<=data[:,3]-2),"B")
    return data


def fit(path,k,dest):
    spec = json.loads((HERE/"year_data.json").read_bytes())
    check(spec["plan"]==PLAN and spec["code"]==digest(HERE/"year_data.py"),"data code")
    check(path.name=="A" and k in MODELS,"A only")
    data = records(path,spec)
    x = features(data,k)
    y = data[:,2].astype(float)/2048
    raw = fit_tree(x,y)
    model = dict(raw=raw)
    extra = {}
    if k!="wide":
        packed = deepcopy(raw)
        extra["padding"] = pad(packed)
        extra["pack"] = pack_tree(packed)
        model["packed"] = packed
    put(dest,dump(model))
    files = ("year_fit.py","dialogue_credit.py","mixed_fit.py","trace_state.py","forest_live.py")
    return dict(model=k,n=len(x),features=x.shape[1],code={p:digest(HERE/p) for p in files},
                basis=digest(HERE/"year_data.json"),fit=pin(x.astype("<i2").tobytes()),
                data=digest(path),checkpoint=digest(dest),sklearn=sklearn.__version__,numpy=np.__version__,**extra)


if __name__=="__main__":
    print(json.dumps(fit(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),indent=2,sort_keys=True))
