"""Target-free four-modality F64 heads over the complete-state readout."""
from dataclasses import dataclass
import numpy as np
from natural400_common import checked,owned,seal,finite_all,stable_tanh_derivative,MAX_BATCH

DIMENSIONS=(16448,3072,16000,12288)
HEAD_PARAMETERS=812736

@dataclass(frozen=True)
class HeadOwner:
    weights:tuple
    biases:tuple
    identity:str

@dataclass(frozen=True)
class HeadTape:
    owner_identity:str
    features:np.ndarray
    raws:tuple
    outputs:tuple
    identity:str

def _items(weights,biases):
    return tuple((name,array) for m in range(4)
                 for name,array in (("weight"+str(m),weights[m]),("bias"+str(m),biases[m])))

def make_owner(weights,biases):
    if type(weights) is not tuple or type(biases) is not tuple or len(weights)!=4 or len(biases)!=4:
        raise ValueError("Four explicit weight and bias blocks required")
    for m,d in enumerate(DIMENSIONS):
        checked(weights[m],(d,16),"head weights")
        checked(biases[m],(d,),"head biases")
        if np.any(np.abs(weights[m])>4) or np.any(np.abs(biases[m])>4):
            raise ValueError("Head parameter box exceeded")
    w=tuple(owned(x) for x in weights);b=tuple(owned(x) for x in biases)
    if sum(x.size for x in (*w,*b))!=HEAD_PARAMETERS:
        raise ValueError("Complete head parameter count differs")
    return HeadOwner(w,b,seal("natural400.head.owner.v1",_items(w,b)))

def validate_owner(owner):
    if type(owner) is not HeadOwner:
        raise ValueError("Explicit head owner required")
    for m,d in enumerate(DIMENSIONS):
        checked(owner.weights[m],(d,16),"owned head weights")
        checked(owner.biases[m],(d,),"owned head biases")
        if np.any(np.abs(owner.weights[m])>4) or np.any(np.abs(owner.biases[m])>4):
            raise ValueError("Owned head box changed")
    if seal("natural400.head.owner.v1",_items(owner.weights,owner.biases))!=owner.identity:
        raise ValueError("Head owner words changed")

def _tape_seal(owner_identity,features,raws,outputs):
    return seal("natural400.head.tape.v1."+owner_identity,
        (("features",features),)+tuple(("raw"+str(m),raws[m]) for m in range(4))+
        tuple(("output"+str(m),outputs[m]) for m in range(4)))

def forward(owner,features):
    validate_owner(owner)
    if type(features) is not np.ndarray or features.ndim!=2 or not 1<=features.shape[0]<=MAX_BATCH:
        raise ValueError("Bounded readout batch required")
    n=features.shape[0]
    checked(features,(n,16),"full400 readout features")
    if np.any(np.abs(features)>1+2e-9):
        raise ValueError("Complete-state readout range exceeded")
    x=owned(features)
    raws=tuple(owned(x@owner.weights[m].T+owner.biases[m]) for m in range(4))
    outputs=(owned(raws[0].reshape(n,64,257)),)+tuple(owned(np.tanh(raws[m])) for m in range(1,4))
    finite_all((*raws,*outputs))
    return HeadTape(owner.identity,x,raws,outputs,_tape_seal(owner.identity,x,raws,outputs))

def pullback(owner,tape,output_cotangents):
    validate_owner(owner)
    if type(tape) is not HeadTape or tape.owner_identity!=owner.identity:
        raise ValueError("Head tape owner differs")
    n=tape.features.shape[0]
    checked(tape.features,(n,16),"head tape features")
    if _tape_seal(owner.identity,tape.features,tape.raws,tape.outputs)!=tape.identity:
        raise ValueError("Head tape words changed")
    if type(output_cotangents) is not tuple or len(output_cotangents)!=4:
        raise ValueError("Four complete head cotangents required")
    bars=[]
    for m,d in enumerate(DIMENSIONS):
        shape=(n,64,257) if m==0 else (n,d)
        checked(output_cotangents[m],shape,"head output cotangent")
        bar=output_cotangents[m].reshape(n,d).copy()
        if m:
            bar*=stable_tanh_derivative(tape.raws[m])
        bars.append(bar)
    weights=tuple(owned(b.T@tape.features) for b in bars)
    biases=tuple(owned(b.sum(axis=0)) for b in bars)
    feature_bar=owned(sum((bars[m]@owner.weights[m] for m in range(4)),
                          np.zeros((n,16),dtype="<f8")))
    finite_all((*weights,*biases,feature_bar))
    return {"weights":weights,"biases":biases,"features":feature_bar}
