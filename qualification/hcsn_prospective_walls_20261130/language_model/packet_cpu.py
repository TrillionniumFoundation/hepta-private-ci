"""Exact six-mark CPU receiver, compiled in the local temporary directory."""
import ctypes
import functools
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import torch
from torch import nn
from torch.nn import functional as F
from lm import GAIN,LO,SPAN


@functools.lru_cache(maxsize=1)
def library():
    source=Path(__file__).with_suffix(".c")
    tag=hashlib.sha256(source.read_bytes()).hexdigest()[:16]
    folder=Path(tempfile.gettempdir())/"hcsn-physical-kernel";folder.mkdir(exist_ok=True)
    path=folder/f"packet-{tag}.so"
    if not path.exists():
        unique=folder/f"packet-{tag}-{os.getpid()}.so"
        subprocess.run(["cc","-std=c99","-O3","-march=native","-shared","-fPIC",str(source),"-o",str(unique)],check=True)
        unique.replace(path)
    lib=ctypes.CDLL(str(path))
    common=[ctypes.c_size_t]*3+[ctypes.c_float]
    for fun,number in ((lib.packet_forward,3),(lib.packet_reverse,4)):
        fun.argtypes=common+[ctypes.c_void_p]*number;fun.restype=None
    return lib


class PacketFunction(torch.autograd.Function):
    @staticmethod
    def forward(ctx,q,table):
        if q.ndim!=3 or table.shape!=(64,4) or q.dtype!=torch.float32 or table.dtype!=torch.float32:
            raise ValueError("Expected float32 [batch,time,banks] and [64,4] pricing table")
        if q.device.type!="cpu" or table.device.type!="cpu" or table.requires_grad:
            raise ValueError("Only CPU inputs and a fixed pricing table are supported")
        q=q.contiguous();table=table.contiguous()
        result=q.new_empty((*q.shape,4))
        library().packet_forward(*q.shape,-LO/SPAN,q.data_ptr(),table.data_ptr(),result.data_ptr())
        ctx.save_for_backward(q,table)
        return result

    @staticmethod
    @torch.autograd.function.once_differentiable
    def backward(ctx,dout):
        q,table=ctx.saved_tensors;dout=dout.contiguous()
        g=torch.zeros_like(q)
        library().packet_reverse(*q.shape,-LO/SPAN,q.data_ptr(),table.data_ptr(),dout.data_ptr(),g.data_ptr())
        return g,None


class AlternateReceiver(nn.Module):
    def __init__(self,original,table,nonfinancial):
        super().__init__()
        self.sender=original.sender;self.mix=original.mix
        self.register_buffer("quotes",table.contiguous())
        self.nonfinancial=nonfinancial
        weights=2.**torch.arange(-5.,1.)
        self.register_buffer("weights",weights/weights.norm())

    def forward(self,x):
        q=(torch.log1p(GAIN*self.sender(x).tanh())-LO)/SPAN
        if self.nonfinancial:
            z=2*q-1
            slots=F.pad(z.transpose(1,2),(5,0),value=2*(-LO/SPAN)-1).unfold(-1,6,1)
            means=(slots*self.weights).sum(-1)
            last=slots[...,-1]
            feature=torch.stack((last,means,last*slots[...,-2],last*slots[...,-2]*slots[...,-3]),-1).transpose(1,2)
        else:
            feature=PacketFunction.apply(q,self.quotes)
        return self.mix(feature.flatten(2))
