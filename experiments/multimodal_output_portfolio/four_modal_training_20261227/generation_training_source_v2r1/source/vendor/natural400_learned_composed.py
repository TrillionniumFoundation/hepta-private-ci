"""Actual full400 readout -> unchanged head arithmetic in a separate profile.

The legacy heads.forward feature-box contract is not changed. This entry owns
the readout call and accepts no caller-supplied feature or precomputed tape.
It never clips or renormalizes state/feature words. Content identity is a
research provenance check, not adversarial authentication.
"""
from dataclasses import dataclass
import numpy as np
import learned_mass_readout as readout
import natural400_heads as heads
from natural400_common import checked,owned,seal,finite_all

PROFILE="hepta.natural400.learned-mass-state-to-head.v1"

def _same_words(actual,expected,label):
    if (type(actual) is not np.ndarray or type(expected) is not np.ndarray
            or actual.dtype!=expected.dtype or actual.shape!=expected.shape
            or actual.tobytes(order="C")!=expected.tobytes(order="C")):
        raise ValueError(label+" words differ")

def _identity(owner_identity,readout_identity,head_identity):
    return seal(PROFILE+":"+owner_identity+":"+readout_identity+":"+head_identity,())

@dataclass(frozen=True)
class Tape:
    owner_identity:str
    readout_owner_identity:str
    readout_tape:object
    head_tape:object
    identity:str

def validate(owner,readout_owner,tape):
    heads.validate_owner(owner)
    if type(readout_owner) is not readout.Owner:raise TypeError("Exact learned readout owner")
    readout_owner.validate()
    if type(tape) is not Tape or tape.owner_identity!=owner.identity:
        raise ValueError("Exact composition tape and original head owner required")
    if tape.readout_owner_identity!=readout_owner.identity:
        raise ValueError("Composition readout owner differs")
    rt,ht=tape.readout_tape,tape.head_tape
    if type(rt) is not readout.Tape or type(rt.state) is not readout.StateWords:
        raise TypeError("Exact retained physical readout")
    rt.validate()
    if rt.owner.identity!=readout_owner.identity:raise ValueError("Readout tape owner differs")
    n=len(rt.state.boundary)
    if type(ht) is not heads.HeadTape or ht.owner_identity!=owner.identity:
        raise ValueError("Retained head tape belongs to another owner")
    checked(ht.features,(n,16),"composed head features")
    _same_words(ht.features,rt.output,"Actual readout/head binding")
    if (type(ht.raws) is not tuple or type(ht.outputs) is not tuple
            or len(ht.raws)!=4 or len(ht.outputs)!=4):
        raise ValueError("All four retained head blocks required")
    for m,d in enumerate(heads.DIMENSIONS):
        checked(ht.raws[m],(n,d),"retained raw head")
        checked(ht.outputs[m],(n,64,257) if m==0 else (n,d),"retained head output")
    if heads._tape_seal(owner.identity,ht.features,ht.raws,ht.outputs)!=ht.identity:
        raise ValueError("Retained head words changed")
    if _identity(owner.identity,rt.identity,ht.identity)!=tape.identity:
        raise ValueError("Composition owner/state/head binding changed")
    return tape

def forward(owner,readout_owner,state):
    """Exactly one actual readout and one unchanged complete head calculation."""
    if type(state) is not readout.StateWords:
        raise TypeError("An admitted full400 state is required, not feature words")
    heads.validate_owner(owner)
    features,rt=readout.forward(readout_owner,state)
    # Exact legacy arithmetic fragment; admission is this new provenance domain.
    n=len(features)
    x=owned(features)
    raws=tuple(owned(x@owner.weights[m].T+owner.biases[m]) for m in range(4))
    outputs=(owned(raws[0].reshape(n,64,257)),)+tuple(owned(np.tanh(raws[m])) for m in range(1,4))
    finite_all((*raws,*outputs))
    ht=heads.HeadTape(owner.identity,x,raws,outputs,
                     heads._tape_seal(owner.identity,x,raws,outputs))
    tape=Tape(owner.identity,readout_owner.identity,rt,ht,_identity(owner.identity,rt.identity,ht.identity))
    return validate(owner,readout_owner,tape)

def pullback(owner,readout_owner,tape,output_cotangents):
    """Same ambient affine/tanh/readout VJP; no derivative of admission gates."""
    validate(owner,readout_owner,tape)
    hp=heads.pullback(owner,tape.head_tape,output_cotangents)
    full_state=readout.pullback(tape.readout_tape,hp["features"])
    return {"weights":hp["weights"],"biases":hp["biases"],"state":full_state["state"],"readout_weights":full_state["weights"]}
