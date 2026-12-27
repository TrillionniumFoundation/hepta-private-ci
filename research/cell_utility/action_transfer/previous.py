"""Reuse lexical increments at the previous customer block without reading later input."""
from functools import partial
import numpy as np
from .archive import need
from .stack import design,soft

MODES = ("previous","length","words","first")


def add_context(d,variant):
    need(variant in MODES and len(d["signal"])==4,"context")
    sizes = d["sizes"]
    start = sizes.cumsum()-sizes
    before = np.repeat(start,sizes) if variant=="first" else np.arange(sum(sizes))-1
    before[start] = start
    old = []
    for j,current in enumerate(d["signal"]):
        terms = current[before].copy()
        terms[start] = 7 if j==3 else 0
        old.append(terms)
    d["signal"] += tuple(old)
    d["transform"] = partial(extended,variant=variant)
    return d


def extended(w,signal,t,prev,last,gap,mode,variant):
    base = design(w,signal[:4],t,prev,last,gap,mode)
    a,b,h,length,u,v,p,prior_len = signal
    pieces = [base[:,:-1]]
    if variant!="words":
        pieces.append(np.eye(56)[length*8+prior_len])
    if variant!="length":
        # The first turn has no past customer features.
        old = .55*u+.25*v+.2*p
        now = .55*a+.25*b+.2*h
        logt = w[0][1][t,prev]
        mix = .5*(logt+w[1][last,gap])
        z = mix+now+.5*old
        recent = [soft(w[0][2][0,0]+old),soft(mix+old),soft(z),soft(z/2),
                  np.tanh((z-z[:,:1])*.25)]
        pieces.extend(q*(prior_len!=7)[:,None] for q in recent)
    return np.column_stack([*pieces,base[:,-1]])
