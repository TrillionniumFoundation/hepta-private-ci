"""Only expose the chosen last observation, current costs and eligibility to an actor."""
from hashlib import sha256
import numpy as np

from .actor import Small
from .birth import need,unpack
from .world import LANES,T


def run(model,blob,world,arm="physical",length=T):
    _,hits,fees,allowed = world
    n = len(fees)
    if arm in ("physical","external"):
        model.install(blob,arm=="external")
        policy = model
    else:
        policy = Small(n,arm,unpack(blob)[1])
    choices = np.empty((n,length),dtype="i1")
    obs = np.zeros((n,4),dtype="<f4")
    trace = sha256()
    first = None
    for t in range(length):
        cost = fees[:,t].copy()
        legal = allowed[:,t].copy()
        act,ctrl = policy.score(obs,cost,legal)
        need(act.shape==ctrl.shape==(n,4) and np.isfinite(act).all() and np.isfinite(ctrl).all(),
             "invalid scores")
        if first is None:
            first = np.stack([act,ctrl])
        trace.update(act.tobytes())
        trace.update(ctrl.tobytes())
        rank = np.where(legal,act,-np.inf)
        chosen = np.argmax(np.column_stack([np.zeros(n),rank]),axis=1)
        mask = chosen[:,None]==LANES
        need(not np.any(mask&~allowed[:,t]),"veto")
        choices[:,t] = chosen
        obs = (mask*(2*hits[:,t]-1)).astype("<f4")
    if policy is model:
        need(model.used==set(model.tensors),"incomplete dense evaluation")
    return choices,trace.hexdigest(),first
