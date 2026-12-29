"""Reconstruct the compact two-clock policy from its scalar law without importing other modules."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

RESEARCH = Path(__file__).resolve().parents[3]/"research"
DEST = RESEARCH/"hcsn_roi_guard_20261228"
SIZES = ("0.1B","0.5B","1B")
LANES = np.arange(1,5)


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def transition(v,cadence,sign):
    # v is one of the three possible observation values for an action.
    p = Fraction(5,9)
    q = (1+4*p)/9
    shifted = (9*q-2*p)/7
    j = 2*(q-shifted)
    w = 3*j/5
    u = (j+6*w)/5
    b = ((3-2*q)/2+u-w)/3
    a = (3-2*q)/4-b-u
    drive = sign*.4*v
    clock = np.float32(np.log((cadence-.05)/(1-cadence)))+4*(np.abs(v)-1)
    delta = .05+.95/(1+np.exp(-clock))
    x = np.maximum(.825-drive,0)
    z = np.exp(-x)
    tail = -np.expm1(-x)
    call = np.clip(tail**2*(float(a/b)*(2+z)+float(u/b)*(3+2*z+z*z))
                   +float(w/b)*(x*z**4-tail),0,1)
    put = np.clip((1+3*x)*np.exp(-3*x),0,1)
    hit = np.where(.825>=drive,(.625+.5*x)*z*z,1-.375*np.exp(2*np.minimum(.825-drive,0)))
    rate = .5+hit
    equilibrium = .5/rate
    target = (3*call+9*put+4*equilibrium*hit)/16
    db = np.exp(-.75*delta)
    da = np.exp(-rate*delta)
    r = (rate-.75)*delta
    phi = np.where(abs(r)<1.e-4,1+r*(-.5+r*(1/6-r/24)),
                   -np.expm1(-r)/np.where(abs(r)<1.e-4,1.,r))
    cross = .1875*hit*delta*db*phi
    return np.stack([db,cross,-np.expm1(-.75*delta)*target-cross*equilibrium,
                     da,-np.expm1(-rate*delta)*equilibrium])


TABLE = np.stack([transition(np.array([-1.,0.,1.],"f4"),dt,sign)
                  for dt in (.91,.135) for sign in (1,-1)])
need(TABLE.shape==(4,5,3) and TABLE.dtype==np.float32,"transition table")


def initial(n):
    return np.full((n,4,2,4),.5,"f4")


def update(state,action,reward):
    direction = ((action[:,None]==LANES)*(2*reward[:,None]-1)).astype(np.int8)
    out = np.empty_like(state)
    vote = np.zeros_like(direction,dtype="<f4")
    for slot in range(4):
        db,cross,rb,da,ra = TABLE[slot][:,direction+1]
        boundary,ready = state[:,slot,0],state[:,slot,1]
        out[:,slot,0] = db*boundary+cross*ready+rb
        out[:,slot,1] = da*ready+ra
        term = 6*(out[:,slot,0]-.375)
        vote += term if slot%2==0 else -term
    return out,.5+.125*vote/.7285917876150405


def select(score,cost,allowed):
    net = np.where(allowed,score-cost,-np.inf)
    return np.argmax(np.column_stack([np.zeros(len(net)),net]),axis=1)


def replay(available_y,fees,allowed):
    # On-policy reconstruction: only an incumbent's previous chosen scalar enters this routine.
    n,ticks = available_y.shape
    state = initial(n)
    act = np.zeros(n,dtype=int)
    signal = np.zeros(n)
    ema = np.full((n,4),.5)
    states,decisions,suggestions = [],[],[]
    for t in range(ticks):
        state,score = update(state,act,signal)
        ema += .2*(act[:,None]==LANES)*(signal[:,None]-ema)
        act = select(score,fees[:,t],allowed[:,t])
        proposal = select(ema,fees[:,t],allowed[:,t])
        states.append(state)
        decisions.append(act)
        suggestions.append(proposal)
        signal = available_y[:,t]
    return tuple(np.stack(x,axis=1) for x in (states,decisions,suggestions))


def read(root):
    source = RESEARCH/"hcsn_evidence_20261228/closed_review.jsonl"
    pins = {x["size"]:x["archive_sha256"] for x in map(json.loads,source.read_text().splitlines())}
    first = None
    for size in SIZES:
        path = root/size/"trial.npz"
        need(sha256(path.read_bytes()).hexdigest()==pins[size],"archive pin")
        with np.load(path,allow_pickle=False) as f:
            need(tuple(f["arms"][:4])==("dense","reset","compact","ema"),"arm order")
            arrays = (f["means"],f["outcomes"],f["fees"],f["allow"],f["choices"][:4])
        if first is None:
            first = arrays
        for a,b in zip(arrays,first):
            np.testing.assert_array_equal(a,b)
    means,outcomes,fees,allowed,actions = first
    need(means.shape==(24,48,4) and actions.shape==(4,24,48),"world count")
    need(np.all(np.sort(means,axis=-1)==[.12,.35,.65,.88]),"permutation support")
    # Check the EMA estimator on its own trajectory before reusing it on compact histories.
    moving = np.full((24,4),.5)
    for t in range(48):
        chosen = select(moving,fees[:,t],allowed[:,t])
        np.testing.assert_array_equal(chosen,actions[3,:,t])
        moving += .2*(chosen[:,None]==LANES)*(outcomes[:,t]-moving)
    own = actions[2]
    observed = (outcomes*(own[:,:,None]==LANES)).sum(axis=2)
    states,base,proposal = replay(observed,fees,allowed)
    np.testing.assert_array_equal(own,base)
    np.testing.assert_array_equal(means,np.rint(means*100)/100)
    need(np.isin(outcomes,[0,1]).all() and np.all((fees>=.05)&(fees<=.6)),"trial support")
    return states,base,proposal,means,outcomes,fees,allowed,actions[0]
