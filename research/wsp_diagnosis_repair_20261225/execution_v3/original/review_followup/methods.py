"""Conventional weight-only repair proposals. Inputs contain no fault metadata."""
from dataclasses import dataclass
import math

import numpy as np
import scipy
from scipy.optimize import LinearConstraint, Bounds, minimize
import torch
from torch.nn import functional as F

from confirmatory import baselines
from train_small_models import MLP32

WEIGHT = 'classifier.weight'
BIAS = 'classifier.bias'


@torch.no_grad()
def activation(state, images):
    model = MLP32().cpu().eval()
    model.load_state_dict(state, strict=True)
    return model.features(images)


def metric(predictions, labels):
    confusion = torch.bincount(labels*10+predictions, minlength=100).reshape(10,10)
    recall = (confusion.diag().double()/confusion.sum(1)).tolist()
    assert all(math.isfinite(r) for r in recall)
    return dict(balanced_accuracy=sum(recall)/10, accuracy=float(confusion.trace()/confusion.sum()),
                recall=recall, confusion_matrix=confusion.tolist())


def diagnose(features, labels, state):
    source = F.linear(features, state[WEIGHT], state[BIAS])
    before = metric(source.argmax(1), labels)
    return min(range(10), key=before['recall'].__getitem__), source, before


def byte_equal(a, b):
    return a.contiguous().numpy().tobytes()==b.contiguous().numpy().tobytes()


def valid_weight(state, weight, row=None):
    source=state[WEIGHT]
    if weight.shape!=source.shape or weight.dtype!=source.dtype or not bool(weight.isfinite().all()):
        return False
    if row is None:
        return True
    return byte_equal(source[:row],weight[:row]) and byte_equal(source[row+1:],weight[row+1:])


@dataclass
class Proposal:
    id: str
    weight: torch.Tensor | None
    metadata: dict


@torch.no_grad()
def directions(state, images, labels, row, fixed):
    """Use the frozen arithmetic and verify full-strength checkpoint equality."""
    H=activation(state,images).float()
    logits=F.linear(H,state[WEIGHT],state[BIAS]).float()
    idx=torch.arange(len(labels))
    others=logits.clone()
    others[idx,labels]=-torch.inf
    deficit=(others.max(1).values+fixed['margin']-logits[idx,labels]).clamp_min(0)
    residual=torch.zeros_like(logits)
    residual[idx,labels]=deficit
    gram=H.T@H
    ridge=gram.trace()/H.shape[1]*fixed['ridge_factor']
    identity=torch.eye(H.shape[1],dtype=H.dtype)
    full={
        'ridge':torch.linalg.solve(gram+ridge*identity,H.T@residual).T,
        'pinv':(torch.linalg.pinv(H,rtol=fixed['pinv_rtol'])@residual).T,
    }
    expected,_=baselines.candidates(state,images,labels)
    for method,delta in full.items():
        assert byte_equal(state[WEIGHT]+delta,expected[method][WEIGHT])
    # Selecting a column of the full solution is algebraically the same fit
    # against the diagnosed column of R, including zero off-class targets.
    local={}
    for name,delta in full.items():
        selected=torch.zeros_like(delta)
        selected[row]=delta[row]
        local[name]=selected
    return {'all':full,'localized':local},float(ridge)


def analytical_grid(state, directions, strength, order, row=None):
    for name in order:
        for alpha in strength:
            if row is None:
                weight=state[WEIGHT]+alpha*directions[name]
            else:
                weight=state[WEIGHT].clone()
                weight[row]+=alpha*directions[name][row]
            yield Proposal(f'{name}_{alpha:.2f}',weight,dict(direction=name,alpha=alpha))


def adam(state, H, labels, row, cfg):
    """Yield fixed-horizon checkpoints without consuming validation feedback."""
    W=state[WEIGHT]
    editable=torch.nn.Parameter((W if row is None else W[row]).clone())
    opt=torch.optim.Adam([editable],lr=cfg['learning_rate'])
    generator=torch.Generator().manual_seed(cfg['batch_seed'])
    def weights():
        if row is None:
            return editable
        return torch.cat((W[:row],editable[None,:],W[row+1:]),dim=0)
    for epoch in range(1,cfg['epochs']+1):
        for ids in torch.randperm(len(labels),generator=generator).split(cfg['batch_size']):
            opt.zero_grad(set_to_none=True)
            loss=F.cross_entropy(F.linear(H[ids],weights(),state[BIAS]),labels[ids])
            loss.backward()
            opt.step()
        yield Proposal(f'epoch_{epoch:04}',weights().detach().clone(),dict(epoch=epoch))


def qp(features, labels, logits, row, gamma, config):
    """Solve the convex QP with explicit nonnegative slacks."""
    H=features.double().numpy()
    Z=logits.double().numpy()
    y=labels.numpy()
    original=logits.argmax(1).numpy()
    own=y==row
    protected=(y!=row)&(original==y)
    Hc=H[own]
    Hp=H[protected]
    n,width=Hc.shape
    penalty=max(config['lambda_floor'],config['lambda_scale']*np.square(H).sum()/H.size)
    rivals=Z[own].copy()
    rivals[:,row]=-np.inf
    deficit=gamma-(Z[own,row]-rivals.max(1))
    gap=Z[protected,y[protected]]-Z[protected,row]
    ceiling=gap-np.minimum(config['epsilon_max'],np.maximum(0,gap))
    lower_form=np.column_stack((Hc,np.eye(n)))
    upper_form=np.column_stack((Hp,np.zeros((len(Hp),n))))
    A=np.row_stack((lower_form,upper_form))
    lower=np.r_[deficit,np.full(len(Hp),-np.inf)]
    upper=np.r_[np.full(n,np.inf),ceiling]
    x0=np.r_[np.zeros(width),np.maximum(0,deficit)]
    diagonal=np.r_[np.full(width,penalty),np.full(n,1/n)]
    fit=minimize(lambda v:0.5*np.dot(diagonal*v,v),x0,jac=lambda v:diagonal*v,
                 method='SLSQP',constraints=LinearConstraint(A,lower,upper),
                 bounds=Bounds(np.r_[np.full(width,-np.inf),np.zeros(n)],np.inf),
                 options={'ftol':config['ftol'],'maxiter':config['maxiter']})
    violation=float(max(0,np.max(lower-A@fit.x),np.max(A@fit.x-upper),-fit.x[width:].min()))
    valid=bool(fit.success and np.isfinite(fit.x).all() and violation<=config['solver_violation_tolerance'])
    audit=dict(solver='SciPy SLSQP',scipy_version=scipy.__version__,status=int(fit.status),
               message=str(fit.message),success=bool(fit.success),valid=valid,iterations=int(fit.nit),
               objective=float(fit.fun) if np.isfinite(fit.fun) else None,
               zero_update_objective=float(0.5*np.dot(diagonal*x0,x0)), regularization=float(penalty),
               max_violation=violation if np.isfinite(violation) else None,
               protected_indices=np.flatnonzero(protected).tolist(),
               slack=fit.x[width:].tolist() if np.isfinite(fit.x).all() else [],
               target_count=n, constraints=len(A),ftol=config['ftol'])
    return (torch.from_numpy(fit.x[:width].copy()) if valid else None),audit,protected,ceiling


def constrained_grid(state,H,labels,logits,row,gamma,config,alphas):
    direction,audit,protected,ceiling=qp(H,labels,logits,row,gamma,config)
    grid=[]
    for alpha in alphas:
        weight=None
        details=dict(alpha=alpha,direction='quadratic')
        if direction is not None:
            weight=state[WEIGHT].clone()
            weight[row]=(state[WEIGHT][row].double()+alpha*direction).to(weight)
            delta=(weight[row].double()-state[WEIGHT][row].double()).numpy()
            shift=H[protected].double().numpy()@delta
            max_error=float(max(0,np.max(shift-ceiling))) if protected.any() else 0.
            actual=F.linear(H,weight,state[BIAS]).argmax(1)
            wrong=int((actual[protected]!=labels[protected]).sum())
            details.update(serialized_protection_max_violation=max_error,protected_predictions_lost=wrong,
                constraints_valid=max_error<=config['serialized_violation_tolerance'] and wrong==0)
        else:
            details['constraints_valid']=False
        grid.append(Proposal(f'qp_{alpha:.2f}',weight,details))
    return grid,audit,direction
