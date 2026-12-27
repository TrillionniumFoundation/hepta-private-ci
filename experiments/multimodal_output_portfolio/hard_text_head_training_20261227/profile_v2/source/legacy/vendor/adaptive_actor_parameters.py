"""Explicit23blocks:829263 original/readout plus24mass-routing words."""
import numpy as np
import ntrain_parameters as old
import walsh_tree_parameters as base
import natural400_input as inp
import natural400_heads as heads
import initial_walsh_field as initial
import natural400_adaptive_actor_core as core
import natural400_walsh_readout_core as prior_core
import learned_mass_readout as readout
from natural400_common import checked, owned, seal

READOUT_NAMES = ("readout_potentials", "readout_mix")
NAMES = base.NAMES + READOUT_NAMES + ("actor_mass",)
PARAMETER_WORDS = 829287


def shapes():
    return dict(base.shapes(), actor_mass=(8,3),
                **{name:shape for name,shape in zip(READOUT_NAMES,readout.SHAPES.values())})


def admit(values, *, bounded=True):
    if type(values) is not dict or set(values) != set(NAMES):
        raise ValueError("All twenty-three Walsh/readout/routing parameter blocks")
    base.admit({name: values[name] for name in base.NAMES}, bounded=bounded)
    for name, shape in zip(READOUT_NAMES, readout.SHAPES.values()):
        checked(values[name], shape, name)
    checked(values["actor_mass"],(8,3),"actor_mass")
    if bounded:
        if np.any(np.abs(values["actor_mass"])>16):
            raise ValueError("Routing residual box [-16,16]")
        if np.any(np.abs(values["readout_potentials"]) > 1):
            raise ValueError("Learned potentials box [-1,1]")
        if np.any(values["readout_mix"] < 0) or np.any(values["readout_mix"] > 1):
            raise ValueError("Learned mixtures box [0,1]")
    if sum(a.size for a in values.values()) != PARAMETER_WORDS:
        raise ValueError("Exactly 829287 real parameter coordinates")
    return values


def identity(values):
    admit(values)
    return seal("natural400.adaptive-actor24.parameters.v1",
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
    values["actor_mass"]=owned(owner.actor_mass)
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
                           *(values[name] for name in old.CONTROL_NAMES),
                           actor_mass=values["actor_mass"])


def extend_readout_owner(original_owner,actor_mass):
    """Keep all22blocks and the original initial mode; add an explicit23rd block."""
    if type(original_owner) is not prior_core.Owner:
        raise TypeError("Exact previously qualified learned-readout core owner")
    original_owner.validate()
    return core.make_owner(original_owner.input_weights,original_owner.head_owner,
        original_owner.initial_weights,original_owner.readout_weights,
        *(getattr(original_owner,name) for name in old.CONTROL_NAMES),
        actor_mass=actor_mass)


def flatten_gradient(gradient):
    expected = set(old.CONTROL_NAMES) | {
        "head_weights", "head_biases", "input_weights", "initial_weights", "readout_weights", "actor_mass"}
    if type(gradient) is not dict or set(gradient) != expected:
        raise ValueError("Complete twenty-three-block gradient")
    rw = gradient["readout_weights"]
    if type(rw) is not dict or set(rw) != set(readout.SHAPES):
        raise ValueError("Both learned-readout gradient blocks required")
    out = base.flatten_gradient({name: value for name, value in gradient.items()
                                 if name not in ("readout_weights","actor_mass")})
    out.update((name, owned(rw[key])) for name, key in zip(READOUT_NAMES, readout.SHAPES))
    out["actor_mass"]=owned(gradient["actor_mass"])
    return admit(out, bounded=False)
