"""Enumerate two actual codewords jointly and compare moment values and gradients."""
import itertools
import json
from pathlib import Path

import torch
import fit


def verify():
    torch.manual_seed(5263)
    torch.set_default_dtype(torch.float64)
    torch.set_num_threads(1)
    n, width, d, classes = 7, 2, 3, 3
    data = json.loads(Path(__file__).with_name('input.json').read_text())
    f = torch.tensor(data['features']['physical'])
    x = torch.randn(n,6,d)
    w = torch.randn(width,d+1,requires_grad=True)
    y = torch.nn.functional.one_hot(torch.arange(n)%classes,classes).double()
    p = fit.word_prob(x,w)
    a,b = torch.tensor(list(itertools.product(range(64),repeat=2))).T
    features = torch.cat([torch.ones(len(a),1),f[a],f[b]],dim=-1)
    prob = p[:,0,a] * p[:,1,b]
    gram_reference = (features.T * prob.mean(0)) @ features
    target_reference = features.T @ (prob.T @ y) / n
    gram,target = fit.gram_rhs(p,f,y)
    h=fit.readout(p,f,y)
    def explicit_risk(weights):
        pp=fit.word_prob(x,weights)
        pairs=pp[:,0,a] * pp[:,1,b]
        return (pairs*((features@h)[None,:,:]-y[:,None,:]).square().sum(-1)).sum(-1).mean()
    value=fit.risk(p,f,h,y)
    other=explicit_risk(w)
    g=torch.autograd.grad(value,w)[0]
    g_ref=torch.autograd.grad(other,w)[0]
    plus=w.detach().clone(); minus=plus.clone(); plus[1,0]+=1e-5; minus[1,0]-=1e-5
    fd=(explicit_risk(plus)-explicit_risk(minus))/(2e-5)
    stats=dict(max_probability_sum_error=(p.sum(-1)-1).abs().max().item(),
               gram_max_abs=(gram_reference-gram).abs().max().item(),rhs_max_abs=(target_reference-target).abs().max().item(),
               square_risk_abs=(value-other).abs().item(),autograd_max_abs=(g-g_ref).abs().max().item(),
               finite_difference_abs=(fd-g[1,0]).abs().item())
    assert max(stats.values())<1e-8,stats
    return stats


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
