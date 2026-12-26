"""Predictive suffix merging with finite forward state and no source labels."""
from collections import defaultdict
from math import lgamma, log

import numpy as np

from ..source import ACTIONS, END, WORDS, check


LENGTH = 5
GENERATED = 64
SYMBOLS = GENERATED+END
POLICIES = ("pruned","unpruned","plain","root","last","pair","phase")
TREES = ("pruned","unpruned","plain")


def symbol(raw,kind):
    return raw if kind in ("pruned","unpruned") else raw//8


def training_rows(data,kind):
    for features,target in zip(data.inputs,data.paths,strict=True):
        h = tuple(symbol(i,kind) for i in features[-1])
        check(len(h)==LENGTH,"wrong starting point")
        for j,c in enumerate(WORDS[target]):
            yield h,j,int(c)
            if c==END:
                break
            h = h[1:]+((GENERATED if kind in TREES else 0)+int(c),)


def keys_for(kind):
    if kind=="last":
        return [(j,) for j in range(END)]
    if kind=="pair":
        return [(j,k) for j in range(END) for k in range(END)]
    if kind=="phase":
        return [(j,) for j in range(3)]
    check(kind=="root","unknown control")
    return [()]


def fixed_key(kind,history,phase):
    if kind=="phase":
        return (phase,)
    if kind=="root":
        return ()
    return history[-1:] if kind=="last" else history[-2:]


def counts(data,kind):
    check(kind in POLICIES,"unknown policy")
    table = defaultdict(lambda:np.zeros(ACTIONS,dtype=np.int64))
    if kind not in TREES:
        for k in keys_for(kind):
            table[k] = np.zeros(ACTIONS,dtype=np.int64)
    for history,j,y in training_rows(data,kind):
        if kind in TREES:
            for i in range(LENGTH+1):
                table[history[i:]][y] += 1
        else:
            table[fixed_key(kind,history,j)][y] += 1
    return dict(table)


def evidence(c):
    # Ordered outcome likelihood. No multinomial permutation factor.
    half = ACTIONS*.5
    return lgamma(half)-lgamma(int(c.sum())+half)+sum(lgamma(int(v)+.5)-lgamma(.5) for v in c)


def prune(table):
    children = defaultdict(list)
    for key in sorted(table):
        if key:
            children[key[1:]].append(key)
    expanded = set()
    def visit(key):
        leaf = evidence(table[key])
        if len(key)==LENGTH:
            return leaf
        check(children[key] and np.array_equal(sum(table[j] for j in children[key]),table[key]),
              "inconsistent child counts")
        split = sum(visit(j) for j in children[key])
        if split>leaf+1e-12:
            expanded.add(key)
            return split-log(2)
        return leaf-log(2)
    value = visit(())
    def retain(key):
        yield key
        if key in expanded:
            for j in children[key]:
                yield from retain(j)
    nodes = tuple(retain(()))
    return nodes,value,sum(s not in expanded for s in nodes)


def match(history,index):
    for i in range(len(history)+1):
        candidate = history[i:]
        if candidate in index:
            return index[candidate]
    raise ValueError("no empty state")


class Machine:
    def __init__(self,kind,selected):
        self.kind = kind
        self.index = {v:i for i,v in enumerate(selected)}
        self.transitions = None
        self.start = 0
        if kind in TREES:
            # Keep prefixes of retained suffixes, including synthetic prefix
            # states that have no emission row of their own.
            prefixes = sorted({s[:i] for s in selected for i in range(len(s)+1)})
            lookup = {v:i for i,v in enumerate(prefixes)}
            self.out = np.array([match(p,self.index) for p in prefixes])
            self.transitions = np.array([[match(p+(c,),lookup) for c in range(SYMBOLS)]
                                         for p in prefixes],dtype=np.int64)
            check(prefixes[0]==() and self.transitions.max()<len(prefixes),"bad prefix states")

    def route(self,observed):
        # Initial input and all 8 one-step and 64 two-step hypothetical
        # generated prefixes. No target sequence or simulator API.
        raw = tuple(symbol(i,self.kind) for i in observed)
        check(len(raw)==LENGTH,"incorrect generation point")
        if self.transitions is None:
            return np.array([self.index[fixed_key(self.kind,raw+s,len(s))] for s in BRANCH])
        state = self.start
        for c in raw:
            state = self.transitions[state,c]
        first = self.transitions[state,GENERATED:]
        second = self.transitions[first,GENERATED:].reshape(-1)
        labels = self.out[np.r_[state,first,second]]
        direct = [match(raw+tuple(GENERATED+i for i in s),self.index) for s in BRANCH]
        check(np.array_equal(direct,labels),"finite state disagreement")
        return labels


BRANCH = [()]+[(i,) for i in range(END)]+[(i,j) for i in range(END) for j in range(END)]


def fit(data,kind,native):
    table = counts(data,kind)
    selected = tuple(sorted(table))
    proof = {}
    if kind in ("pruned","plain"):
        selected,value,leaves = prune(table)
        proof.update(log_evidence=value,leaves=leaves)
    machine = Machine(kind,selected)
    rows = np.stack([table[k] for k in selected])
    p = (rows+.5)/(rows.sum(axis=1,keepdims=True)+ACTIONS*.5)
    combined = np.vstack([native.score(p[i:i+64]) for i in range(0,len(p),64)])
    separate = np.vstack([native.score(t[None,:]) for t in p])
    check(np.array_equal(combined,separate),"native heads differ")
    parameters = (len(p)+(len(p)+63)//64)*(ACTIONS+2)
    transitions = machine.transitions
    proof.update(trials=len(data.paths),training_rows=int(table[()].sum()) if kind in TREES else
                 int(rows.sum()),nodes=len(table),rows=len(selected),
                 emission_params=parameters,separate_params=2*len(p)*(ACTIONS+2),
                 forward_states=0 if transitions is None else len(transitions),
                 arc_count=0 if transitions is None else transitions.size)
    return machine,combined,proof
