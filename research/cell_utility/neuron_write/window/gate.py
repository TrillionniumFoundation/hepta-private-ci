"""Prototype membership and a stateless, causal, cross-layer output edit."""
from dataclasses import dataclass
from hashlib import sha256
import torch
from ..solve import final,index,need

METHODS = ("prototype","adam","literal","all_tokens","narrow","wide","late","last","contrast","original")


def norm(x):
    x = x.double()
    z = x-x.mean(-1,keepdim=True)
    return z/(z.square().mean(-1,keepdim=True)+1.e-5).sqrt()


def windows(x,width):
    """Right aligned. Mask unavailable prefix rows outside this routine."""
    need(x.ndim==3 and width>=1)
    pad = x.new_zeros((len(x),width-1,x.size(2)))
    return torch.cat([pad,x],1).unfold(1,width,1).transpose(2,3)


def distance(x,refs):
    # Maximum over positions, minimum over reference contexts.
    dist = None
    for point in refs:
        values = (x-point).square().sum(-1).amax(-1)
        dist = values if dist is None else torch.minimum(values,dist)
    return dist.sqrt()


def exclusive(x):
    return x & (x.sum(-1,keepdim=True)==1)


def tail(layer,mask,width):
    z = windows(layer,width)
    ii = torch.arange(len(mask))
    return z[ii,mask.sum(1)-1]


@dataclass
class Gate:
    layer: int
    keys: list
    radii: torch.Tensor
    literal: bool = False

    def identity(self):
        arrays = [*self.keys,self.radii]
        seen = sha256(str([self.layer,self.literal]).encode())
        size = 0
        for t in arrays:
            raw = t.contiguous().numpy().tobytes()
            seen.update(str((tuple(t.shape),t.dtype)).encode()+raw)
            size += len(raw)
        return dict(sha256=seen.hexdigest(),bytes=size,radii=self.radii.tolist(),
                    widths=[k.shape[1] for k in self.keys])

    def accept(self,x,mask,at_end=False):
        need(x.shape[:2]==mask.shape)
        out = []
        pos = mask.sum(-1) if at_end else mask.cumsum(-1)
        for key,r in zip(self.keys,self.radii,strict=True):
            width = key.size(1)
            frames = tail(x,mask,width) if at_end else windows(x,width)
            if self.literal:
                hit = torch.stack([(frames==ref).all(-1).all(-1) for ref in key]).any(0)
            else:
                hit = distance(frames,key)<r
            valid = pos>=width
            out.append(hit & valid)
        return exclusive(torch.stack(out,-1))


def build(rows,widths,method):
    if method in ("literal","all_tokens"):
        keys = [tail(rows[0][0],rows[0][1],w)[4*i:4*i+(1 if method=="literal" else 4)].clone() for i,w in enumerate(widths)]
        return Gate(-1,keys,torch.zeros(6),True)
    layer = 5 if method=="late" else 1
    frac = dict(narrow=1/3,wide=2/3).get(method,.5)
    keys,radii = [],[]
    for i,n in enumerate(widths):
        w = 1 if method=="last" else n
        points = torch.cat([tail(x,m,w) for x,m in rows])
        valid = torch.cat([m.sum(1)>=w for _,m in rows])
        need(valid[4*i:4*i+4].all())
        key = points[4*i:4*i+4].clone()
        valid[4*i:4*i+4] = False
        gap = distance(points[valid],key).min()
        need(gap>0 and torch.isfinite(gap))
        keys.append(key)
        radii.append(gap*frac)
    return Gate(layer,keys,torch.stack(radii))


@torch.no_grad()
def gather(net,batches,method):
    out = []
    for data in batches:
        mask = data["attention_mask"]
        if method in ("literal","all_tokens"):
            x = data["input_ids"].unsqueeze(-1)
        else:
            k = 5 if method=="late" else 1
            x = norm(net(**data,output_hidden_states=True).hidden_states[k])
        out.append((x,mask))
    return out


def update(net,panel,active,columns):
    return final(net,panel.base+(8.*active.float())@columns)


@torch.no_grad()
def inference(net,data,gate,columns):
    """Compute all token gates from past and present hidden states in a single forward."""
    mask = data["attention_mask"]
    carry = []
    def capture(module,args):
        x = norm(args[0])
        carry.append(gate.accept(x,mask))
    def apply(module,args,value):
        need(len(carry)==1)
        return value+(8.*carry[0].float())@columns
    model = net.gpt_neox
    handles = []
    try:
        if gate.literal:
            carry.append(gate.accept(data["input_ids"].unsqueeze(-1),mask))
        else:
            handles.append(model.layers[gate.layer].register_forward_pre_hook(capture))
        handles.append(model.layers[5].mlp.register_forward_hook(apply))
        logits = net(**data,use_cache=False).logits[index(data)]
        need(torch.isfinite(logits).all())
        return logits,carry[0][index(data)]
    finally:
        for h in handles:
            h.remove()
