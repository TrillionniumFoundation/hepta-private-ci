"""Fit one registered A estimator. No B or future labels are read by this command."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import numpy as np
import sklearn

from dialogue_credit import fit_tree
from mixed_fit import pad
from sense_prepare import HERE,check,digest,dump,pin,put
from trace_state import pack_tree
from station_data import CUT,PLAN,ROW,START
from year_fit import features as annual

TRAIN = "db4eb8cdbeda5b29db2ff75ea3b9c682bf82867684b8ccb26ff432a12f123189"
MODELS = ("instant","recent","raw","slow","dual","season","wide")
ARMS = ("skip","all")+MODELS[:-1]


def features(data,model):
    check(data.ndim==2 and data.shape[1]==39,"station rows")
    if model=="season":
        return np.column_stack([annual(data[:,:31],"instant")[:,:7],data[:,31:39]])
    out = annual(data[:,:31],model)
    if model=="wide":
        return np.column_stack([out,data[:,31:39]])
    return out


def records(file,spec):
    name = file.name
    check(spec["files"][name]==digest(file) and spec["row"]==ROW.size==78,"records")
    data = np.fromfile(file,dtype="<i2").reshape(-1,39)
    check(len(data)==spec["counts"][name] and data[:,4:].min()>=0 and data[:,4:].max()<=2048,"range")
    check(data[:,2].min()>=-1088 and data[:,2].max()<=960,"gain")
    lo,hi = (START,CUT-1) if name=="A" else (CUT,spec["counts"]["rows"]-1)
    check(name in ("A","B") and np.array_equal(data[:,1],np.repeat(np.arange(lo,hi),7)) and
          np.array_equal(data[:,0],np.tile(np.arange(7),hi-lo)),"timing")
    return data


def fit(path,k,dest):
    spec = json.loads((HERE/"station_data.json").read_bytes())
    check(digest(HERE/"station_data.json")==TRAIN and spec["plan"]==PLAN and spec["code"]==digest(HERE/"station_data.py"),"data code")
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
    files = ("station_fit.py","year_fit.py","dialogue_credit.py","mixed_fit.py","trace_state.py","forest_live.py")
    return dict(model=k,n=len(x),features=x.shape[1],code={p:digest(HERE/p) for p in files},
                basis=digest(HERE/"station_data.json"),fit=pin(x.astype("<i2").tobytes()),
                data=digest(path),checkpoint=digest(dest),sklearn=sklearn.__version__,numpy=np.__version__,**extra)


if __name__=="__main__":
    print(json.dumps(fit(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])),indent=2,sort_keys=True))
