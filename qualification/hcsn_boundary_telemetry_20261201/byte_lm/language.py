"""Finite-maturity He–Xiong price drive, reset-compatible observable, and matched language controls."""
import ctypes
from pathlib import Path
import sys
import torch
from torch import nn
from torch.nn import functional as F
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'sensors'))
from models import interpolate, price_table

LIB = None
ARMS = ('native-phase','ordinary-phase','native-drive','lif','transformer')
CONTEXT, WIDTH = 32, 32


def load_fused(path):
    global LIB
    LIB=ctypes.CDLL(str(path))
    for name,n in [('cell_f32',3),('cell_f64',3),('vjp_f32',4),('vjp_f64',4)]:
        f=getattr(LIB,name)
        f.argtypes=[ctypes.c_void_p]*n+[ctypes.c_int]*4
        f.restype=None


class FusedCell(torch.autograd.Function):
    @staticmethod
    def forward(ctx,drive,mode):
        if drive.device.type!='cpu' or drive.dtype not in (torch.float32,torch.float64) or drive.ndim!=3:
            raise ValueError('Expected a CPU float32/float64 tensor with shape batch,time,width')
        x=drive.contiguous()
        output=torch.empty_like(x);mem=torch.empty_like(x)
        fn=LIB.cell_f32 if x.dtype==torch.float32 else LIB.cell_f64
        fn(x.data_ptr(),output.data_ptr(),mem.data_ptr(),*x.shape,mode)
        ctx.save_for_backward(x,mem)
        ctx.mode=mode
        return output

    @staticmethod
    def backward(ctx,adjoint):
        x,mem=ctx.saved_tensors
        g=adjoint.contiguous();out=torch.empty_like(x)
        fn=LIB.vjp_f32 if x.dtype==torch.float32 else LIB.vjp_f64
        fn(x.data_ptr(),mem.data_ptr(),g.data_ptr(),out.data_ptr(),*x.shape,ctx.mode)
        return out,None


class ByteModel(nn.Module):
    def __init__(self,arm):
        super().__init__()
        self.arm=arm
        self.emb=nn.Embedding(256,WIDTH)
        self.pos=nn.Parameter(torch.zeros(CONTEXT,WIDTH))
        self.pre=nn.LayerNorm(WIDTH)
        if arm=='transformer':
            self.qkv=nn.Linear(WIDTH,3*WIDTH)
            expansion=2*WIDTH
        else:
            self.project=nn.Linear(WIDTH,WIDTH)
            self.restore=nn.Parameter(torch.ones(WIDTH))
            self.panic=nn.Parameter(torch.ones(WIDTH))
            self.bias=nn.Parameter(torch.zeros(WIDTH))
            self.register_buffer('prices',price_table('generic' if arm in ('ordinary-phase','lif') else 'native'))
            expansion=3*WIDTH
        self.mix=nn.Linear(WIDTH,WIDTH)
        self.norm_ff=nn.LayerNorm(WIDTH)
        self.ff=nn.Sequential(nn.Linear(WIDTH,expansion),nn.GELU(),nn.Linear(expansion,WIDTH))
        self.final=nn.LayerNorm(WIDTH)
        self.out_bias=nn.Parameter(torch.zeros(256))
        nn.init.normal_(self.emb.weight,std=.06)
        nn.init.normal_(self.pos,std=.015)

    def drive(self,h):
        margin=.65*torch.sigmoid(self.project(h))
        equity,loss=interpolate(margin,self.prices).unbind(-1)
        return .15+1.7*torch.sigmoid(self.bias+F.softplus(self.panic)*loss-F.softplus(self.restore)*equity)

    def forward(self,idx):
        n,t=idx.shape
        h=self.emb(idx)+self.pos[:t]
        p=self.pre(h)
        if self.arm=='transformer':
            q,k,v=[x.view(n,t,4,WIDTH//4).transpose(1,2) for x in self.qkv(p).chunk(3,dim=-1)]
            temporal=F.scaled_dot_product_attention(q,k,v,is_causal=True).transpose(1,2).reshape(n,t,WIDTH)
        else:
            mode=2 if self.arm=='lif' else int(self.arm=='native-drive')
            temporal=FusedCell.apply(self.drive(p),mode)
        h=h+self.mix(temporal)
        h=h+self.ff(self.norm_ff(h))
        return F.linear(self.final(h),self.emb.weight,self.out_bias)
