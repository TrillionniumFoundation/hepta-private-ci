"""Explicit twenty-two blocks: 826119 original/Walsh plus 3144 readout words."""
import numpy as np
import ntrain_parameters as old
import walsh_tree_parameters as base
import natural400_input as inp
import natural400_heads as heads
import initial_walsh_field as initial
import natural400_walsh_readout_core as core
import learned_mass_readout as readout
from natural400_common import checked, owned, seal

READOUT_NAMES = ("readout_potentials", "readout_mix")
NAMES = base.NAMES + READOUT_NAMES
PARAMETER_WORDS = 829263


def shapes():
    return dict(base.shapes(), **{name: shape for name, shape in
                                 zip(READOUT_NAMES, readout.SHAPES.values())})


def admit(values, *, bounded=True):
    if type(values) is not dict or set(values) != set(NAMES):
        raise ValueError("All twenty-two Walsh/readout parameter blocks")
    base.admit({name: values[name] for name in base.NAMES}, bounded=bounded)
    for name, shape in zip(READOUT_NAMES, readout.SHAPES.values()):
        checked(values[name], shape, name)
    if bounded:
        if np.any(np.abs(values["readout_potentials"]) > 1):
            raise ValueError("Learned potentials box [-1,1]")
        if np.any(values["readout_mix"] < 0) or np.any(values["readout_mix"] > 1):
            raise ValueError("Learned mixtures box [0,1]")
    if sum(a.size for a in values.values()) != PARAMETER_WORDS:
        raise ValueError("Exactly 829263 real parameter coordinates")
    return values


def identity(values):
    admit(values)
    return seal("natural400.walsh-readout3144.parameters.v1",
                ((name, values[name]) for name in NAMES))


def from_owner(owner):
    if type(owner) is not core.Owner:
        raise TypeError("Exact expanded core/readout owner")
    owner.validate()
    values = {name: owned(getattr(owner.input_weights, name)) for name in old.INPUT_NAMES}
    for m in range(4):
        values["head_w" + str(m)] = owned(owner.head_owner.weights[m])
        values["head_b" + str(m)] = owned(owner.head_owner.biases[m])
    values.update((name, owned(getattr(owner, name))) for name in old.CONTROL_NAMES)
    values.update((name, owned(getattr(owner.initial_weights, key)))
                  for name, key in zip(base.INITIAL_NAMES, initial.SHAPES))
    values.update((name, owned(getattr(owner.readout_weights, key)))
                  for name, key in zip(READOUT_NAMES, readout.SHAPES))
    return admit(values)


def make_owner(values):
    admit(values)
    input_owner = inp.weights(*(values[name] for name in old.INPUT_NAMES))
    head_owner = heads.make_owner(tuple(values["head_w" + str(m)] for m in range(4)),
                                  tuple(values["head_b" + str(m)] for m in range(4)))
    first = initial.make_owner(*(values[name] for name in base.INITIAL_NAMES),
                                mode="trainable_mixture")
    readout_owner = readout.make_owner(*(values[name] for name in READOUT_NAMES))
    return core.make_owner(input_owner, head_owner, first, readout_owner,
                           *(values[name] for name in old.CONTROL_NAMES))


def extend_owner(original_owner, potentials, mix):
    """Keep original words AND original initial-field mode; no initializer."""
    if type(original_owner) is not base.core.Owner:
        raise TypeError("Exact original Walsh core owner")
    original_owner.validate()
    readout_owner = readout.make_owner(potentials, mix)
    return core.make_owner(original_owner.input_weights, original_owner.head_owner,
        original_owner.initial_weights, readout_owner,
        *(getattr(original_owner, name) for name in old.CONTROL_NAMES))


def flatten_gradient(gradient):
    expected = set(old.CONTROL_NAMES) | {
        "head_weights", "head_biases", "input_weights", "initial_weights", "readout_weights"}
    if type(gradient) is not dict or set(gradient) != expected:
        raise ValueError("Complete twenty-two-block gradient")
    rw = gradient["readout_weights"]
    if type(rw) is not dict or set(rw) != set(readout.SHAPES):
        raise ValueError("Both learned-readout gradient blocks required")
    out = base.flatten_gradient({name: value for name, value in gradient.items()
                                 if name != "readout_weights"})
    out.update((name, owned(rw[key])) for name, key in zip(READOUT_NAMES, readout.SHAPES))
    return admit(out, bounded=False)
