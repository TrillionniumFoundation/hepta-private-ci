"""SOURCE-ONLY public-input scalar projection; no target or context-id argument.
Its single bounded output is not claimed sufficient for all public information.
"""
from dataclasses import dataclass
import numpy as np
from carry_reference import snapshot, sealed

FEATURES = 44

@dataclass(frozen=True)
class DriveTrace:
    features: np.ndarray
    weight: np.ndarray
    bias: np.ndarray
    preactivation: np.ndarray
    output: np.ndarray

@dataclass(frozen=True)
class DrivePullback:
    output: np.ndarray
    features: np.ndarray
    hidden_readout: np.ndarray
    feedback: np.ndarray
    weight: np.ndarray
    bias: np.ndarray
    weight_per_sample: np.ndarray
    bias_per_sample: np.ndarray

def public_features(hidden_readout, actions, feedback, remaining, masks):
    h=np.asarray(hidden_readout,dtype=np.float64)
    if h.ndim!=2 or not 0<len(h)<=128 or h.shape[1]!=16:
        raise ValueError("A complete sixteen-coordinate model readout is required")
    n=len(h);h=snapshot(h,(n,16),"public hidden readout")
    f=snapshot(feedback,(n,16),"decoded public feedback")
    m=snapshot(masks,(n,4),"modality availability")
    if not np.logical_or(m==0,m==1).all():
        raise ValueError("Availability is a four-bit observation")
    a=np.asarray(actions);r=np.asarray(remaining)
    for name,value,upper in (("action",a,3),("remaining refinements",r,2)):
        if (value.shape!=(n,) or value.dtype.kind not in "iu"
                or np.any(value<0) or np.any(value>upper)):
            raise ValueError(name+" has the wrong discrete domain")
    # STOP=4 does not execute a physical feedback step.
    features=np.concatenate((h,np.eye(5)[a],f,np.eye(3)[r],m),axis=1)
    return snapshot(features,(n,FEATURES),"public input features")

def project(features, weight, bias):
    f=np.asarray(features,dtype=np.float64)
    if f.ndim!=2 or not 0<len(f)<=128 or f.shape[1]!=FEATURES:
        raise ValueError("The declared public feature layout is required")
    n=len(f);f=snapshot(f,(n,FEATURES),"public features")
    w=snapshot(weight,(FEATURES,),"projection weights")
    b=snapshot(bias,(),"projection bias")
    if np.max(np.abs(w))>1 or abs(float(b))>4:
        raise ValueError("The declared projection parameter box is exceeded")
    pre=snapshot((f@w+float(b)).reshape(n,1),(n,1),"projection preactivation")
    output=snapshot(np.tanh(pre),(n,1),"bounded public scalar")
    return DriveTrace(f,w,b,pre,output)

def project_public(hidden_readout, actions, feedback, remaining, masks, weight, bias):
    return project(public_features(hidden_readout,actions,feedback,remaining,masks),weight,bias)

def pullback(trace, output_cotangent):
    if type(trace) is not DriveTrace:
        raise ValueError("An actual retained public projection trace is required")
    n=len(trace.features)
    for name,value,shape in (
            ("features",trace.features,(n,FEATURES)),("weight",trace.weight,(FEATURES,)),
            ("bias",trace.bias,()),("preactivation",trace.preactivation,(n,1)),
            ("output",trace.output,(n,1))):
        sealed(value,shape,name)
    bar=snapshot(output_cotangent,(n,1),"control cotangent")
    local=bar*(1-trace.output*trace.output)
    fbar=snapshot(local*trace.weight[None,:],(n,FEATURES),"feature cotangent")
    per_w=snapshot(local*trace.features,(n,FEATURES),"weight cotangents by sample")
    per_b=snapshot(local[:,0],(n,),"bias cotangents by sample")
    return DrivePullback(bar,fbar,snapshot(fbar[:,:16],(n,16),"readout cotangent"),
                         snapshot(fbar[:,21:37],(n,16),"feedback cotangent"),
                         snapshot(per_w.sum(axis=0),(FEATURES,),"shared weight cotangent"),
                         snapshot(per_b.sum(),(),"shared bias cotangent"),per_w,per_b)
