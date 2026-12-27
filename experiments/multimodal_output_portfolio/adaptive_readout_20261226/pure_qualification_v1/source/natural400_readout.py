"""Full400 boundary/active/FIFO/escape -> sixteen explicit head features.

The affine ambient VJP is defined for all four arrays. Probability admissibility
is checked but floating mass defects are reported and never silently clipped.
"""
from dataclasses import dataclass
import numpy as np
from natural400_common import MAX_BATCH,checked,owned,seal,finite_all

LOW,HIGH=-.45,-.05
SPAN=HIGH-LOW
ACTIVE,AGE,CELLS=40,8,8
ACTIVE_WEIGHTS=(np.arange(ACTIVE,dtype=np.float64)+.5)/ACTIVE
AGE_WEIGHTS=(np.arange(AGE,dtype=np.float64)+.5)/AGE
ACTIVE_WEIGHTS.flags.writeable=False
AGE_WEIGHTS.flags.writeable=False

@dataclass(frozen=True)
class StateWords:
    boundary:np.ndarray
    active:np.ndarray
    age:np.ndarray
    escape:np.ndarray
    identity:str
    def arrays(self):
        return tuple((name,getattr(self,name)) for name in ("boundary","active","age","escape"))
    def validate(self):
        n=len(self.boundary)
        if not 1<=n<=MAX_BATCH:raise ValueError("Bounded nonempty full400 batch")
        shapes=((n,8),(n,8,40),(n,8,8),(n,8))
        for (name,array),shape in zip(self.arrays(),shapes):checked(array,shape,name)
        if np.any(self.boundary<LOW-2e-14) or np.any(self.boundary>HIGH+2e-14):
            raise ValueError("Original full400 boundary domain")
        if min(x.min() for x in (self.active,self.age,self.escape)) < -2e-14:
            raise ValueError("Negative state mass")
        error=float(np.max(np.abs(self.active.sum(2)+self.age.sum(2)+self.escape-1)))
        if error>1e-9:raise ValueError("Original full400 mass tolerance")
        if seal("natural400.readout.state.v1",self.arrays())!=self.identity:
            raise ValueError("Full400 state words changed")
        return error

def state_words(boundary,active,age,escape):
    values=(boundary,active,age,escape)
    if type(boundary) is not np.ndarray or boundary.ndim!=2:
        raise ValueError("Explicit batched full400 boundary")
    n=len(boundary)
    for name,value,shape in zip(("boundary","active","age","escape"),values,
            ((n,8),(n,8,40),(n,8,8),(n,8))):checked(value,shape,name)
    snapshots=tuple(owned(x) for x in values)
    result=StateWords(*snapshots,seal("natural400.readout.state.v1",
        zip(("boundary","active","age","escape"),snapshots)))
    result.validate();return result

@dataclass(frozen=True)
class Tape:
    state:StateWords
    output:np.ndarray
    mass_error:float
    identity:str
    def validate(self):
        actual=self.state.validate();this_identity=self.state.identity
        if actual!=self.mass_error or seal("natural400.readout.output.v1:"+this_identity,(("output",self.output),))!=self.identity:
            raise ValueError("Readout tape changed")
        return self

def forward(state):
    if type(state) is not StateWords:raise TypeError("Exact four-array full400 state")
    error=state.validate();this_identity=state.identity
    boundaries=2*(state.boundary-LOW)/SPAN-1
    moment=state.active@ACTIVE_WEIGHTS+state.age@AGE_WEIGHTS+state.escape
    output=owned(np.concatenate((boundaries,2*moment-1),axis=1))
    finite_all((output,))
    return output,Tape(state,output,error,
        seal("natural400.readout.output.v1:"+this_identity,(("output",output),)))

def pullback(tape,output_bar):
    if type(tape) is not Tape:raise TypeError("Exact full400 readout tape")
    tape.validate();n=len(tape.state.boundary)
    checked(output_bar,(n,16),"readout cotangent")
    mass=2*output_bar[:,8:]
    result={"boundary":output_bar[:,:8]*(2/SPAN),
        "active":mass[:,:,None]*ACTIVE_WEIGHTS,
        "age":mass[:,:,None]*AGE_WEIGHTS,
        "escape":mass.copy()}
    finite_all(result.values())
    return result
