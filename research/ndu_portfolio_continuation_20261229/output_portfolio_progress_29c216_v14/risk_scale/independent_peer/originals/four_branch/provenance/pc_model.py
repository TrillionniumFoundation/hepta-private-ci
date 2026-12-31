"""The new residual state and selector. No asset loading or experiment at import.
The caller imports this module only inside the bounded producer process.
The original image encoder and both decoder affine layers remain frozen.
"""
import torch
from torch import nn

ETA = 1.0 / 8.0

def _observe(owner,label,x,w,y):
    if owner.observer is not None:owner.observer(label,x,w,y)
    return y

class ResidualState(nn.Module):
    def __init__(self):
        super().__init__()
        self.observer=None
        self.A = nn.Parameter(torch.empty(32,128,dtype=torch.float32))
        self.a = nn.Parameter(torch.zeros(32,dtype=torch.float32))
        self.B = nn.Parameter(torch.zeros(64,32,dtype=torch.float32))
        self.b = nn.Parameter(torch.zeros(64,dtype=torch.float32))
        generator=torch.Generator(device="cpu")
        generator.manual_seed(2955)
        with torch.no_grad():
            self.A.uniform_(-1.0/8.0,1.0/8.0,generator=generator)

    def forward(self,h,h0):
        if h.ndim!=2 or tuple(h.shape)!=tuple(h0.shape) or h.shape[1]!=64:
            raise ValueError("Two actual 64-dimensional states required")
        u=torch.cat((h,h0),dim=1)
        linear_a=_observe(self,"refiner.A",u,self.A,torch.nn.functional.linear(u,self.A,self.a))
        s=torch.tanh(linear_a)
        linear_b=_observe(self,"refiner.B",s,self.B,torch.nn.functional.linear(s,self.B,self.b))
        r=torch.tanh(linear_b)
        return h+ETA*r

class Selector(nn.Module):
    """Latent-only API: no images, targets, future states, or oracle values."""
    def __init__(self):
        super().__init__()
        self.observer=None
        self.weight=nn.Parameter(torch.zeros(2,130,dtype=torch.float32))
        self.bias=nn.Parameter(torch.zeros(2,dtype=torch.float32))

    @staticmethod
    def features(h0,h,t):
        if type(t) is not int or t not in (0,1) or tuple(h0.shape)!=tuple(h.shape) or h.ndim!=2 or h.shape[1]!=64:
            raise ValueError("Registered nonterminal state")
        time=torch.full((h.shape[0],1),t/2.0,dtype=torch.float32,device="cpu")
        remaining=torch.full((h.shape[0],1),(2-t)/2.0,dtype=torch.float32,device="cpu")
        return torch.cat((h0,h,time,remaining),dim=1)

    def forward(self,features):
        if features.ndim!=2 or features.shape[1]!=130:
            raise ValueError("Only registered 130 visible coordinates")
        return _observe(self,"selector",features,self.weight,torch.nn.functional.linear(features,self.weight,self.bias))

def frozen_hidden(image_model,images):
    """Exactly one complete 28-row encoding; no continuation re-encoding."""
    if images.ndim!=3 or tuple(images.shape[1:])!=(28,28):
        raise ValueError("The complete already available image is required")
    stem=image_model.stem(images,state=None,scan_mode="sequential")
    state=stem["state"]
    if len(state)!=2 or any(len(pair)!=2 for pair in state):
        raise ValueError("Two complete layer states")
    z0=torch.cat([part for pair in state for part in pair],dim=-1)
    h0=torch.tanh(image_model.decoder[0](2.0*z0-1.0))
    return z0,h0

def decode_hidden(image_model,h):
    """Reuse the original trained 64 -> 784 final affine map, without new head."""
    return torch.sigmoid(image_model.decoder[2](h)).reshape(h.shape[0],28,28)

def clipped_sgd_step(module):
    """Two separate F32 operations; saved checker validates their exact rounding.
    Coordinate clipping is registered here; it is not gradient-norm clipping.
    """
    before={};gradients={};deltas={};after={}
    with torch.no_grad():
        for name,p in module.named_parameters():
            if p.grad is None or not bool(torch.isfinite(p.grad).all()):
                raise ValueError("Every registered parameter needs a finite gradient")
            before[name]=p.detach().clone()
            gradients[name]=p.grad.detach().clone()
            clipped=p.grad.detach().clamp(-1.0,1.0)
            delta=clipped.mul(1.0/64.0)
            deltas[name]=delta.clone()
            p.sub_(delta)
            if not bool(torch.isfinite(p).all()):
                raise ValueError("Nonfinite updated parameter")
            after[name]=p.detach().clone()
    return before,gradients,deltas,after
