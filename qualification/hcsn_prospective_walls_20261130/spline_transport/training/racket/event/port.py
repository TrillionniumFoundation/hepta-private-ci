"""Six-image A2 event integrated at both layers of the existing physical network."""
import ctypes
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile
from types import MethodType
import numpy as np
import torch
from torch.nn import functional as F

@lru_cache(maxsize=1)
def native():
    directory=tempfile.TemporaryDirectory();so=Path(directory.name)/'images.so'
    subprocess.run(['cc','-O3','-std=c99','-shared','-fPIC',str(Path(__file__).with_name('images.c')),'-lm','-o',str(so)],check=True)
    lib=ctypes.CDLL(str(so));fn=lib.first_hit_four
    arr=np.ctypeslib.ndpointer(np.float64,flags='C_CONTIGUOUS')
    fn.argtypes=[ctypes.c_int,ctypes.c_int,arr,arr,arr,arr];fn.restype=ctypes.c_int
    return directory,lib,fn

def compute(a,b,correlated):
    if a.shape!=b.shape or a.shape[-1]!=2:raise ValueError('Expected matching pairs')
    a=np.ascontiguousarray(a,dtype=np.float64);b=np.ascontiguousarray(b,dtype=np.float64)
    value=np.empty(a.shape[:-1]);g=np.empty((*a.shape[:-1],4))
    rc=native()[2](value.size,int(correlated),a,b,value,g)
    if rc:raise ValueError(f'Outside validated image kernel contract, status {rc}')
    return value,g

class FourHit(torch.autograd.Function):
    @staticmethod
    def forward(ctx,a,b,correlated):
        if a.dtype!=torch.float64 or b.dtype!=torch.float64 or a.device.type!='cpu' or b.device.type!='cpu':
            raise ValueError('Reference event port requires float64 CPU')
        value,g=compute(a.detach().numpy(),b.detach().numpy(),correlated)
        ctx.save_for_backward(torch.from_numpy(g))
        return torch.from_numpy(value)
    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx,up):
        g=ctx.saved_tensors[0]*up.unsqueeze(-1)
        return g[...,:2],g[...,2:],None

def event_step(self,frame,state):
    from hepta_spiking.network import PopulationState
    if frame.ndim!=2 or frame.shape!=(state.refractory.shape[0],self.input_size):
        raise ValueError('A step expects [batch,input_size] matching the carried state')
    drive=self.input_projection(frame)+self.recurrent(state.log_boundary)+self.flow_feedback*state.refractory
    live=state.active.sum(-1)
    center=(state.active*self.grid).sum(-1)/live.clamp_min(torch.finfo(live.dtype).tiny)
    center=torch.where(live>0,center,self.reset_margin)
    if self.event_kind!='off':
        a=(.25+1.5*center/(.30+center)).reshape(len(frame),-1,2)
        b=(.75*torch.tanh(drive)).reshape_as(a)
        q=FourHit.apply(a,b,self.event_kind=='a2')
        term=.5*(q-self.event_reference)
        drive=drive+term.repeat_interleave(2,dim=-1)
        if self.collect is not None:self.collect(q,term,a,b)
    signal=torch.tanh(drive)
    mark=torch.log1p(self.log_wall_gain*signal)
    gain=F.softplus(self.force_logits)
    restoring=gain[:,0]*torch.tanh(state.equity.clamp_min(0)/20)*(self.reset_margin-center)
    inward=gain[:,1]*torch.tanh(state.credit_loss.clamp_min(0)/20)
    relative=self.base_drift-.7*signal+restoring-inward+(state.log_boundary-mark)/self.dt
    active,fired=self._transport(state.active,relative)
    active=active+state.refractory.unsqueeze(-1)*self.reset_weights
    fraction=((signal+1)/2).unsqueeze(-1)
    equity=(active*torch.lerp(self.equity_quotes[0],self.equity_quotes[1],fraction)).sum(-1)
    loss=(active*torch.lerp(self.loss_quotes[0],self.loss_quotes[1],fraction)).sum(-1)
    return PopulationState(active,fired,mark,equity,loss)

def set_kind(net,kind):
    if kind not in ('off','independent','a2'):raise ValueError('Unknown event law')
    reference=None if kind=='off' else float(compute(np.ones((1,2)),np.zeros((1,2)),kind=='a2')[0][0])
    for cell in net.cells:
        cell.step=MethodType(event_step,cell)
        cell.event_kind=kind;cell.event_reference=reference;cell.collect=None
    return net
