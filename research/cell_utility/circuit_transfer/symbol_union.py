"""Combine symbolic Gram blocks without sharing local bucket numbers."""
import base64
from hashlib import sha256
from itertools import product

import numpy as np

import rolling as r
from rolling import f,e
from symbol_cell import OLD,parse,inflate,natural,check


def decode(raw):
    key,n,names,idx,targets,data = parse(raw)
    d = len(idx)
    m = d*(d+1)//2
    g = np.zeros((d,d),np.int64)
    up = np.triu_indices(d)
    g[up] = data[:m]
    g[up[::-1]] = g[up]
    h = np.array(data[m:],np.int64).reshape(d,len(targets))
    bias = idx.index(64)
    diag = g.diagonal()
    check(diag[bias]==n and np.all(diag>0) and (diag==g[bias]).all()
          and (h.sum(axis=1)==diag).all() and np.all(h[bias]>0),"marginals")
    check(np.all(g<=diag) and np.all(g>=diag[:,None]+diag-n)
          and np.all(h<=h[bias]) and np.all(h>=diag[:,None]+h[bias]-n),"bounds")
    last = [i for i,j in enumerate(idx) if 65<=j<129]
    check(g[np.ix_(last,last)].sum()==diag[last].sum() and diag[last].sum()<=n,"one previous")
    check(all(g[i,idx.index(idx[i]+64)]==diag[i] for i in last),"seen")
    labels = tuple(OLD[j] if j<14 else names[j-14] for j in targets)
    return key,n,names,idx,labels,g,h


def translate(j,names,table):
    if 65<=j<193:
        start = 65 if j<129 else 129
        return start+table[names[j-start]]
    return j


def combine(blocks):
    check(blocks and len({a[0][0] for a in blocks})==1,"stream")
    check(len({tuple(a[0][:3]) for a in blocks})==len(blocks),"source repeats")
    check(all(len({a[0][3] for a in blocks if a[0][1]==s})<=1 for s in range(4)),"enrollment")
    table = f.repair([k for x in blocks for k in x[2]])
    labels = OLD+tuple(sorted({k for x in blocks for k in x[4]}-set(OLD)))
    g = np.zeros((257,257),np.int64)
    h = np.zeros((257,len(labels)),np.int64)
    for _,_,names,idx,local,gram,rhs in blocks:
        xs = [translate(j,names,table) for j in idx]
        ys = [labels.index(a) for a in local]
        check(len(set(xs))==len(xs) and len(set(ys))==len(ys),"ambiguous")
        g[np.ix_(xs,xs)] += gram
        h[np.ix_(xs,ys)] += rhs
    check(g[64,64]==sum(a[1] for a in blocks)<=65536,"capacity")
    return g,h,table,labels


def publish(g,h):
    active = np.flatnonzero(g.diagonal())
    a = g[np.ix_(active,active)]
    a.flat[::len(a)+1] += 4
    b = h[active]
    q,residual = r.attempt(a,b,r.chol(a,b))
    check(q is not None,"certificate")
    full = np.zeros_like(h)
    full[active] = q
    return full,residual


class Ledger:
    """Trusted local coordinator. A generation number is not a permission proof."""

    def __init__(self,fold):
        check(natural(fold,6),"fold")
        self.fold = fold
        self.rows = {}
        self.enabled = [True]*4
        self.epoch = [0]*4

    def receive(self,wire):
        raw = inflate(wire)
        value = decode(raw)
        fold,slot,band,generation = value[0]
        check(self.fold==fold and self.enabled[slot] and self.epoch[slot]==generation,"inactive")
        k = slot,band
        stamp = sha256(raw).digest()
        if k in self.rows:
            check(self.rows[k][0]==stamp,"conflict")
            return False
        self.rows[k] = stamp,value
        return True

    def remove(self,slot):
        check(natural(slot,4) and self.enabled[slot],"active slot")
        self.enabled[slot] = False
        self.epoch[slot] += 1
        self.rows = {k:v for k,v in self.rows.items() if k[0]!=slot}

    def enroll(self,slot):
        check(natural(slot,4) and not self.enabled[slot] and self.epoch[slot]<65536,"fresh slot")
        self.enabled[slot] = True
        return self.epoch[slot]

    def select(self,mask,bands):
        check(natural(mask,16) and mask and type(bands) is int and bands in (1,4),"scope")
        slots = [s for s in range(4) if mask>>s&1]
        keys = list(product(slots,range(bands)))
        check(all(self.enabled[k] and (k,j) in self.rows for k,j in keys),"missing block")
        return combine([self.rows[k][1] for k in keys])


def collect(fold,replies,bands=4):
    ledger = Ledger(fold)
    messages = [(idx,base64.b64decode(blob,validate=True)) for r in replies for idx,*_,blob in r
                if idx[0]==fold and idx[2]<bands]
    check(type(bands) is int and bands in (1,4) and len(messages)==4*bands,"count")
    for idx,wire in reversed(messages):
        check(ledger.receive(wire) and not ledger.receive(wire),"delivery")
        check(ledger.rows[idx[1],idx[2]][1][0]==idx,"envelope")
    return ledger
