"""Four-state self-adjoint price response and independently discretized coupled equations."""
from pathlib import Path
import json
import subprocess

import numpy as np
from scipy.linalg import eigh
from scipy.sparse import diags, csr_matrix, kron, eye
from scipy.sparse.linalg import splu
from scipy.special import ndtr


def scalar_gains(lambdas):
    price_module = str(Path(__file__).resolve().with_name("prospective_wall.js"))
    javascript = """
      const {finiteResponse} = require(process.argv[1]);
      const lambdas = JSON.parse(process.argv[2]);
      process.stdout.write(JSON.stringify(lambdas.map(x => finiteResponse(x/2,4096).assetGain)));
    """
    output = subprocess.check_output(["node","-e",javascript,price_module,json.dumps(lambdas.tolist())])
    return np.array(json.loads(output))


def coupled_grid(generator, nx, nt):
    # State-dependent bond and equity perturbations are actual joint solves, without eigendecomposition.
    n = len(generator)
    r, delta, sigma, q, m, alpha, coupon, par, tax = .08,.02,.23,.09,1.,.6,6.39,61.68,.27
    b = 67.4415153901
    var, mu, R = sigma*sigma, r-delta-sigma*sigma/2, alpha*b/m
    dxx = -2*(delta*b-(1-tax)*coupon+R-par/m)/var
    grid = 10*np.expm1(4*np.arange(nx+1)/nx)/np.expm1(4)
    hm,hp = np.diff(grid)[:-1],np.diff(grid)[1:]
    low, high = (var-mu*hp)/(hm*(hm+hp)), (var+mu*hm)/(hp*(hm+hp))
    lap = diags((low[1:],-(low+high),high[:-1]),(-1,0,1))
    spatial = nx-1
    operator = kron(lap,eye(n)) + kron(eye(spatial),csr_matrix(generator))
    ident = eye(n*spatial,format="csc")
    dt = m/nt
    debt_step = splu(((q+1/dt)*ident-operator).tocsc())
    a, zq = mu/var, np.sqrt(mu*mu+2*var*q)/var
    def debt_wall_forcing(t):
        u, v = a*sigma*np.sqrt(t), zq*sigma*np.sqrt(t)
        pdf = lambda v: np.exp(-v*v/2)/np.sqrt(2*np.pi)
        fx = -2*pdf(u)/(sigma*np.sqrt(t))-2*a*ndtr(u)
        gx = -a+zq*(1-2*ndtr(v))-2*pdf(v)/(sigma*np.sqrt(t))
        return R+np.exp(-q*t)*(par/m-coupon/(m*q))*fx-(R-coupon/(m*q))*gx

    state_eye = np.eye(n)
    debt = np.zeros((spatial*n,n))
    lead = -2*(par/m-R)/(sigma*np.sqrt(2*np.pi))
    for j in range(nt):
        start,end = j*dt,(j+1)*dt
        mid = (start+end)/2
        # Average the singular part of h(T) exactly across each remaining-maturity bin.
        h_avg = 2*lead/(np.sqrt(end)+np.sqrt(start))+debt_wall_forcing(mid)-lead/np.sqrt(mid)
        rhs = debt/dt
        rhs[:n] += low[0]*h_avg*state_eye
        debt = debt_step.solve(rhs)
    equity = splu((r*ident-operator).tocsc())
    sources = np.concatenate([debt,-np.tile(state_eye,(spatial,1))],axis=1)
    sources[-n:,n:] += -high[-1]*np.linalg.inv(r*state_eye-generator)
    values = equity.solve(sources)
    h, g = grid[1],grid[2]-grid[1]
    slope = (h+g)*values[:n]/(g*h)-h*values[n:2*n]/(g*(h+g))
    J = dxx*state_eye + slope[:,:n]
    return b*np.linalg.solve(J,-slope[:,n:])


def recover_generator(response, stationary):
    # The constant mode is fixed by row sums. Recover the other directions from
    # the measured response, using only detailed balance and the known contract.
    sqrt_w = np.sqrt(stationary)
    symmetric = sqrt_w[:,None]*response/sqrt_w[None,:]
    projection = np.eye(len(stationary))-np.outer(sqrt_w,sqrt_w)
    measured, modes = eigh(projection@((symmetric+symmetric.T)/2)@projection)
    nonconstant = measured>1e-6
    measured, modes = measured[nonconstant],modes[:,nonconstant]
    module = str(Path(__file__).resolve().with_name("prospective_wall.js"))
    javascript = """
      const {finiteResponse} = require(process.argv[1]);
      const targets = JSON.parse(process.argv[2]);
      const recovered = targets.map(target => {
        let a=0,b=16;
        if (!(finiteResponse(0,4096).assetGain>=target && target>=finiteResponse(8,4096).assetGain))
          throw Error('Measured eigenvalue lies outside this search bracket.');
        for(let k=0;k<38;k++){
          const mid=(a+b)/2;
          if(finiteResponse(mid/2,4096).assetGain>target) a=mid; else b=mid;
        }
        return (a+b)/2;
      });
      process.stdout.write(JSON.stringify(recovered));
    """
    observed = json.dumps(measured.tolist())
    recovered = json.loads(subprocess.check_output(["node","-e",javascript,module,observed]))
    return -(modes*np.array(recovered))@modes.T/sqrt_w[:,None]*sqrt_w[None,:]


def main():
    weights = np.array([.10,.20,.30,.40])
    sqrt_w = np.sqrt(weights)
    conductances = np.array([.06,.10,.20])
    generator = np.zeros((4,4))
    for k, edge in enumerate(conductances):
        generator[k,k+1] = edge/weights[k]
        generator[k+1,k] = edge/weights[k+1]
    generator -= np.diag(generator.sum(axis=1))
    eigenvalues, modes = eigh(-sqrt_w[:,None]*generator/sqrt_w[None,:])
    eigenvalues[0] = 0
    gains = scalar_gains(eigenvalues)
    model = (modes*gains)@modes.T/sqrt_w[:,None]*sqrt_w[None,:]
    target = np.array([.10,-.05,.04,-.08])
    edit = np.linalg.solve(model,target)
    rows = []
    for nx,nt in ((300,300),(600,1000),(1000,2500)):
        calculated = coupled_grid(generator,nx,nt)
        err = np.max(abs(model-calculated))
        applied = calculated@edit
        rows.append({"space":nx,"time":nt,"maxMatrixError":float(err),
                     "maxTargetError":float(max(abs(applied-target))),"result":applied.tolist()})
    recovered_Q = recover_generator(calculated,weights)
    max_Q_error = float(np.max(abs(recovered_Q-generator)))
    assert max_Q_error < .002
    assert rows[-1]["maxMatrixError"]<.002
    assert rows[-1]["maxTargetError"]<.00012
    assert np.all(np.diff(gains)<0)
    assert np.max(abs(model@np.ones(4)-gains[0]))<1e-11
    print(json.dumps({"generator":generator.tolist(),"stationary":weights.tolist(),"spectrum":eigenvalues.tolist(),
                      "gains":gains.tolist(),"conditionL2pi":float(gains[0]/gains[-1]),
                      "responseMatrix":model.tolist(),"target":target.tolist(),"costEdit":edit.tolist(),
                      "coupledGrid":rows,"recoveredGenerator":recovered_Q.tolist(),"maxRateError":max_Q_error},indent=2))


if __name__ == "__main__":
    main()
