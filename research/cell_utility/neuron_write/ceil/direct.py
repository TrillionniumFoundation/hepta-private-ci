"""Rounded binary32 output controls. The caller chooses the gate independently."""
import torch
from ..locality.project import project


def ceiling(x):
    if x.dtype!=torch.float32 or not bool((x.abs()<=2**22).all()):
        raise ValueError("finite float32 logits of magnitude at most 2^22 required")
    z = x+1.
    u = z-x
    error = (x-(z-u))+(1.-u)
    return torch.where(error>0,torch.nextafter(z,torch.full_like(z,torch.inf)),z)


def intervene(raw,chosen,targets,projected=False):
    rows = torch.where(chosen>=0)[0]
    if not len(rows):
        return raw
    cols = targets[chosen[rows]]
    out = raw.clone()
    if projected:
        for i,t in zip(rows.tolist(),cols.tolist(),strict=True):
            z,_ = project(raw[i].numpy(),t)
            out[i] = torch.from_numpy(z)
    old = out[rows,cols]
    out[rows,cols] = -torch.inf
    out[rows,cols] = torch.maximum(old,ceiling(out[rows].amax(1)))
    return out
