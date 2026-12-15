"""Enumerate all legal controls on coupled test streams for a fixed model.

Full-information bounds see the targets and future innovations. They are not
deployable policies. This is a batched numerical calculation, separately
matched to the original single-example policy and actual codec delivery.
"""
import argparse
import importlib
from collections import Counter
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from sklearn.datasets import load_digits
import torch

from frontier import (BUDGET, ETA, LABEL_FEE, LOG_FEE, PRICE, example,
                      fingerprint, initialize, load_original)


def panel_noise(indices, seed):
    """Materialize innovations only by content-step index, never by target."""
    core, normal, controllers = [], [], []
    for i in indices:
        g = torch.Generator().manual_seed(seed+10*i)
        core.append([dict(gaussian=torch.randn(1,32, generator=g, dtype=torch.double),
                          uniform=torch.rand(1,32, generator=g, dtype=torch.double))
                     for _ in range(4)])
        e = torch.Generator().manual_seed(seed+10*i+2)
        normal.append({k:torch.randn(1,*shape, generator=e, dtype=torch.double)
                       for k,shape in (("image",(3,16,16)), ("audio",(1024,)),
                                       ("video",(4,3,16,16)))})
        controllers.append(torch.Generator().manual_seed(seed+10*i+1))
    innovations = [[{k:torch.cat([x[t][k] for x in core]) for k in core[0][t]}]
                   for t in range(4)]
    noise = {k:torch.cat([x[k] for x in normal]) for k in normal[0]}
    return innovations, noise, controllers


def conditional_loss(raw, noise, target, sigma):
    """Label-marginal loss with the same nearest-even codec lattice."""
    q = {}
    for key,z in noise.items():
        latent = raw[key] + sigma * z
        scale = 32767 if key == "audio" else 255
        value = latent.tanh() if key == "audio" else latent.sigmoid()
        q[key] = (value * scale).round() / scale
    media = sum((q[k]-target[k]).square().flatten(1).mean(1) for k in q)
    sync = (q["video"][:,0]-q["image"]).square().flatten(1).mean(1)
    lp = torch.stack([v.log_softmax(-1).gather(1,target["text"][:,i:i+1])[:,0]
                      for i,v in enumerate(raw["text"])],1)
    text = torch.log1p(math.expm1(ETA*LABEL_FEE)*(1-lp.exp())).sum(1)/ETA
    return .75 * media + .2 * sync - LOG_FEE * lp.sum(1) + text


@torch.no_grad()
def tree(api, model, examples, indices, seed):
    public, target, _ = zip(*(examples[i] for i in indices), strict=True)
    # Group equal prompt lengths; the original token encoder has no padding.
    public = {k:torch.cat([x[k] for x in public]) for k in public[0]}
    target = {k:torch.stack([x[k] for x in target]) for k in target[0]}
    innovations, noise, controllers = panel_noise(indices,seed)
    credit = api.budget.ServiceBudget(BUDGET).charge("encode").charge("shared")
    root, _ = model.advance(model.encode(public),"shared",public,innovations=innovations[0])
    entries = {}
    sigma = importlib.import_module(api.backend.core.__package__+".model").EMISSION_SIGMA

    def walk(state, budget, actions, mass, live):
        ctrl = api.control.ControlContext(budget.remaining, BUDGET, horizon=4)
        law, _ = model.policy(state,ctrl,legal_mask=budget.mask())
        probs = law.exp()
        choice = torch.full((len(indices),),-1)
        for j in torch.nonzero(live).flatten().tolist():
            choice[j] = int(torch.multinomial(probs[j],1,generator=controllers[j]))
        support = torch.isfinite(law)
        if not torch.equal(support, support[:1].expand_as(support)):
            raise ArithmeticError("Action support is not prefix-determined")
        for j,action in enumerate(api.model.ACTIONS):
            if not bool(support[0,j]):
                continue
            stream = innovations[state.content_revision] if j<5 else None
            charged = budget.charge(action)
            after,_ = model.advance(state,action,public,innovations=stream)
            path = actions + (action,)
            if action == "stop":
                loss = conditional_loss(model.outputs(after),noise,target,sigma)
                entries[" ".join(path)] = (loss, charged.charge("delivery").spent,
                                         mass * probs[:,j], choice==j)
            else:
                walk(after,charged,path,mass * probs[:,j],choice==j)
    walk(root,credit,("shared",),torch.ones(len(indices),dtype=torch.double),
         torch.ones(len(indices),dtype=torch.bool))
    return entries


def summarize(loss, charges, law, selected, paths, price):
    risk = loss + price * charges
    moments = np.exp(ETA*risk)
    static = moments.mean(0)
    best = int(static.argmin())
    stop = paths.index("shared stop")
    known = moments.min(1)
    sampled = moments[selected]
    actor = (moments*law).sum(1)
    def ce(x):
        return -math.log(float(np.mean(x))) / ETA
    return {"price":price,"best_fixed":paths[best],"best_fixed_ce":ce(static[best]),
            "stop_after_shared_ce":ce(static[stop]),"policy_action_marginal_ce":ce(actor),
            "policy_draw_ce":ce(sampled),"clairvoyant_ce":ce(known),
            "clairvoyant_paths":dict(Counter(paths[i] for i in moments.argmin(1))),
            "draw_moments":sampled.tolist(),"stop_moments":moments[:,stop].tolist(),
            "two_shared_moments":moments[:,paths.index("shared shared stop")].tolist(),
            "draw_credits_mean":float(np.broadcast_to(charges,loss.shape)[selected].mean()),
            "action_marginal_credits_mean":float((law*charges).sum(1).mean())}


def matrix(api, model, examples, seed):
    lengths = np.array([p["tokens"].shape[1] for p,_,_ in examples])
    paths = None
    for size in np.unique(lengths):
        indices = np.flatnonzero(lengths == size).tolist()
        out = tree(api,model,examples,indices,seed)
        if paths is None:
            paths = sorted(out)
            costs = np.array([out[k][1] for k in paths])
            loss = np.zeros((len(examples),len(paths)))
            law = np.zeros_like(loss)
            chosen = np.zeros_like(loss,dtype=bool)
        if sorted(out)!=paths or not np.array_equal(costs,[out[k][1] for k in paths]):
            raise ArithmeticError("Prompt grouping changed feasible paths")
        for target,j in ((loss,0),(law,2),(chosen,3)):
            target[indices] = torch.stack([out[k][j] for k in paths],1).numpy()
    error = float(np.abs(law.sum(1)-1).max())
    if error>1e-12 or not (chosen.sum(1)==1).all() or not np.isfinite(loss).all():
        raise ArithmeticError("Invalid control tree")
    return paths, costs, loss, law, chosen, error


def evaluate(api, model, examples, seed):
    paths, costs, loss, law, chosen, error = matrix(api,model,examples,seed)
    stop = paths.index("shared stop")
    more = costs > costs[stop]
    thresholds = np.maximum(0., ((loss[:,stop,None]-loss[:,more]) /
                                (costs[more]-costs[stop])).max(1))
    return dict(paths=len(paths),examples=len(examples),max_mass_error=error,
                panel_sha256=fingerprint((paths,costs.tolist(),loss.tolist(),law.tolist())),
                max_credits=int(costs.max()),min_credits=int(costs.min()),
                prices_for_stop_to_dominate=thresholds.tolist(),
                at_tariff=summarize(loss,costs,law,chosen,paths,PRICE),
                zero_price=summarize(loss,costs,law,chosen,paths,0.))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source",required=True,type=Path)
    parser.add_argument("--fsdd",required=True,type=Path)
    parser.add_argument("--checkpoint",required=True,type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    with TemporaryDirectory() as tmp:
        api = load_original(args.source,Path(tmp)/"original")
        model = initialize(api)
        model.load_state_dict(torch.load(args.checkpoint,map_location="cpu",weights_only=True))
        digits = load_digits()
        panel = [example(args.fsdd,digits,i,True) for i in range(20)]
        result = evaluate(api,model,panel,910000)
        result["checkpoint_sha256"] = api.digest(model.state_dict())
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
