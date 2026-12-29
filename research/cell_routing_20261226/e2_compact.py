"""Lossless final-state sharing for the frozen, two-action E2 model."""
from typing import NamedTuple
import torch
from e2_cache import C,L2,PATHS,check


class Table(NamedTuple):
    x: torch.Tensor
    y: torch.Tensor
    routes: torch.Tensor
    logp: torch.Tensor
    fixed: torch.Tensor


@torch.no_grad()
def compact(old):
    # Each mode has the original value, its first update, and four possible
    # second updates. Updates in other modes cannot change a stored value.
    paths = len(PATHS)
    n = old.log_weights.numel()//paths
    check(paths==21 and n%4==0,"balanced E2 requests required")
    x = old.x.reshape(4,n,paths,-1)
    y = old.y.reshape(4,n,paths,-1)
    mask = old.hidden.reshape(4,n,paths)
    check(torch.equal(mask,mask[:,:,:1].expand_as(mask)),"path mask")
    keep = mask[:,:,0]==1.
    check(torch.equal(mask[:,:,0],keep.to(mask.dtype)) and
          torch.all(keep.sum(0)==3) and torch.all(keep.sum(1)==3*n//4),"hidden modes")
    size = n*3//4
    take = torch.full((4,n,paths),-1,dtype=torch.int64)
    xx,yy = [],[]
    for i in range(4):
        codes = [(),(i,)]+[(a,i) for a in range(4)]
        key = [codes.index(p) if p in codes else int(p[0]==i) for p in PATHS]
        reps = [PATHS.index(v) for v in codes]
        sub = x[i,keep[i]][:,reps]
        ans = y[i,keep[i]][:,reps]
        check(torch.equal(x[i,keep[i]],sub[:,key]),"inconsistent state equivalence")
        check(torch.equal(y[i,keep[i]],ans[:,key]),"inconsistent target equivalence")
        xx.append(sub.reshape(size*6,-1))
        yy.append(ans.reshape(size*6,-1))
        offset = (torch.arange(size,dtype=torch.int64)+i*size)*6
        take[i,keep[i]] = offset[:,None]+torch.tensor(key)[None,:]
    # Order by context, hidden mode, path. The joint path index is preserved.
    routes = take.transpose(0,1)[keep.T].reshape(n,3,paths).transpose(0,1).reshape(3,-1)
    check(routes.min()==0 and routes.max()==4*size*6-1,"missing state")
    return Table(torch.stack(xx),torch.stack(yy),routes,old.log_weights,C*old.steps)


def collect(tab,loss):
    return loss.reshape(-1)[tab.routes].sum(0)


def scatter(tab,weights):
    bins = tab.x.shape[0]*tab.x.shape[1]
    mass = torch.zeros(bins,dtype=weights.dtype)
    for route in tab.routes:
        mass.index_add_(0,route,weights)
    return mass.view(4,-1,1)


def scale(tab):
    return 2./(3*tab.y.shape[-1])


def components(tab,w):
    err = tab.x.bmm(w)-tab.y
    loss = collect(tab,err.square().sum(-1))*(scale(tab)/2)+tab.fixed
    return err,loss


def objective(tab,w):
    _,costs = components(tab,w)
    return (tab.logp+costs).logsumexp(0)+(L2/2)*w.square().sum()


def evaluate(tab,w,eta=1):
    err,loss = components(tab,w)
    if eta==1:
        a = tab.logp+loss
        p = a.softmax(0)
        risk = a.logsumexp(0)
    elif eta==0:
        p = tab.logp.exp()
        risk = p.dot(loss)
    else:
        raise ValueError("eta")
    g = scale(tab)*tab.x.transpose(1,2).bmm(err*scatter(tab,p))+L2*w
    return risk+(L2/2)*w.square().sum(),g,p,err


def system(tab,p):
    xt = tab.x.transpose(1,2)*scatter(tab,p).transpose(1,2)*scale(tab)
    b = xt.bmm(tab.x)
    b.diagonal(dim1=1,dim2=2).add_(L2)
    chol = torch.linalg.cholesky(b)
    return b,chol,xt


def normal(tab,p):
    _,chol,xt = system(tab,p)
    return torch.cholesky_solve(xt.bmm(tab.y),chol),chol


def hvp(tab,err,p,b,v):
    # Covariance of per-path gradients is across all hidden modes, not the
    # sum of four marginal covariances.
    dl = scale(tab)*collect(tab,(err*tab.x.bmm(v)).sum(-1))
    dp = p*(dl-p.dot(dl))
    return b.bmm(v)+scale(tab)*tab.x.transpose(1,2).bmm(err*scatter(tab,dp))
