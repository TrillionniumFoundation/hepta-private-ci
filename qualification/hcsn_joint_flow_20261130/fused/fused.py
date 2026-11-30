"""First-order CPU autograd for the original full four-grid COCO WallPair."""
import ctypes
import hashlib
from pathlib import Path
import subprocess
import tempfile

import torch
from torch import nn
from torch.autograd.function import once_differentiable

HERE=Path(__file__).resolve().parent
TEMP=tempfile.TemporaryDirectory(prefix='hepta-wall-')
LIB=None

def load():
    global LIB
    if LIB is None:
        target=Path(TEMP.name)/'wall.so'
        subprocess.run(['c++','-std=c++17','-O3','-ffp-contract=off','-fPIC','-shared',
                        str(HERE/'wall.cpp'),'-o',str(target)],check=True)
        LIB=ctypes.CDLL(str(target))
        for name,nptr in [('fwd',12),('bwd',15)]:
            for typ in ('d','f'):
                fn=getattr(LIB,'wall_'+name+'_'+typ)
                fn.argtypes=[ctypes.c_int]*3+[ctypes.c_void_p]*nptr
                fn.restype=None
    return LIB

def execute(name,shape,args):
    scalar='d' if args[0].dtype==torch.float64 else 'f'
    if any(x.device.type!='cpu' or not x.is_contiguous() for x in args):
        raise ValueError('native operands must be contiguous CPU tensors')
    getattr(load(),'wall_'+name+'_'+scalar)(*shape,*[ctypes.c_void_p(x.data_ptr()) for x in args])

class Wall(torch.autograd.Function):
    @staticmethod
    def forward(ctx,x,mask,w,a,b,grid,reset,kernel,quotes):
        if x.ndim!=3 or x.dtype not in (torch.float32,torch.float64):
            raise ValueError('expected float32 or float64 [batch,time,width] input')
        n,t,d=x.shape
        if min(n,t,d)<=0 or max(n,t,d)>=2**23:
            raise ValueError('unsupported empty or oversized inputs')
        if mask.dtype!=torch.bool or mask.shape!=(n,t):
            raise ValueError('mask must be a matching Boolean tensor')
        operands=[w,a,b,grid,reset,kernel,quotes]
        for val,shape in zip(operands,[(d,d),(d,),(d,),(4,),(4,),(1024,4,4,5),(2,4,2)]):
            if val.shape!=shape or val.dtype!=x.dtype:
                raise ValueError('physical layer shape or dtype mismatch')
        if any(v.requires_grad for v in operands[3:]):
            raise ValueError('the contract tables and grid are fixed in this operator')
        x,mask,*operands=[v.contiguous() for v in [x,mask,*operands]]
        tape=x.new_empty((n,t+1,d,8));inputs=x.new_empty((n,t,d));out=x.new_empty((n,t,d))
        execute('fwd',(n,t,d),[x,mask,*operands,tape,inputs,out])
        ctx.save_for_backward(mask,*operands,tape,inputs)
        return out

    @staticmethod
    @once_differentiable
    def backward(ctx,bar):
        mask,w,a,b,grid,reset,kernel,quotes,tape,inputs=ctx.saved_tensors
        grads=[torch.empty_like(q) for q in (inputs,w,a,b)]
        execute('bwd',inputs.shape,[bar.contiguous(),mask,w,a,b,grid,reset,kernel,quotes,tape,inputs,*grads])
        return grads[0],None,*grads[1:],None,None,None,None

class FusedPopulation(nn.Module):
    def __init__(self,source):
        super().__init__()
        if source.mode!='full':
            raise ValueError('only the full dual-price model is supported')
        self.recurrence=source.recurrence
        self.gain_equity=source.gain_equity
        self.gain_put=source.gain_put
        for name in ['grid','reset','kernel','quotes']:
            self.register_buffer(name,getattr(source,name))

    def forward(self,seq,mask):
        return Wall.apply(seq,mask,self.recurrence.weight,self.gain_equity,self.gain_put,
                          self.grid,self.reset,self.kernel,self.quotes)

def install(model):
    for tower in [model.img,model.txt]:
        tower.first=FusedPopulation(tower.first)
        tower.second=FusedPopulation(tower.second)
    return model
