"""Native one-hot Q24 categorical scores and exact products for decoding."""
from collections import Counter
from dataclasses import dataclass

import numpy as np

from moments import native
from prefix import Q, root
from .source import ACTIONS, END, INDEX, WORDS, check


def quantize(p):
    check(p.ndim==2 and (p>0).all() and np.allclose(p.sum(1),1,atol=1e-12,rtol=0),
          "not a smoothed categorical table")
    scaled = p*Q
    lower = np.floor(scaled).astype(np.int64)
    residue = Q-lower.sum(axis=1)
    order = np.argsort(-(scaled-lower),axis=1,kind="stable")
    for i,missing in enumerate(residue):
        check(0<=missing<=len(order[i]),"quantization residue")
        lower[i,order[i,:missing]] += 1
    check((lower.sum(axis=1)==Q).all() and (lower>0).all(),"precision loss")
    return lower


class Native:
    def __init__(self,binary):
        self.binary = binary
        self.rows = {}
        self.digests = []

    def score(self,p):
        integers = quantize(p)
        if self.binary is None:
            return integers
        streams = [self.block(integers[:,i:i+16]) for i in range(0,p.shape[1],16)]
        return np.column_stack(streams)

    def block(self,q):
        width,classes = q.shape
        check(1<=width<=64 and 2<=classes<=16,"unsupported head")
        key = width,classes,q.tobytes()
        if key not in self.rows:
            weights = np.column_stack((q.T,np.zeros(classes,dtype=np.int64)))
            packet = dict(encoder=root(["mini-one-hot",width]),rows=weights.tolist(),
                          features=(np.eye(width,dtype=np.int64)*Q).tolist())
            r = native(self.binary,packet)
            actual = np.array(r["logits"],dtype=np.int64)
            check(np.array_equal(q,actual),"Q24 drift")
            self.rows[key] = actual
            self.digests.append(r["head"])
        return self.rows[key]

    def audit(self):
        shapes = Counter(f"{k[0]}x{k[1]}" for k in self.rows)
        return dict(heads=len(self.rows),logits=sum(k[0]*k[1] for k in self.rows),
                    shapes=dict(shapes),digest=root(sorted(self.digests)))


@dataclass(frozen=True)
class Prediction:
    joint: np.ndarray | None
    best: np.ndarray | None
    marginal: np.ndarray
    terminal: np.ndarray

    def permute(self,order):
        return Prediction(self.joint[order],self.best[order],self.marginal[order],self.terminal[order])


def categorical(q):
    check(q.shape==(64,ACTIONS),"terminal shape")
    return Prediction(None,None,q.astype(float)/q.sum(axis=1).astype(float)[:,None],np.argmax(q,axis=1))


def decode(masses):
    # Multiplication can exceed 64-bit range. Choose the exact integer argmax
    # before rendering floating-point probabilities for Brier scores.
    raw = masses.astype(object)
    check(raw.shape==(64,len(WORDS)) and (raw>=0).all(),"joint mass shape")
    marginal = np.stack([raw[:,WORDS[:,2]==y].sum(axis=1) for y in range(ACTIONS)],axis=1)
    q = categorical(marginal)
    total = raw.sum(axis=1).astype(float)
    check((total>0).all(),"empty joint law")
    return Prediction(raw.astype(float)/total[:,None],raw.argmax(axis=1),q.marginal,q.terminal)


def recurrent(table):
    check(table.shape==(64,ACTIONS) and (table.sum(1)==Q).all(),"bad transitions")
    absorbing = np.zeros((1,ACTIONS),dtype=np.int64)
    absorbing[0,END] = Q
    transitions = np.vstack((table,absorbing))
    contexts = np.broadcast_to(np.arange(64)[:,None],(64,len(WORDS)))
    masses = np.ones(contexts.shape,dtype=object)
    for y in WORDS.T:
        masses *= transitions[contexts,y].astype(object)
        contexts = np.where(y==END,64,8*(contexts%8)+y)
    check((masses.sum(axis=1)==Q**3).all(),"missing or invalid path")
    return decode(masses)


def greedy(table):
    result = []
    for i in range(64):
        ctx,word = i,[]
        for _ in range(3):
            token = int(table[ctx].argmax()) if ctx<64 else END
            word.append(token)
            ctx = 64 if token==END else 8*(ctx%8)+token
        result.append(INDEX[tuple(word)])
    return np.array(result)


def independent(tables):
    check(len(tables)==3,"wrong horizons")
    masses = np.ones((64,len(WORDS)),dtype=object)
    for table,labels in zip(tables,WORDS.T,strict=True):
        masses *= table[:,labels].astype(object)
    return decode(masses)
