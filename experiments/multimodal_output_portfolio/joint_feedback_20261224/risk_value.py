"""Finite-horizon state-dependent CE, centered martingale solve and gradient checks."""
from math import exp, log, fsum
import numpy as np

from saved import PRICE, check

ARMS = ("neutral", "fixed", "budget")


def risk(mode, i):
    check(mode in ARMS and 0<=i<=8, "risk profile")
    return float(mode!="neutral") + ((8+PRICE[(i-1)//2])/40 if i and mode=="budget" else 0.)


def atoms(i):
    return [i, *range(8*i+1,8*i+9)]


def martingale(p,y,eta):
    p,y = np.asarray(p,dtype=float), np.asarray(y,dtype=float)
    check(p.shape==y.shape==(9,) and np.isfinite(y).all() and np.isfinite(p).all() and
          (p>0).all() and abs(p.sum()-1)<1e-12 and 0<=eta<=2,"full support")
    p = p/p.sum()
    # Eight centered indicators and the omitted last atom span all centered payoffs.
    m = np.eye(9)[:,:8] - p[:8]
    mean = p @ y
    sigma = (m.T*p)@m
    cross = m.T@(p*(y-mean))
    eigen = np.linalg.eigvalsh(sigma)
    condition = eigen[-1]/eigen[0]
    check(eigen[0]>1e-8 and condition<=1e6, "moment conditioning")
    z = np.linalg.solve(sigma,cross)
    dz = m@z
    f = -log(fsum(a*exp(-eta*v) for a,v in zip(p,dz)))/eta if eta else 0.
    u = -log(fsum(a*exp(-eta*v) for a,v in zip(p,y)))/eta if eta else mean
    check(abs(u-mean-f)<1e-11 and np.max(abs(y-mean-dz))<1e-11, "orthogonal residual")
    return float(u),dict(reconstruction=float(np.max(abs(y-mean-dz))),
                         drift=abs(float(u-mean-f)),condition=float(condition),
                         min_eigen=float(eigen[0]),max_exposure=float(abs(z).max()))


def evaluate(laws, rewards, mode):
    values = list(rewards)
    diag = []
    for i in reversed(range(9)):
        p = [laws[i][4]]+[v/2 for v in laws[i][:4] for _ in range(2)]
        u,d = martingale(p, [values[j] for j in atoms(i)], risk(mode,i))
        values[i] = u
        diag.append(d)
    return values[0], diag


def differentiable(torch, log_probs, reward, mode, peer=False):
    """Input order is [9,5] in E64 order. Root and child stops precede paired atoms."""
    logits = torch.stack(log_probs)
    p = torch.softmax(logits,dim=1)
    mass = torch.cat((p[:,4:], torch.repeat_interleave(p[:,:4]/2,2,dim=1)),dim=1)
    tail = torch.cat((reward[1:9,None],reward[9:].reshape(8,8)),1)
    if mode=="neutral":
        children = (tail*mass[1:]).sum(1)
        value = (torch.cat((reward[:1],children))*mass[0]).sum()
    else:
        eta = reward.new_tensor([risk(mode,i) for i in range(1,9)])
        children = -torch.logsumexp(torch.log(mass[1:])-eta[:,None]*tail,1)/eta
        value = -torch.logsumexp(torch.log(mass[0])-torch.cat((reward[:1],children)),0)
    if not peer:
        return value
    check(mode!="budget","no flat reduction")
    q = mass[0,1:,None]*mass[1:]
    w = torch.cat((mass[0,:1],q[:,0],q[:,1:].reshape(-1)))
    alt = (w*reward).sum() if mode=="neutral" else -torch.log((w*torch.exp(-reward)).sum())
    return value,alt
