"""Second-order-capable triangular renewal VJP.

Separate profile from the upstream once_differentiable implementation.
Only saved original inputs and returned outputs are used in the pullback.
"""
import torch
from .scan import KEYS,apply_prefixes

class RenewalSecondOrder(torch.autograd.Function):
    @staticmethod
    def forward(ctx,db,g,rb,da,ra,b0,a0):
        b,a=apply_prefixes((db,g,rb,da,ra),b0,a0)
        ctx.save_for_backward(db,g,da,b,a,b0,a0)
        ctx.set_materialize_grads(False)
        return b,a

    @staticmethod
    def backward(ctx,direct_b,direct_a):
        db,g,da,b,a,b0,a0=ctx.saved_tensors
        direct_b=torch.zeros_like(b) if direct_b is None else direct_b
        direct_a=torch.zeros_like(a) if direct_a is None else direct_a
        zero=torch.zeros_like(db[:,:1])
        shifted=tuple(torch.cat((v[:,1:],zero),dim=1).flip(1) for v in (da,g,db))
        maps=(shifted[0],shifted[1],direct_a.flip(1),shifted[2],direct_b.flip(1))
        adj_a,adj_b=apply_prefixes(maps,torch.zeros_like(a0),torch.zeros_like(b0))
        adj_b,adj_a=adj_b.flip(1),adj_a.flip(1)
        previous_b=torch.cat((b0[:,None],b[:,:-1]),dim=1)
        previous_a=torch.cat((a0[:,None],a[:,:-1]),dim=1)
        return (adj_b*previous_b,adj_b*previous_a,adj_b,
                adj_a*previous_a,adj_a,db[:,0]*adj_b[:,0],
                g[:,0]*adj_b[:,0]+da[:,0]*adj_a[:,0])

def renewal_scan(coefficients,initial):
    maps=tuple(coefficients[k] for k in KEYS);b0,a0=initial;first=maps[0]
    if first.ndim!=3 or min(first.shape)<1:
        raise ValueError("nonempty [batch,time,width] required")
    if first.dtype not in (torch.float32,torch.float64):
        raise ValueError("F32 or F64 state required")
    if any(v.dtype!=first.dtype or v.device!=first.device for v in maps+(b0,a0)):
        raise ValueError("one dtype and device required")
    if any(v.shape!=first.shape for v in maps):
        raise ValueError("coefficient shapes differ")
    if b0.shape!=first[:,0].shape or a0.shape!=b0.shape:
        raise ValueError("initial state dimensions differ")
    return RenewalSecondOrder.apply(*maps,b0,a0)
