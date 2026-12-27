"""Frozen numerical qualification for NONLINEAR_SHARED_BOUNDARY_THEORY.md.

No model download, optimization library, or trainable external model is used.
Both factors of the declared tanh adapter change in the boundary solve.
"""
import hashlib
import json
import platform
import time
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent


def lse(x):
    top = np.max(x, axis=-1, keepdims=True)
    return np.squeeze(top, -1) + np.log(np.exp(x - top).sum(axis=-1))


class PanelAdapter:
    def __init__(self, config, case):
        rng = np.random.default_rng(case["seed"])
        self.r = case["field_rows"]
        self.n = config["panel_rows"]
        self.d = config["feature_width"] + 1
        self.h = config["hidden_width"]
        self.g = config["vocabulary_groups"]
        self.vocab = config["vocabulary_size"]
        self.groups = np.arange(self.vocab) % self.g
        self.z = np.concatenate([
            rng.normal(size=(self.r, self.n, self.d-1)) * config["feature_scale"],
            np.ones((self.r, self.n, 1))], axis=-1)
        self.base = rng.normal(size=(self.r, self.n, self.vocab)) * config["backbone_logit_scale"]
        self.targets = np.arange(self.r*self.n).reshape(self.r,self.n) % self.vocab
        # Rotate panel targets to avoid identical class mixtures in each panel.
        self.targets = (self.targets + np.arange(self.r)[:,None]) % self.vocab
        self.offset = np.stack([lse(self.base[..., self.groups == j]) for j in range(self.g)],axis=-1)
        self.p = self.h*self.d + self.g*self.h + self.g
        self.theta0 = rng.normal(size=self.p) * config["parameter_initialization_scale"]
        self.rng = rng

    def unpack(self, theta):
        cut = self.h*self.d
        cut2 = cut + self.g*self.h
        return theta[:cut].reshape(self.h,self.d), theta[cut:cut2].reshape(self.g,self.h), theta[cut2:]

    def evaluate(self, theta, full_vocab=False):
        U,V,b = self.unpack(theta)
        hidden = np.tanh(self.z @ U.T)
        logits = hidden @ V.T + b
        if full_vocab:
            total = self.base + logits[..., self.groups]
            losses = lse(total) - np.take_along_axis(total,self.targets[...,None],axis=-1)[...,0]
        else:
            total = self.offset + logits
            losses = (lse(total)
                - np.take_along_axis(self.base,self.targets[...,None],axis=-1)[...,0]
                - np.take_along_axis(logits,(self.targets%self.g)[...,None],axis=-1)[...,0])
        return losses.mean(axis=1)

    def jacobian(self, theta):
        U,V,b = self.unpack(theta)
        hidden = np.tanh(self.z @ U.T)
        total = self.offset + hidden @ V.T + b
        prob = np.exp(total - lse(total)[...,None])
        err = prob.copy()
        rows = np.arange(self.r)[:,None]
        samples = np.arange(self.n)[None,:]
        err[rows,samples,self.targets%self.g] -= 1
        gh = (err @ V) * (1-hidden**2)
        gU = np.einsum('inh,ind->ihd',gh,self.z)/self.n
        gV = np.einsum('ing,inh->igh',err,hidden)/self.n
        gb = err.mean(axis=1)
        return np.concatenate([gU.reshape(self.r,-1),gV.reshape(self.r,-1),gb],axis=1)

    def constants(self, radius):
        _,V,_ = self.unpack(self.theta0)
        vbound = float(np.linalg.norm(V,2)+radius)
        z = np.linalg.norm(self.z,axis=-1)
        A2 = self.h + vbound*vbound*z*z + 1
        second = z + 4/(3*np.sqrt(3))*vbound*z*z
        row_L = (0.5*A2+np.sqrt(2)*second).mean(axis=1)
        row_gradient = (np.sqrt(2)*np.sqrt(A2)).mean(axis=1)
        return float(np.linalg.norm(row_L)),row_L,row_gradient

    def fixture(self):
        return {"z":self.z.tolist(),"base_logits":self.base.tolist(),"targets":self.targets.tolist(),"theta0":self.theta0.tolist(),"groups":self.groups.tolist()}


def gate(sigma0,L,R,rnorm):
    sigma=sigma0-L*R
    if sigma<=0:
        return False,{"reason":"no positive singular-value lower bound"}
    q=L*rnorm/(2*sigma*sigma)
    movement=rnorm/(sigma*(1-q)) if q<1 else float('inf')
    return bool(q<1 and movement<R),{"sigma":sigma,"q":q,"movement_bound":movement}


def require_same_snapshot(expected, observed):
    """All derivative packets must bind the same actual evaluation point."""
    if observed != expected:
        raise ValueError("incompatible field snapshot")


def qualify_case(config,case):
    model=PanelAdapter(config,case)
    f0=model.evaluate(model.theta0)
    J0=model.jacobian(model.theta0)
    _,sv,Vh=np.linalg.svd(J0,full_matrices=False)
    B=Vh.T  # A fixed admitted physical subspace.
    sigma0=float(sv[-1])
    Lcap,_,_=model.constants(config["parameter_ball_cap"])
    R=min(config["parameter_ball_cap"],sigma0/(4*Lcap))
    L,row_L,row_gradient=model.constants(R)
    sigma=sigma0-L*R
    direction=np.zeros(model.r)
    direction[:min(2,model.r)]=-np.arange(1,min(2,model.r)+1)
    direction/=np.linalg.norm(direction)
    target=f0+sigma*R/2*direction
    r0=target-f0
    admitted,gate_data=gate(sigma0,L,R,float(np.linalg.norm(r0)))
    assert admitted
    grouped_error=float(np.max(np.abs(f0-model.evaluate(model.theta0,full_vocab=True))))
    assert grouped_error<2e-14
    fd_errors=[]
    step=config["directional_difference_step"]
    for _ in range(4):
        v=model.rng.normal(size=model.p); v/=np.linalg.norm(v)
        fd=(model.evaluate(model.theta0+step*v)-model.evaluate(model.theta0-step*v))/(2*step)
        fd_errors.append(float(np.max(np.abs(fd-J0@v))))
    assert max(fd_errors)<config["directional_derivative_absolute_tolerance"]
    alpha=np.zeros(model.r)
    iterations=[]
    for k in range(config["max_newton_steps"]):
        theta=model.theta0+B@alpha
        residual=target-model.evaluate(theta)
        if np.linalg.norm(residual)<=config["newton_tolerance"]:
            break
        K=model.jacobian(theta)@B
        delta=K.T@np.linalg.solve(K@K.T,residual)
        next_alpha=alpha+delta
        after=target-model.evaluate(model.theta0+B@next_alpha)
        linear_error=float(np.linalg.norm(K@delta-residual))
        bound=L/2*float(delta@delta)+linear_error
        # Comparison slack covers ordinary binary64 forward subtraction, not a rigorous enclosure.
        slack=64*np.finfo(float).eps*(1+np.linalg.norm(target)+np.linalg.norm(f0))
        assert np.linalg.norm(after)<=bound+slack
        assert np.linalg.norm(next_alpha)<R
        iterations.append({"step":k,"residual_before":float(np.linalg.norm(residual)),"residual_after":float(np.linalg.norm(after)),"delta_norm":float(np.linalg.norm(delta)),"curvature_plus_linear_bound":bound,"floating_comparison_slack":float(slack),"physical_edit_norm":float(np.linalg.norm(next_alpha)),"smallest_row_singular_value":float(np.linalg.svd(K,compute_uv=False)[-1])})
        alpha=next_alpha
    final_residual=float(np.linalg.norm(target-model.evaluate(model.theta0+B@alpha)))
    assert final_residual<=config["newton_tolerance"]
    assert sum(x["delta_norm"] for x in iterations)<=gate_data["movement_bound"]+1e-14
    # Independent worker operator, preserving all cross-worker products.
    K=J0@B
    split=max(1,model.r//2)
    parts=[K[:split],K[split:]]
    v=np.linspace(-0.7,0.9,model.r)
    vparts=[v[:split],v[split:]]
    parameter_vector=sum(P.T@vp for P,vp in zip(parts,vparts))
    distributed=np.concatenate([P@parameter_vector for P in parts])
    operator_error=float(np.linalg.norm(distributed-K@K.T@v))
    assert operator_error<1e-14
    # One stale peer: exercise the actual snapshot gate before hypothetical replay.
    stale=np.zeros(model.r);stale[0]=R/4
    stale_theta=model.theta0+B@stale
    expected_snapshot=hashlib.sha256(model.theta0.tobytes()).hexdigest()
    stale_snapshot=hashlib.sha256(stale_theta.tobytes()).hexdigest()
    require_same_snapshot(expected_snapshot, expected_snapshot)
    stale_rejected=False
    try:
        require_same_snapshot(expected_snapshot,stale_snapshot)
    except ValueError:
        stale_rejected=True
    assert stale_rejected
    Khat=K.copy();Khat[0]=(model.jacobian(stale_theta)@B)[0]
    rhat=r0.copy();rhat[0]=target[0]-model.evaluate(stale_theta)[0]
    stale_delta=Khat.T@np.linalg.solve(Khat@Khat.T,rhat)
    assert np.linalg.norm(stale_delta)<R
    stale_actual=float(np.linalg.norm(target-model.evaluate(model.theta0+B@stale_delta)))
    epsJ=float(row_L[0]*np.linalg.norm(stale))
    epsr=float(row_gradient[0]*np.linalg.norm(stale))
    epss=float(np.linalg.norm(Khat@stale_delta-rhat))
    stale_bound=epsr+epss+epsJ*float(np.linalg.norm(stale_delta))+L/2*float(stale_delta@stale_delta)
    assert stale_actual<=stale_bound+1e-12
    # A prescribed large target falls outside this theorem; no infeasibility is inferred.
    outside_admitted,_=gate(sigma0,L,R,10*sigma*R)
    assert not outside_admitted
    return {"seed":case["seed"],"parameter_count":model.p,"field_rows":model.r,"basis_columns":model.r,"sigma0":sigma0,"radius":R,"L":L,"gate":gate_data,"grouped_loss_absolute_error":grouped_error,"maximum_directional_derivative_error":max(fd_errors),"iterations":iterations,"final_target_residual":final_residual,"distributed_operator_error":operator_error,"stale_peer":{"epoch_mismatch_rejected":stale_rejected,"hypothetical_residual":stale_actual,"expanded_error_bound":stale_bound,"actual_J_error":float(np.linalg.norm(Khat-K,2)),"J_error_bound":epsJ,"actual_observation_error":float(np.linalg.norm(rhat-r0)),"observation_error_bound":epsr},"outside_domain_admitted":outside_admitted,"passed":True}, {**model.fixture(),"B":B.tolist(),"target":target.tolist()}


def main():
    started=time.perf_counter()
    config=json.loads((ROOT/'QUALIFICATION_PROTOCOL.json').read_text())
    results=[];fixtures=[]
    for case in config['cases']:
        result,fixture=qualify_case(config,case)
        results.append(result);fixtures.append(fixture)
    # Two worlds expose exactly the same local Gram/residual messages.
    Kplus=np.eye(2);Kminus=np.diag([1.,-1.]);r=np.ones(2)
    plus=np.linalg.solve(Kplus,r);minus=np.linalg.solve(Kminus,r)
    assert np.array_equal(np.sum(Kplus*Kplus,axis=1),np.sum(Kminus*Kminus,axis=1))
    assert not np.array_equal(plus,minus)
    rank_deficient=np.array([[1.,0.],[1.,0.]])
    rank_deficient_admitted=bool(np.linalg.matrix_rank(rank_deficient)==rank_deficient.shape[0])
    assert not rank_deficient_admitted
    output={"schema":"hepta.pft.nonlinear-shared-boundary-results.v1","cases":results,"local_gram_counterexample":{"same_messages":True,"solution_world_plus":plus.tolist(),"solution_world_minus":minus.tolist()},"rank_deficient_admitted":rank_deficient_admitted,"all_required_checks_passed":True,"scope":config['excluded_claims'],"execution":{"python":platform.python_version(),"numpy":np.__version__,"wall_seconds":time.perf_counter()-started,"script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"protocol_sha256":hashlib.sha256((ROOT/'QUALIFICATION_PROTOCOL.json').read_bytes()).hexdigest()}}
    (ROOT/'NONLINEAR_RESULTS.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
    (ROOT/'NONLINEAR_FIXTURES.json').write_text(json.dumps(fixtures,indent=2,sort_keys=True)+'\n')
    print(json.dumps(output,indent=2))


if __name__=='__main__':
    main()
