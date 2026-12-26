"""Three equivalent discrete readouts and one independently trained gradient model."""
import numpy as np
import torch

from ....data import require
from .. import fit
from ..context.explore import pack,evidence,unpack
from ..context.jobs import PARAMETERS,SCALAR

METHODS = ("E","D","P","M")
LAYOUTS = ("CC","AUU")


def schedule(block):
    """Balanced four-method sequence and its reversals."""
    require(0<=block<8,"block")
    row = tuple(METHODS[(i+block)%4] for i in (0,1,3,2))
    return row if block<4 else row[::-1]


def equivalent(method,x,labels):
    if method=="E":
        return pack(evidence(x,labels))
    keep = labels>=0
    features = 2.*fit.dictionary(x[keep])-1.
    targets = 2.*fit.BITS[labels[keep]]-1.
    if method=="D":
        matrix = targets.T @ features
    elif method=="P":
        # This is a differentiable dense layer. Compute gradients through the
        # forward pass, and update its zero-initialized parameters exactly once.
        weight = torch.zeros((9,18),dtype=torch.float64,requires_grad=True)
        residual = torch.nn.functional.linear(torch.from_numpy(features),weight)-torch.from_numpy(targets)
        loss = .5*residual.square().sum()
        loss.backward()
        with torch.no_grad():
            weight.add_(weight.grad,alpha=-1.)
        matrix = weight.detach().numpy()
    else:
        raise ValueError("equivalent methods")
    return pack(matrix==len(features))


def train(method,x,labels):
    if method!="M":
        return equivalent(method,x,labels)
    keep = labels>=0
    n = int(keep.sum())
    require(n>0,"registered first split has data on both endpoints")
    _,params = fit.neural(x[keep],fit.BITS[labels[keep]])
    weights = np.concatenate([p.ravel() for p in params]).astype(SCALAR)
    require(len(weights)==PARAMETERS,"neural parameter count")
    return equivalent("E",x,labels)+bytes([n])+weights.tobytes()


def size(method):
    return 21 if method!="M" else 22+PARAMETERS*SCALAR.itemsize


def combine(method,packets):
    left,right = packets
    require(len(left)==len(right)==size(method),"payload lengths")
    live = unpack(left[:21])&unpack(right[:21])
    if method!="M":
        return live,None
    n,m = left[21],right[21]
    a,b = np.frombuffer(left[22:],SCALAR),np.frombuffer(right[22:],SCALAR)
    return live,(n*a+m*b)/(n+m)
