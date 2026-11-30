"""Compare the spectral layer and its gradients to independent scalar pricing."""
import itertools
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.linalg import eigh
import torch

from wall import ProspectiveWall

HERE=Path(__file__).resolve().parent
torch.set_num_threads(1)
def exact_gains(lams):
    script="const f=require(process.argv[1]).finiteResponse;const a=JSON.parse(process.argv[2]); console.log(JSON.stringify(a.map(v=>f(Math.max(0,v)/2,16384).assetGain)))"
    result=subprocess.check_output(["node","-e",script,str(HERE.parent/"stopping"/"prospective_wall.js"),json.dumps(np.asarray(lams).tolist())])
    return np.array(json.loads(result))
def truth(pi,edges,logits,costs):
    degree=np.bincount(np.ravel(edges),minlength=len(pi))
    L=np.zeros((len(pi),len(pi)))
    for (i,j),ell in zip(edges,logits):
        conductance=2*min(pi[i]/degree[i],pi[j]/degree[j])/(1+np.exp(-ell))
        L[i,i]+=conductance/pi[i];L[j,j]+=conductance/pi[j]
        L[i,j]-=conductance/np.sqrt(pi[i]*pi[j]);L[j,i]=L[i,j]
    lam,u=eigh(L)
    return ((costs*np.sqrt(pi)) @ u * exact_gains(lam)) @ u.T / np.sqrt(pi),lam
def check(kind,pi,edges,params):
    rng=np.random.default_rng(20261130)
    cost=rng.normal(size=(3,len(pi)))*.10
    target=rng.normal(size=cost.shape)
    m=ProspectiveWall(pi,edges)
    with torch.no_grad():m.edge_logits.copy_(torch.tensor(params))
    c=torch.tensor(cost,requires_grad=True)
    shift=m(c)
    g,cg=torch.autograd.grad((shift*torch.tensor(target)).sum(),(m.edge_logits,c))
    actual,lam=truth(pi,edges,params,cost)
    step=1e-4
    error=0.
    for i in range(len(edges)):
        delta=np.zeros(len(edges));delta[i]=step
        p,_=truth(pi,edges,params+delta,cost);n,_=truth(pi,edges,params-delta,cost)
        error=max(error,abs(((p-n)*target).sum()/(2*step)-g[i].item()))
    exact_grad,_=truth(pi,edges,params,target/pi)
    # The physical-coordinate transpose is Pi T Pi^{-1}.
    cost_error=np.max(np.abs(cg.numpy()-exact_grad*pi))
    inv=m.cost_for_wall_shift(shift).detach().numpy()
    return dict(kind=kind,eigenvalues=lam.tolist(),max_value_error=float(np.max(np.abs(shift.detach().numpy()-actual))),
                grad_cost_error=float(cost_error),grad_edge_error=float(error),inverse_roundtrip_error=float(np.max(np.abs(inv-cost))))
def identify():
    # Teach a new 4-state cell from noisy, observable *local wall* responses.
    # The labels are synthetic fixed-contract responses, not final task labels.
    pi=np.array([.1,.2,.3,.4]); edges=[(0,1),(1,2),(2,3)]
    reference=np.array([-.4,1.1,-.8])
    rng=np.random.default_rng(338); input_fields=rng.normal(0,.1,(56,4))
    truth_rows,_=truth(pi,edges,reference,input_fields)
    m=ProspectiveWall(pi,edges)
    x=torch.tensor(input_fields); y=torch.tensor(truth_rows)
    ytr=y[:40]+torch.tensor(rng.normal(0,1e-4,(40,4)))
    opt=torch.optim.LBFGS(m.parameters(),lr=1,max_iter=35,tolerance_grad=1e-12,tolerance_change=1e-15,line_search_fn="strong_wolfe")
    calls=0
    def closure():
        nonlocal calls
        calls+=1;opt.zero_grad();loss=(m(x[:40])-ytr).square().mean();loss.backward();return loss
    before=(m(x[40:])-y[40:]).square().mean().sqrt().item()
    opt.step(closure)
    after=(m(x[40:])-y[40:]).square().mean().sqrt().item()
    # Changing independent conductances cannot be identified by constant-only perturbations.
    flat=torch.ones((3,4),dtype=torch.float64)*.08
    upstream=torch.tensor([.1,-.3,.5,.9],dtype=torch.float64)
    no_info=torch.autograd.grad((m(flat)*upstream).sum(),m.edge_logits)[0].abs().max().item()
    return dict(train=40,held=16,train_noise_sd=.0001,oracle_logits=reference.tolist(),estimated_logits=m.edge_logits.detach().tolist(),
                held_rmse_before=before,held_rmse_after=after,closure_calls=calls,max_flat_probe_edge_gradient=no_info)
def main():
    pi=np.array([.1,.2,.3,.4]);edges=[(0,1),(1,2),(2,3)];p=np.array([-.4,1.1,-.8])
    uniform=np.full(4,.25);complete=list(itertools.combinations(range(4),2))
    checks=[check("unequal rates",pi,edges,p),check("triple-degenerate modes",uniform,complete,np.zeros(6)),
            check("near-degenerate modes",uniform,complete,np.linspace(-1e-8,1e-8,6))]
    assert max(x["grad_edge_error"] for x in checks)<3e-7
    assert max(x["max_value_error"] for x in checks)<1e-7
    assert max(x["grad_cost_error"] for x in checks)<1e-6
    assert max(x["inverse_roundtrip_error"] for x in checks)<1e-7
    identified=identify()
    assert identified["held_rmse_after"]<identified["held_rmse_before"]/20
    assert identified["max_flat_probe_edge_gradient"]<1e-12
    pgrid=np.linspace(0,4,257)
    spec=json.loads((HERE/"coefficients.json").read_text())
    from numpy.polynomial.chebyshev import chebval
    exact=exact_gains(pgrid)
    gain_error=float(np.max(np.abs(chebval(pgrid/2-1,spec["forward"])-exact)))
    reciprocal_error=float(np.max(np.abs(chebval(pgrid/2-1,spec["inverse"])-1/exact)))
    print(json.dumps(dict(spectrum_grid_points=len(pgrid),scalar_gain_max_error=gain_error,inverse_gain_max_error=reciprocal_error,
                          cases=checks,identification=identified),indent=2))
if __name__=="__main__":main()
