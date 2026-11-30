"""Implicit BP for a contractive instantaneous population feedback step."""
import torch

class _Clearing(torch.autograd.Function):
    @staticmethod
    def forward(ctx, drive, W):
        if drive.ndim!=2 or W.ndim!=2 or W.shape!=(drive.shape[1],drive.shape[1]):
            raise ValueError('drive must be batch by population, and W a square population matrix')
        if drive.dtype!=W.dtype or drive.device!=W.device or drive.dtype not in (torch.float64,torch.float32):
            raise ValueError('use float32 or float64 on a common device')
        if not bool(torch.isfinite(drive).all() and torch.isfinite(W).all() and (W>=0).all()):
            raise ValueError('finite drives and finite nonnegative gains are required')
        contraction_bound=float(1.5*W.sum(1).max())
        if contraction_bound>=1:
            raise ValueError('the sufficient global contraction criterion is not satisfied')
        p=torch.zeros_like(drive)
        eps=torch.finfo(drive.dtype).eps
        for _ in range(12000):
            s=(drive+p@W.T-.2).clamp(0,1)
            following=s*s*(3-2*s)
            if bool(((following-p).abs()<=4*eps).all()):
                p=following
                break
            p=following
        else:
            raise ArithmeticError('fixed-point residual failed to converge at this precision')
        s=(drive+p@W.T-.2).clamp(0,1)
        ctx.save_for_backward(W,p,6*s*(1-s))
        return p

    @staticmethod
    def backward(ctx, upstream):
        W,p,h=ctx.saved_tensors
        jac=torch.eye(W.shape[0],device=W.device,dtype=W.dtype)-h[:,:,None]*W[None,:,:]
        adj=torch.linalg.solve(jac.transpose(-2,-1),upstream.unsqueeze(-1)).squeeze(-1)
        g=adj*h
        return g,g.T@p

def firing_fraction(drive,W):
    """Return first-order differentiable batch responses on the certified subcritical domain."""
    return _Clearing.apply(drive,W)
