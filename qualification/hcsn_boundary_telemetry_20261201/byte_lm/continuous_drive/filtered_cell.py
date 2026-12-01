"""Autograd bridge and native-price byte model with continuous actual drive."""
import ctypes
from pathlib import Path
import sys
import torch
from torch.nn import functional as F
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from language import ByteModel

LIB=None
EVENTS=0
MIN_RATE=float('inf')


def load(path):
    global LIB
    LIB=ctypes.CDLL(str(path))
    for name,nptr in [('filtered32',4),('filtered64',4),('reverse32',3),('reverse64',3)]:
        fn=getattr(LIB,name);fn.argtypes=[ctypes.c_void_p]*nptr+[ctypes.c_int]*3;fn.restype=None


def reset_stats():
    global EVENTS,MIN_RATE
    EVENTS=0;MIN_RATE=float('inf')


class Cell(torch.autograd.Function):
    @staticmethod
    def forward(ctx,target):
        global EVENTS,MIN_RATE
        if target.device.type!='cpu' or target.ndim!=3 or target.dtype not in (torch.float32,torch.float64):
            raise ValueError('Expected CPU float tensor, shape batch/time/width')
        x=target.contiguous();y=torch.empty_like(x);j=x.new_empty((*x.shape,4))
        stats=(ctypes.c_double*2)()
        fn=LIB.filtered32 if x.dtype==torch.float32 else LIB.filtered64
        fn(x.data_ptr(),y.data_ptr(),j.data_ptr(),ctypes.addressof(stats),*x.shape)
        if stats[0]<0:raise ArithmeticError(f'Nontransverse encounter: {stats[1]}')
        EVENTS+=int(stats[0]);MIN_RATE=min(MIN_RATE,stats[1])
        ctx.save_for_backward(j)
        return y

    @staticmethod
    def backward(ctx,cot):
        j,=ctx.saved_tensors;c=cot.contiguous();out=torch.empty_like(c)
        fn=LIB.reverse32 if c.dtype==torch.float32 else LIB.reverse64
        fn(j.data_ptr(),c.data_ptr(),out.data_ptr(),*c.shape)
        return out


class FilteredModel(ByteModel):
    def __init__(self):
        super().__init__('native-phase')

    def forward(self,idx):
        h=self.emb(idx)+self.pos[:idx.shape[1]]
        temporal=Cell.apply(self.drive(self.pre(h)))
        h=h+self.mix(temporal)
        h=h+self.ff(self.norm_ff(h))
        return F.linear(self.final(h),self.emb.weight,self.out_bias)
