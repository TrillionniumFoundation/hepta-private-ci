"""Exact state transport for edits to observation-only mixture and readout."""
from dataclasses import replace

from .model import State, Stem, immutable


def transport_mixture_state(parent, target, state):
    """Copy a validated frontier when every latent transition input is identical.

    This function neither adopts a model nor proves task improvement. The caller
    publishes the returned state through the existing transactional Owner.
    """
    if type(parent) is not Stem or type(target) is not Stem or type(state) is not State:
        raise TypeError("exact Stem and State types required")
    parent.validate_state(state)
    for name in ("config_json", "encoder", "backend", "runtime", "exact_receipt", "contract"):
        if getattr(parent, name) != getattr(target, name):
            raise ValueError("mixture transport changes the " + name + " contract")
    if set(parent.core) != set(target.core):
        raise ValueError("mixture transport changes the core parameter names")
    pairs = [(name, parent.core[name], target.core[name]) for name in parent.core]
    pairs.append(("rates", parent.rates, target.rates))
    for name, old, new in pairs:
        if old.shape != new.shape or old.dtype != new.dtype or old.tobytes() != new.tobytes():
            raise ValueError("mixture transport changes latent dynamics: " + name)
    result = replace(state, core_id=target.core_id,
                     boundary=immutable(state.boundary), ready=immutable(state.ready),
                     memory=immutable(state.memory))
    target.validate_state(result)
    return result
