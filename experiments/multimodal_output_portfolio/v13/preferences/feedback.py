"""A two-state preference process on V12's progressive generator.

Rows index observed preference (-1,+1), columns index requests.
At each optional slot a head attempts a write. The update (success, next
preference) is observed at the next boundary. Only fitted stop prices and
conditional service laws enter planning.
"""
from pathlib import Path
import sys
from typing import NamedTuple
import numpy as np

from conditional import conditional

HERE = Path(__file__).resolve().parent
V12 = next(p for p in (HERE.parents[1]/"v12", HERE.parents[1])
           if (p/"progressive"/"plan.py").exists())
sys.path[:0] = [str(V12/"progressive"), str(V12/"runtime")]
from plan import IDX, EMPTY, CAP, lattice
from guard import checked

ROOT = EMPTY, EMPTY
RISK = np.array([2., 200.])
# Probability of P'=+1 as a function of current P, then success / failure.
UPDATE = np.array([[.1, .7], [.6, .9]])
FROZEN = np.array([[0., 0.], [1., 1.]])
SCALE = 2**32


class Plan(NamedTuple):
    value: np.ndarray
    policy: dict
    quotes: dict
    clipped: int
    compared: int


def law(success, update=UPDATE):
    """Rows sum to one. Child order is hit-low, hit-high, miss-low, miss-high."""
    y, n = update.T
    return np.stack([success*(1-y), success*y, (1-success)*(1-n), (1-success)*n], -1)


def step(values, yes, no, p, risk, update):
    child = np.concatenate([values[yes], values[no]], axis=0).T
    prob = law(p, update)[:, None, :]
    if risk is None:
        return np.einsum("ki,ni->kn", prob[:,0], child), 0
    res = conditional(child[None, :, :], prob, risk[:, None])
    return res.value, int(np.count_nonzero(((res.weight == 0) & (prob > 0)).any(-1)))


def plan(graph, stop, risk=RISK, update=UPDATE, rounded=False):
    """Backward induction with ties in stop, text, audio, image, video order."""
    if (stop.ndim != 2 or stop.shape[0] != len(IDX) or not np.isfinite(stop).all()
            or stop.min() < 0 or stop.max() > 1):
        raise ValueError("expected a bounded stop value per prefix and request")
    n = stop.shape[1]
    values, policy, quotes = {}, {}, {}
    clipped = compared = 0
    for node, edges in graph.items():
        options = np.full((5, 2, n), -1.)
        options[0] = stop[IDX[node[0]]]
        for m, p, yes, no in edges:
            options[1+m], cuts = step(values, yes, no, p, risk, update)
            clipped += cuts
            compared += 2*n
        if rounded:
            q = np.floor(options*SCALE).astype(np.int64)
            q[0] = np.ceil(options[0]*SCALE).astype(np.int64)
            quotes[node] = q
            a = q.argmax(0)
        else:
            a = options.argmax(0)
        policy[node] = a.astype(np.int8)
        values[node] = np.take_along_axis(options, a[None], axis=0)[0]
    return Plan(values[ROOT], policy, quotes, clipped, compared)


def evaluate(graph, stop, policy, risk=RISK, update=UPDATE):
    """Evaluate any Markov rule under a common law. risk=None follows physical mass."""
    values = {}
    for node, edges in graph.items():
        a = policy[node]
        u = np.broadcast_to(stop[IDX[node[0]]], a.shape).copy()
        legal = a == 0
        for m, p, yes, no in edges:
            take = a == 1+m
            if take.any():
                candidate, _ = step(values, yes, no, p, risk, update)
                u[take] = candidate[take]
            legal |= take
        if not legal.all():
            raise ValueError("unavailable action")
        values[node] = u
    return values[ROOT]


def choose(call, node, state, request, quotes):
    x, f = node
    remaining = CAP - sum(x)-sum(f)
    mask = sum(1<<m for m,j in enumerate(x) if j < 2)
    q = quotes[node][:,state,request]
    _, action = checked(call, (remaining,0,0,mask,1,1,1,1,*q.tolist()))
    if action != q.argmax():
        raise ArithmeticError("native selection disagrees")
    return action


def replay(decoder, code, request, initial, quotes, call, event):
    """Invoke event(head) only after dispatch. Update observed P on that boundary."""
    actions = []
    state = initial
    if state not in (0,1):
        raise ValueError("invalid initial preference index")
    def decide(x, f):
        a = choose(call, (x, f), state, request, quotes)
        actions.append(a)
        return a-1
    def attempt(m):
        nonlocal state
        success, state = event(m)
        if type(success) is not bool or state not in (0,1):
            raise ValueError("invalid event")
        return success
    media, x, f = decoder.run(int(code), decide, attempt)
    return media, x, f, actions


def exits(graph, policy, update=UPDATE):
    """Forward physical occupancy separated by initial preference, request and prefix."""
    n = policy[ROOT].shape[1]
    root = np.broadcast_to(np.eye(2)[:, :, None],(2,2,n)).copy()
    live, out = {ROOT:root}, np.zeros((2,n,len(IDX)))
    for node, edges in reversed(graph.items()):
        if node not in live:
            continue
        mass, a = live.pop(node), policy[node]
        out[...,IDX[node[0]]] += (mass*(a==0)).sum(1)
        for m,p,yes,no in edges:
            take = mass*(a==m+1)
            if not take.any():
                continue
            nxt = np.einsum("abn,bc->acn",take,law(p,update))
            for k,z in enumerate((yes,no)):
                if z not in live:
                    live[z] = np.zeros_like(root)
                live[z] += nxt[:,k*2:k*2+2,:]
    if live or abs(out.sum(-1)-1.).max()>1.e-12:
        raise ArithmeticError("probability mass not conserved")
    return out


def mean_floor(difference, utility, code, posterior, radius, anchor_error):
    """A sufficient lower bound for predicted mean gain under two distinct errors."""
    if not 0<=radius<=1 or not 0<=anchor_error<=1:
        raise ValueError("invalid error bound")
    gain = np.einsum("rnx,xny->rny",difference,utility[:,code])
    nominal = (gain*posterior[None]).sum(-1)
    ambiguity = np.maximum(gain.min(-1), nominal-radius*np.ptp(gain,axis=-1))
    return ambiguity - anchor_error*np.abs(difference).sum(-1)
