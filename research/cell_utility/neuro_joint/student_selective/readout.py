"""Discrete readouts learned only from observable state and training labels."""
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

from prefix import Q
from student.retail import LABELS
from ..amplitude.signals import MAIN as ADAPTIVE, check, earlier
from ..student_memory import policy as p

BASE=(p.MAIN,"bits","ema_cross")
MAIN="memory_table"
TABLES=(MAIN,"first_table")
MODES=(*BASE,"scale8","positive",*TABLES)
WIDTH=len(LABELS)


def represent(paths,name,graph,binary=None):
    """Use a pinned native implementation when requested or its integer reference."""
    kind="first" if name=="first_table" else p.vector(name) if name in BASE else "hepta"
    if kind!="hepta" or binary is not None:
        return p.represent(paths,kind,graph,binary)
    seq=[dict(features=h) for h in paths]
    values,_=earlier.recurrence(seq,graph,ADAPTIVE)
    ends=np.cumsum(list(map(len,paths)))-1
    return np.array([h[-1] for h in paths],dtype=float),values[ends]/Q


def design(pair,name):
    x,h=pair
    if name in TABLES:
        return np.column_stack((x[:,5:9],h>0)).astype(np.int64)
    if name=="scale8":
        h=h*8
    if name=="positive":
        h=h.copy()
        h[:,9:13]=h[:,9:13]>0
    return p.features((x,h),name if name in BASE else p.MAIN)


def classes(z,cols):
    """Encode one known order status and selected binary coordinates."""
    check(z.shape[1]==68 and np.all((z==0)|(z==1)) and np.all(z[:,:4].sum(axis=1)==1))
    code=z[:,:4].argmax(axis=1)
    for k in cols:
        code=2*code+z[:,4+k]
    return code


def fit_table(z,y):
    """Enumerate every subset of size at most four, with exact row weights."""
    z,idx=np.unique(z,axis=0,return_inverse=True)
    counts=np.zeros((len(z),WIDTH),np.int64)
    np.add.at(counts,(idx,y),1)
    varying=np.flatnonzero(np.ptp(z[:,4:],axis=0)).tolist()
    winner=-1
    tested=[]
    for k in range(min(4,len(varying))+1):
        tested.append(0)
        for cols in combinations(varying,k):
            trial=np.zeros((4<<k,WIDTH),np.int64)
            np.add.at(trial,classes(z,cols),counts)
            tested[-1]+=1
            score=int(trial.max(axis=1).sum())
            if score>winner:
                winner=score
                best=cols,trial
    cols,table=best
    profile=dict(selected=list(cols),max_correct=winner,varying=len(varying),
                 tested=tested,rows=len(table),occupied=int((table.sum(axis=1)>0).sum()),
                 count_bytes=table.nbytes)
    return (cols,table),profile


def grouped(z,cols):
    return np.eye(4<<len(cols))[classes(z,cols)]


def decision(scores):
    top=scores.max(axis=1,keepdims=True)
    return np.where((scores==top).sum(axis=1)==1,scores.argmax(axis=1),-1)


def final(z,name,model):
    if name in TABLES:
        cols,counts=model
        rows=counts[classes(z,cols)]
        return decision(rows/(rows.sum(axis=1,keepdims=True)+4))
    return decision(z@model)


def linear_audit(z,y,training_z):
    """Diagnosis only. Return no fitted coefficients."""
    x,inv=np.unique(z,axis=0,return_inverse=True)
    support={tuple(row) for row in training_z}
    overlap=np.asarray([tuple(row) in support for row in x])
    counts=np.zeros((len(x),WIDTH),np.int64)
    np.add.at(counts,(inv,y),1)
    conflict=int(((counts>0).sum(axis=1)>1).sum())
    info=dict(unique=len(x),rows=len(z),width=x.shape[1],rank=int(np.linalg.matrix_rank(x)),
              covered_states=int(overlap.sum()),covered_rows=int(overlap[inv].sum()),
              conflicting_states=conflict,max_correct=int(counts.max(axis=1).sum()))
    if conflict:
        # Two distinct classes cannot each exceed the other by a positive margin.
        return dict(info,margin="conflict",min_gap=None)
    labels=counts.argmax(axis=1)
    a,b=np.nonzero(labels[:,None]!=np.arange(WIDTH))
    # One row per correct/alternative pair. Require x (w_true - w_alt) >= 1.
    coeff=np.eye(WIDTH)[b]-np.eye(WIDTH)[labels[a]]
    mat=(x[a,:,None]*coeff[:,None,:]).reshape(len(a),-1)
    result=linprog(np.zeros(mat.shape[1]),A_ub=csr_matrix(mat),b_ub=-np.ones(len(a)),
                   bounds=(None,None),method="highs")
    if not result.success:
        return dict(info,margin="unverified",min_gap=None)
    pred=x@result.x.reshape(x.shape[1],WIDTH)
    gap=float((pred[a,labels[a]]-pred[a,b]).min())
    return dict(info,margin="witness" if gap>=1-1e-7 else "unverified",min_gap=gap)


@dataclass
class Student:
    name:str
    early:np.ndarray
    model:object
    graph:list
    guarded:bool
    binary:object=None

    def next(self,histories,stage):
        check(0<=stage<=2 and all(len(h)==1+stage for h in histories))
        paths,index=p.unique(histories)
        name=self.name if stage==2 or self.name in BASE else p.MAIN
        pair=represent(paths,name,self.graph,self.binary)
        if stage==2:
            actions=final(design(pair,name),name,self.model)
            if self.guarded:
                actions[[sum(h[0][9:13])!=1 for h in paths]]=-1
        else:
            actions=decision(design(pair,name)@self.early[stage])
        return actions[index].tolist(),len(paths)
