"""Original825327 words plus exactly392 gains392 biases8 mixtures."""
import numpy as np
import ntrain_parameters as old
import natural400_input as inp
import natural400_heads as heads
import natural400_walsh_core as core
import initial_walsh_field as initial
from natural400_common import checked,owned,seal

INITIAL_NAMES=("initial_gain","initial_bias","initial_mix")
NAMES=old.NAMES+INITIAL_NAMES
PARAMETER_WORDS=826119

def shapes():
    return dict(old.shapes(),**{name:shape for name,shape in zip(INITIAL_NAMES,initial.SHAPES.values())})

def admit(values,*,bounded=True):
    if type(values) is not dict or set(values)!=set(NAMES):
        raise ValueError("All twenty original-plus-Walsh parameter blocks")
    old.admit({name:values[name] for name in old.NAMES},bounded=bounded)
    for name,shape in zip(INITIAL_NAMES,initial.SHAPES.values()):
        checked(values[name],shape,name)
    if bounded:
        if np.any(values["initial_gain"]<.25) or np.any(values["initial_gain"]>4):
            raise ValueError("Gain box")
        if np.any(np.abs(values["initial_bias"])>4):
            raise ValueError("Bias box")
        if np.any(values["initial_mix"]<0) or np.any(values["initial_mix"]>1):
            raise ValueError("Mixture box")
    if sum(a.size for a in values.values())!=PARAMETER_WORDS:
        raise ValueError("Exact826119 words")
    return values

def identity(values):
    admit(values)
    return seal("natural400.walsh792.parameters.v1",((name,values[name]) for name in NAMES))

def from_owner(owner):
    if type(owner) is not core.Owner:
        raise TypeError("Exact Walsh core owner")
    owner.validate()
    out={name:owned(getattr(owner.input_weights,name)) for name in old.INPUT_NAMES}
    for m in range(4):
        out["head_w"+str(m)]=owned(owner.head_owner.weights[m])
        out["head_b"+str(m)]=owned(owner.head_owner.biases[m])
    out.update((name,owned(getattr(owner,name))) for name in old.CONTROL_NAMES)
    out.update((name,owned(getattr(owner.initial_weights,key)))
               for name,key in zip(INITIAL_NAMES,initial.SHAPES))
    return admit(out)

def make_owner(values):
    admit(values)
    input_owner=inp.weights(*(values[name] for name in old.INPUT_NAMES))
    head_owner=heads.make_owner(tuple(values["head_w"+str(m)] for m in range(4)),
                                tuple(values["head_b"+str(m)] for m in range(4)))
    first=initial.make_owner(*(values[name] for name in INITIAL_NAMES),mode="trainable_mixture")
    return core.make_owner(input_owner,head_owner,first,
                           *(values[name] for name in old.CONTROL_NAMES))

def flatten_gradient(gradient):
    expected=set(old.CONTROL_NAMES)|{"head_weights","head_biases","input_weights","initial_weights"}
    if type(gradient) is not dict or set(gradient)!=expected:
        raise ValueError("Complete twenty-block physical gradient")
    if type(gradient["initial_weights"]) is not dict or set(gradient["initial_weights"])!=set(initial.SHAPES):
        raise ValueError("Complete three Walsh gradient blocks")
    out=old.flatten_gradient({name:value for name,value in gradient.items() if name!="initial_weights"})
    out.update((name,owned(gradient["initial_weights"][key]))
               for name,key in zip(INITIAL_NAMES,initial.SHAPES))
    return admit(out,bounded=False)
