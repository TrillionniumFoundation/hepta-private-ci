"""Margin-aware scalar search on a frozen direction. No query outcome is an input."""
import torch
from ..solve import need


def gap(logits,word):
    values,ids = logits.topk(2)
    other = torch.where(ids[:,0]==word,values[:,1],values[:,0])
    return logits[torch.arange(len(word)),word]-other


def amplitude(render,word):
    lo = torch.zeros(len(word))
    already = gap(render(lo),word)>=1.0001
    hi = torch.where(already,0.,8.)
    for _ in range(6):
        missing = gap(render(hi),word)<1.0001
        if not missing.any():
            break
        hi = torch.where(missing,2*hi,hi)
    feasible = gap(render(hi),word)>=1.0001
    for _ in range(12):
        mid = .5*(lo+hi)
        ok = gap(render(mid),word)>=1.0001
        hi = torch.where(ok,mid,hi)
        lo = torch.where(ok,lo,mid)
    hi = torch.where(feasible,hi,0.)
    need((hi<=512).all() and (hi>=0).all())
    need((gap(render(hi),word)[feasible]>=1.0001).all())
    return hi,feasible
