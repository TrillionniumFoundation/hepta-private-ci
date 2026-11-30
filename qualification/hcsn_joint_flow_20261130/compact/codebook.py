"""Fixed signed addresses for the sealed 128-request bilateral cosine head."""
import itertools
import numpy as np
import torch
from torch import nn
from deploy import load_bilateral


def addresses(width):
    if width==128:
        return torch.eye(128)
    if width==8:
        rows=[bits for bits in itertools.product((0,1),repeat=8) if sum(bits)%2==0]
        array=(1-2*np.array(rows))/np.sqrt(8)
    elif width==16:
        bits=list(map(np.array,itertools.product((0,1),repeat=2)))
        zero=np.zeros((2,2),dtype=int)
        eye=np.eye(2,dtype=int);gen=np.array([[0,1],[1,1]])
        array=np.array([[
            (-1)**int((x@m@y+u@x+v@y+s)%2)/4 for x,y in itertools.product(bits,repeat=2)]
            for m in [zero,eye,gen,(eye+gen)%2] for u,v in itertools.product(bits,repeat=2) for s in [0,1]])
    else:raise ValueError('available address lengths are 8, 16 and 128')
    return torch.tensor(array,dtype=torch.float32)


class CodeProjection(nn.Module):
    def __init__(self,head,code):
        super().__init__()
        self.head=head
        self.register_buffer('code',code)
    def forward(self,z):
        value=self.head(z)
        unit,addr,pad=value.split((32,128,2),dim=-1)
        return torch.cat((unit,addr@self.code,pad),dim=-1)


def load_coded(seed=17,width=16):
    pair=load_bilateral(seed)
    code=addresses(width)
    pair.img.readout=CodeProjection(pair.img.readout,code)
    pair.txt.readout=CodeProjection(pair.txt.readout,code)
    return pair.eval()
