"""Value of observing the first Hepta event, within two feasible schedules.

Cross prefix innovations with an independent set of suffix innovations per
input. A blind, randomized comparator preserves the plan frequencies per
input exactly and removes their dependence on the realized event.
"""
import argparse
import importlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.datasets import load_digits
import torch

from enumerate_control import conditional_loss
from frontier import BUDGET, ETA, PRICE, example, fingerprint, initialize, load_original
from route import bins, ce

PLANS = (("stop",),("text","audio","stop"))


def innovations(n,rng):
    return {"gaussian":torch.randn(n,32,generator=rng,dtype=torch.double),
            "uniform":torch.rand(n,32,generator=rng,dtype=torch.double)}


@torch.no_grad()
def surfaces(api, model, public, target, seed, p, f):
    """Return moment surfaces and pre-decision observations, in separate arrays."""
    g = torch.Generator().manual_seed(seed)
    h = torch.Generator().manual_seed(seed+1)
    emit = torch.Generator().manual_seed(seed+2)
    x = {k:v.expand(p*f,*v.shape[1:]).contiguous() for k,v in public.items()}
    y = {k:v.expand(p*f,*v.shape) for k,v in target.items()}
    init = model.encode(x)
    first = [{k:v.repeat_interleave(f,0) for k,v in innovations(p,g).items()}]
    shared,aux = model.advance(init,"shared",x,innovations=first)
    event = shared.core[0]["event"].view(p,f,-1)
    probability = aux["trace"][0]["event_probability"]
    if not torch.equal(event,event[:,:1].expand_as(event)) or not torch.equal(
            probability,probability[:1].expand_as(probability)):
        raise ArithmeticError("Prefix information depends on suffix or probability depends on draw")
    residual = (event[:,0] - probability[0]).numpy()
    obs = (int(public["tokens"][0,0]==ord("r")),init.context[0].numpy(),residual)
    future = [[{k:v.repeat(p,1) for k,v in innovations(f,h).items()}] for _ in range(2)]
    module = importlib.import_module(api.backend.core.__package__+".model")
    noise = {k:torch.randn(f,*shape,generator=emit,dtype=torch.double).repeat(p,*([1]*len(shape)))
             for k,shape in module.SHAPES.items()}
    out = []
    for plan in PLANS:
        state = shared
        budget = api.budget.ServiceBudget(BUDGET).charge("encode").charge("shared")
        for t,a in enumerate(plan):
            budget = budget.charge(a)
            state,_ = model.advance(state,a,x,innovations=None if a=="stop" else future[t])
        cost = budget.charge("delivery").spent
        terminal = conditional_loss(model.outputs(state),noise,y,module.EMISSION_SIGMA)
        out.append((ETA*(terminal+PRICE*cost)).exp().view(p,f).numpy())
    return obs,np.stack(out,-1)


def sample(api,model,rows,seed,p,f):
    data = [surfaces(api,model,pub,target,seed+10*i,p,f)
            for i,(pub,target,_) in enumerate(rows)]
    obs,tables = zip(*data,strict=True)
    return obs,np.stack(tables)


def fit(obs, values, train):
    labels = [int(t["text"][1]) for _,t,_ in train]
    centers = np.array([[np.mean([o[1] for o,d in zip(obs,labels,strict=True)
                                  if o[0]==right and d==digit],axis=0)
                         for digit in range(2)] for right in range(2)])
    tags = bins(obs,centers,1)
    residual = np.stack([o[2] for o in obs])
    difference = (values[...,1]-values[...,0]).mean(2)
    group_cost, weights = [], []
    for k in range(4):
        z,d = residual[tags==k],difference[tags==k]
        if not len(z):
            raise ValueError("No examples for a route")
        x = (z-z.mean(1,keepdims=True)).reshape(-1,32)
        y = (d-d.mean(1,keepdims=True)).reshape(-1)
        weights.append(np.linalg.solve(x.T@x+np.eye(32),x.T@y))
        group_cost.append(float(d.mean()))
    return centers,np.asarray(group_cost),np.stack(weights)


def choose(fit_result,obs):
    # Neither scores nor targets from the test split are arguments.
    centers,cost,weights = fit_result
    tags = bins(obs,centers,1)
    base = cost[tags,None]
    current = np.einsum("npd,nd->np",np.stack([o[2] for o in obs]),weights[tags])
    return np.broadcast_to(base<0,current.shape), base+current<0


def price(values, initial, event):
    conditional = values.mean(2)
    delta = conditional[...,1]-conditional[...,0]
    stop = conditional[...,0]
    frequencies = event.mean(1,keepdims=True)
    matched = stop+frequencies*delta
    actual = stop+event*delta
    blind_gap = float(matched.mean()-actual.mean())
    covariance = float(((event-frequencies)*(delta-delta.mean(1,keepdims=True))).mean())
    if abs(blind_gap+covariance)>1e-12:
        raise ArithmeticError("Matched control identity failed")
    return {"n":len(values),"p":values.shape[1],"f":values.shape[2],
            "stop_ce":ce(stop),"always_refine_ce":ce(conditional[...,1]),
            "initial_ce":ce(stop+initial*delta),"observed_ce":ce(actual),
            "blind_matched_ce":ce(matched),"matched_moment_reduction":blind_gap,
            "within_input_covariance":covariance,
            "observed_vs_blind_ce_gain":ce(actual)-ce(matched),
            "initial_refine_share":float(initial.mean()),
            "observed_and_blind_refine_share":float(event.mean()),
            "observed_and_blind_mean_credits":105+50*float(event.mean()),
            "inputs_with_observed_switching":int(((frequencies>0)&(frequencies<1)).sum()),
            "public_oracle_ce":ce(conditional.mean(1).min(-1)),
            "prefix_oracle_bound_ce":ce(conditional.min(-1)),
            "full_oracle_bound_ce":ce(values.min(-1)),
            "moments_sha256":fingerprint(values.tolist()),
            "choices_sha256":fingerprint(event.tolist())}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--fsdd",type=Path,required=True)
    parser.add_argument("--checkpoint",type=Path,required=True)
    args=parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with TemporaryDirectory() as tmp:
        api=load_original(args.source,Path(tmp)/"original")
        model=initialize(api)
        model.load_state_dict(torch.load(args.checkpoint,map_location="cpu",weights_only=True))
        digits=load_digits()
        train=[example(args.fsdd,digits,i) for i in range(96)]
        train_obs,train_values=sample(api,model,train,350000,8,4)
        fitted=fit(train_obs,train_values,train)
        result={"model_sha256":api.digest(model.state_dict()),"train_seed":350000,
                "group_delta":fitted[1].tolist(),"coefficient_sha256":fingerprint(fitted[2].tolist()),
                "train":price(train_values,*choose(fitted,train_obs))}
        for label,n,fresh,seed in (("held_speakers",20,False,970000),
                                    ("fresh_recordings",40,True,980000)):
            rows=[example(args.fsdd,digits,i,True,fresh=fresh) for i in range(n)]
            obs,values=sample(api,model,rows,seed,12,8)
            result[label]=dict(seed=seed,**price(values,*choose(fitted,obs)))
        print(json.dumps(result,indent=2,allow_nan=False,sort_keys=True))
