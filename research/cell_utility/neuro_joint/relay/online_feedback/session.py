"""An ordered batch receipt separates prediction from the subsequent label update."""
from struct import Struct
import os

import numpy as np

from ..model import Adam,check,sigmoid
from ..native_edit.update import mixed_moment
from ..reduction.edit.adapt import apply
from ..reduction.edit.compact.update import estimate,pack
from ..reduction.range.decision.refine.budget.protocol import packed,selected
from ..reduction.tree import readout
from ..transport.frames import SIZES


START = Struct("<BB8I")
MODES = ("mixed","matched")
TOKEN = 8


def model_bytes(p,hi,node):
    body = p["w"][node::8].astype("<f4").tobytes()
    step = (hi/127).astype("<f8")
    if node:
        return body+step[node-1].tobytes()
    return body+b"".join(p[k].astype("<f4").tobytes() for k,_ in SIZES)+step.tobytes()


def unpack(raw,node):
    check(len(raw)==(840 if node else 1216),"model length")
    weights = np.frombuffer(raw,"<f4",200).reshape(40,5).astype(float)
    p = dict(w=weights)
    offset = 800
    if not node:
        for key,shape in SIZES:
            count = int(np.prod(shape))
            p[key] = np.frombuffer(raw,"<f4",count,offset).reshape(shape).astype(float)
            offset += 4*count
    p["step"] = np.frombuffer(raw,"<f8",offset=offset).reshape(5 if node else (7,5)).copy()
    check(all(np.isfinite(v).all() for v in p.values()) and np.all(p["step"]>0.),"model")
    return p


def dot(local,p):
    # Multiply in double precision, then add columns in their within-shard order.
    products = local[:,:,None].astype(float)*p["w"]
    check(products.shape==(len(local),40,5),"projection")
    return np.ascontiguousarray(np.add.accumulate(products,axis=1)[:,-1,:])


def emit(local,p):
    return pack(dot(local,p),p["step"])


def labels(reply,y):
    check(len(reply)==TOKEN+16*len(y) and np.isin(y,(0.,1.)).all(),"labels")
    return reply[:TOKEN]+packed(y.astype(bool))


def zeros():
    return np.zeros((241,241)),np.zeros(241)


class Session:
    """Private to the shard root. The current source is invisible until its last receipt."""
    def __init__(self,native,p,config):
        check(len(config)==START.size,"session config")
        mode,skip,*sizes = START.unpack(config)
        check(mode<len(MODES) and skip in (0,1) and all(t>0 for t in sizes),"session")
        self.mode,self.skip,self.sizes = MODES[mode],skip,sizes
        self.order = [j for j in range(8) if not (skip and j==3)]
        self.native,self.p = native,p
        self.rows = self.sources = 0
        self.pending = None
        self.removed = False
        self.published = np.zeros(241,dtype=np.float32 if mode else float)
        if self.mode=="mixed":
            self.total,self.current,self.ledger = zeros(),zeros(),{}
        else:
            self.head = dict(beta=self.published.copy())
            self.optimizer = Adam(self.head)

    @property
    def finished(self):
        return self.sources==len(self.order) and self.pending is None

    def predict(self,local,frames):
        check(self.pending is None and not self.finished,"pending or finished")
        size = self.sizes[self.order[self.sources]]
        n = len(local)
        check(n==min(512,size-self.rows) and len(frames)==7,"batch")
        check(all(len(frame)==5*n for frame in frames),"missing projection")
        packet = np.column_stack([np.frombuffer(f,np.int8).reshape(n,5) for f in frames])
        z,total = self.native.expand(dot(local,self.p),packet.tobytes(),self.p["step"])
        q = sigmoid(readout(total,self.p)[0])
        prediction = np.clip(q+z@self.published,0.,1.)
        token = os.urandom(TOKEN)
        self.pending = token,z,q
        return token+np.column_stack((prediction,q)).astype("<f8").tobytes()

    def feedback(self,raw):
        check(self.pending is not None,"missing prediction")
        token,z,q = self.pending
        check(raw[:TOKEN]==token,"receipt")
        y = selected(raw[TOKEN:],len(z)).astype(float)
        source = self.order[self.sources]
        if self.mode=="mixed":
            apply(self.current,mixed_moment(z,y-q),1)
        else:
            beta = self.head["beta"]
            target = (y-q).astype(np.float32)
            grad = 2*z.T@(z@beta-target)/len(z)+8*beta/sum(self.sizes)
            self.optimizer.update(self.head,dict(beta=grad))
        self.rows += len(z)
        self.pending = None
        if self.rows<self.sizes[source]:
            return b""
        if self.mode=="mixed":
            self.ledger[source] = self.current
            apply(self.total,self.current,1)
            self.current = zeros()
            self.published = estimate(self.total)
        else:
            self.published = self.head["beta"].copy()
        self.sources += 1
        self.rows = 0
        return self.published.astype("<f8").tobytes()

    def withdraw(self):
        check(self.finished and not self.removed and self.mode=="mixed" and not self.skip,
              "withdrawal")
        apply(self.total,self.ledger.pop(3),-1)
        self.published = estimate(self.total)
        self.removed = True
        return self.published.astype("<f8").tobytes()
