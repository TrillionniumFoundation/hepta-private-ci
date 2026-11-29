"""CPU first-order autograd for batched finite-volume HCSN transport."""
import ctypes
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import torch
from torch import nn
from torch.autograd.function import once_differentiable
from torch.nn import functional as F

from torch_fv import FiniteVolumeCell, FiniteVolumeHeptaNetwork


@lru_cache(maxsize=1)
def native():
    directory=tempfile.TemporaryDirectory()
    out=Path(directory.name)/'hcsn_action.so'
    source=Path(__file__).with_name('batched_action.c')
    subprocess.run(['cc','-O3','-std=c99','-fPIC','-shared',str(source),'-lm','-o',str(out)],check=True)
    lib=ctypes.CDLL(str(out))
    f=lib.hcsn_batch_action
    arr=np.ctypeslib.ndpointer(np.float64,flags='C_CONTIGUOUS')
    f.argtypes=[ctypes.c_int,ctypes.c_int,arr,arr,ctypes.c_double,ctypes.c_double,ctypes.c_int,arr,arr,arr]
    f.restype=ctypes.c_int
    return directory,lib,f


def apply_native(state,drift,grid,sigma,dt,reverse):
    if not (state.device.type==drift.device.type==grid.device.type=='cpu'):
        raise ValueError('This research kernel supports CPU tensors')
    def array(t):
        return t.detach().to(torch.float64).contiguous().numpy()
    x,mu,coords=(array(t) for t in (state,drift,grid))
    if coords.ndim!=1 or x.shape[:-1]!=mu.shape or x.shape[-1]!=len(coords)+1:
        raise ValueError('Inconsistent batched generator inputs')
    out,der=np.empty_like(x),np.empty_like(x)
    code=native()[2](int(mu.size),len(coords),coords,mu,sigma,dt,int(reverse),x,out,der)
    if code:
        raise ValueError(f'Native HCSN transport rejected status {code}')
    return torch.from_numpy(out),torch.from_numpy(der)


class BandedAction(torch.autograd.Function):
    @staticmethod
    def forward(ctx,state,drift,grid,sigma,dt):
        out,der=apply_native(state,drift,grid,sigma,dt,False)
        ctx.save_for_backward(drift,grid,der)
        ctx.sigma=sigma
        ctx.dt=dt
        ctx.input_dtype=state.dtype
        return out.to(state.dtype)

    @staticmethod
    @once_differentiable
    def backward(ctx,cotangent):
        drift,grid,der=ctx.saved_tensors
        adj,_=apply_native(cotangent,drift,grid,ctx.sigma,ctx.dt,True)
        grad=(cotangent.to(torch.float64)*der).sum(dim=-1)
        return adj.to(ctx.input_dtype),grad.to(drift.dtype),None,None,None


class BandedFVCell(FiniteVolumeCell):
    def _transport(self,active,drift):
        full=BandedAction.apply(F.pad(active,(1,0)),drift,self.grid,self.sigma,self.dt)
        return full[...,1:],full[...,0]


class BandedFVNetwork(FiniteVolumeHeptaNetwork):
    def __init__(self,input_size,width,outputs,*,layers=2,**cell_kwargs):
        nn.Module.__init__(self)
        if layers<1 or outputs<1:
            raise ValueError('Require at least one hidden layer and one output')
        self.cells=nn.ModuleList(BandedFVCell(input_size if i==0 else width,width,**cell_kwargs)
                                 for i in range(layers))
        self.head=nn.Linear(4*width,outputs,dtype=self.cells[0].grid.dtype)
