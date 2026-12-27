"""4x768 frozen features -> four learned stems -> five QVI input coordinates.

This layer accepts input-side features and missing ratios only. Foundation
encoder execution/provenance and raw-payload mask construction are external.
"""
from dataclasses import dataclass
import numpy as np
from natural400_common import MAX_BATCH,checked,owned,seal,stable_tanh_derivative,finite_all

SHAPES={"stem_w":(4,4,768),"stem_b":(4,4),"fusion_w":(5,20),"fusion_b":(5,)}
PARAMETERS=12409

@dataclass(frozen=True)
class Weights:
    stem_w:np.ndarray
    stem_b:np.ndarray
    fusion_w:np.ndarray
    fusion_b:np.ndarray
    identity:str
    def arrays(self):
        return tuple((name,getattr(self,name)) for name in SHAPES)
    def validate(self):
        for name,shape in SHAPES.items():
            value=checked(getattr(self,name),shape,name)
            if np.any(np.abs(value)>4):raise ValueError("Bridge weight box [-4,4]")
        if seal("natural400.input.weights.v1",self.arrays())!=self.identity:
            raise ValueError("Input weight words changed")
        return self

def weights(stem_w,stem_b,fusion_w,fusion_b):
    values=(stem_w,stem_b,fusion_w,fusion_b)
    for (name,shape),value in zip(SHAPES.items(),values):checked(value,shape,name)
    snapshots=tuple(owned(x) for x in values)
    identity=seal("natural400.input.weights.v1",zip(SHAPES,snapshots))
    return Weights(*snapshots,identity).validate()

@dataclass(frozen=True)
class Tape:
    owner:Weights
    embedding:np.ndarray
    missing:np.ndarray
    stem_raw:np.ndarray
    stem:np.ndarray
    joined:np.ndarray
    fusion_raw:np.ndarray
    output:np.ndarray
    identity:str
    def arrays(self):
        return tuple((name,getattr(self,name)) for name in
            ("embedding","missing","stem_raw","stem","joined","fusion_raw","output"))
    def validate(self):
        self.owner.validate()
        if seal("natural400.input.tape.v1:"+self.owner.identity,self.arrays())!=self.identity:
            raise ValueError("Input tape changed")
        return self

def forward(owner,embedding,missing):
    if type(owner) is not Weights:raise TypeError("Explicit checked input weights")
    owner.validate()
    if type(embedding) is not np.ndarray or embedding.ndim!=3:
        raise ValueError("Explicit N by4 by768 feature batch")
    n=embedding.shape[0]
    if not 1<=n<=MAX_BATCH:raise ValueError("Bounded nonempty feature batch")
    checked(embedding,(n,4,768),"embedding");checked(missing,(n,4),"missing")
    if np.any(missing<0) or np.any(missing>1):
        raise ValueError("Input-derived missing fractions in [0,1]")
    # Saved old unit-F32 words may be promoted exactly to F64. This tolerance
    # is input admission, not a mathematical normalization or a target lookup.
    if np.max(np.abs(np.sum(embedding*embedding,axis=2)-1))>1e-4:
        raise ValueError("Per-modality normalized frozen encoder features")
    z,c=owned(embedding),owned(missing)
    raw=np.einsum("nmi,mji->nmj",z,owner.stem_w)+owner.stem_b
    stem=np.tanh(raw)
    joined=np.concatenate((stem.reshape(n,16),c),axis=1)
    fraw=joined@owner.fusion_w.T+owner.fusion_b
    x=np.tanh(fraw)
    finite_all((raw,stem,joined,fraw,x))
    arrays=tuple(owned(a) for a in (z,c,raw,stem,joined,fraw,x))
    names=("embedding","missing","stem_raw","stem","joined","fusion_raw","output")
    tape=Tape(owner,*arrays,seal("natural400.input.tape.v1:"+owner.identity,zip(names,arrays)))
    return tape.output,tape

def pullback(tape,output_bar):
    if type(tape) is not Tape:raise TypeError("Exact input tape")
    tape.validate();n=len(tape.embedding)
    checked(output_bar,(n,5),"output cotangent")
    fbar=output_bar*stable_tanh_derivative(tape.fusion_raw)
    joined_bar=fbar@tape.owner.fusion_w
    sbar=joined_bar[:,:16].reshape(n,4,4)*stable_tanh_derivative(tape.stem_raw)
    result={
        "stem_w":np.einsum("nmj,nmi->mji",sbar,tape.embedding),
        "stem_b":sbar.sum(axis=0),
        "fusion_w":fbar.T@tape.joined,
        "fusion_b":fbar.sum(axis=0),
        "embedding":np.einsum("nmj,mji->nmi",sbar,tape.owner.stem_w),
        "missing":joined_bar[:,16:].copy()}
    finite_all(result.values())
    return result
