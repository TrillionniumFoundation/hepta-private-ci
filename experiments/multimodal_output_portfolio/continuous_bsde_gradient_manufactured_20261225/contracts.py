"""Admission precedes numerical kernels; object guards are not a security sandbox."""
import math
from dataclasses import dataclass
from config import GRIDS,KINDS,NAMES
class AdmissionError(ValueError):pass
class ResourceError(RuntimeError):pass
@dataclass(frozen=True)
class Request:
    theta:tuple
    context:float
    grid:int
    kind:str
def admit(theta,context,grid,kind):
    if not isinstance(theta,(tuple,list)) or len(theta)!=len(NAMES):
        raise AdmissionError("six parameters required")
    vals=[]
    for x in theta:
        if isinstance(x,bool) or not isinstance(x,(int,float)):
            raise AdmissionError("parameter type")
        if not math.isfinite(x) or abs(x)>2:raise AdmissionError("parameter box")
        vals.append(float(x))
    if isinstance(context,bool) or not isinstance(context,(float,int)):
        raise AdmissionError("context type")
    if not math.isfinite(context) or abs(context)>2:raise AdmissionError("context box")
    if isinstance(grid,bool) or not isinstance(grid,int) or grid not in GRIDS:
        raise AdmissionError("fixed grid set")
    if kind not in KINDS:raise AdmissionError("criterion kind")
    return Request(tuple(vals),float(context),grid,kind)
def admit_reverse(trace,owner,omission):
    if owner is not trace.owner:raise AdmissionError("exact forward owner required")
    if omission is not None and omission not in NAMES:raise AdmissionError("unknown omission")
    m,n=trace.request.grid,trace.steps
    if len(trace.layers)!=n+1 or any(len(row)!=m for row in trace.layers):
        raise AdmissionError("forward layer shape")
    if len(trace.weights)!=m or len(trace.weight_dx)!=m:
        raise AdmissionError("readout shape")
