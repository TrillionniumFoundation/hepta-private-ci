"""Matched online readout learners for the identity hidden layer."""
from functools import lru_cache
from itertools import combinations_with_replacement
from struct import unpack_from
import numpy as np
from feedback_readout import S,Q,artifact
from feedback_experts import ORIGIN
from massive_panel import require


@lru_cache(maxsize=1)
def ball():
    rows=[(0,)*9]
    for k in range(1,4):
        for seq in combinations_with_replacement(range(18),k):
            val=[0]*9
            for t in seq:
                val[t//2]+=1 if t%2 else -1
            if sum(map(abs,val))==k:
                rows.append(tuple(val))
    require(len(rows)==len(set(rows))==1159,"integer ball")
    return np.array(rows,dtype=np.int64)


def packed(model,delta):
    require(model[:168]==ORIGIN[:168] and delta.shape==(9,4) and
            np.abs(delta).sum(0).max()<=3,"readout step")
    w=np.array(unpack_from("<36h",model,168)).reshape(9,4)+delta
    require(np.abs(w[:8]).sum(0).max()<=S and np.abs(w[8]).max()<=32767,"endpoint")
    return artifact(8,4,list(unpack_from("<72h",ORIGIN,24))+w.ravel().tolist())


def alternatives(kind,model,pred,targets):
    # The regression residual is in Q24. h has Q12 units and includes the bias.
    h=np.array([*pred["words"],S],dtype=np.int64)
    error=np.array(targets,dtype=np.int64)-pred["logits"]
    if kind=="full":
        candidates=ball()
        change=candidates@h
        index=np.abs(error[None,:]-change[:,None]).argmin(axis=0)
        delta=candidates[index].T
    elif kind=="bp":
        # Exact projected SGD on 1/2 sum (target/S - z/S)^2, lr = 1/9.
        # In weight-word coordinates a step is error*h/(9*S*S).
        # Take up to three unit increments with the largest positive
        # marginal reduction of squared distance to this unrounded point.
        grad=np.outer(h,error)
        denom=9*Q
        delta=np.zeros_like(grad)
        for _ in range(3):
            merit=2*np.abs(grad)-denom*(1+2*np.abs(delta))
            ids=merit.argmax(axis=0)
            for j,i in enumerate(ids):
                if merit[i,j]>0:
                    delta[i,j]+=np.sign(grad[i,j])
    else:
        raise ValueError("learner")
    model=packed(model,delta)
    improvement=(error**2-(error-h@delta)**2).tolist()
    return model,improvement


def choice(pred,answers):
    return answers[max(range(4),key=pred["logits"].__getitem__)]
