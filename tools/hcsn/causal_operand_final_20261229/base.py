"""Causal proposal and delayed file commits, using the previous study's model."""
from history import HERE,PREV,load,check,support,train_data
from condition import Model,Data,addresses,increment,softmax,Q
from online import update,contexts,short_keys,normalized,PRIOR
from policy import local_update
import numpy as np


def commit(data,rows,side):
    """Every file starts from a blank local history, including across source calls."""
    past=[]
    for (_,j,y),x in zip(rows,side,strict=True):
        increment(data.table,addresses(j,x,past),y)
        data.raw.count[j,y]+=1
        update(data.raw.history,contexts(past,j),y)
        update(data.raw.short,short_keys(past,j),y)
        past.append((j,y))
    data.raw.base=normalized(data.raw.count+12*PRIOR)


FIT=load(PREV/'fit.json')
WEIGHTS=np.array([g['weights'] for g in FIT['estimate']['groups']])
INIT=np.log(.95*WEIGHTS+.05/7)


class Proposer:
    """Restore the previous static group, one-pole and double clock rules."""
    def __init__(self,data,op=None):
        self.model=Model(data,op)
        self.op=op
        self.a=np.full(7,Q//2,np.int64)
        self.b=self.a.copy()
        self.pole=np.zeros(7)
        self.pending=None

    def predict(self,j,x):
        check(self.pending is None,'missing observation')
        self.pending=self.model.predict(j,x)
        g=self.model.group
        state=12.8*((self.b+3*self.a)/(4*Q)-.5)
        p=np.stack([self.pending[0],WEIGHTS[g]@self.pending,softmax(INIT[g]+.5*self.pole)@self.pending,
                    softmax(INIT[g]+.5*state)@self.pending])
        return g,p

    def reveal(self,y):
        check(self.pending is not None and type(y)==int and 0<=y<6,'observation')
        z=np.log(self.pending[:,y])
        e=z-z.mean()
        self.b,self.a=local_update(self.b,self.a,e,self.op,len(self.model.hist))
        self.pole=(43/96)*self.pole+3*np.tanh(e/4)
        self.model.reveal(y)
        self.pending=None


def support_pass():
    _,initial=train_data()
    donor=Data(initial)
    files=[]
    for _,rows,side in support():
        model=Proposer(donor)
        keys=[]
        probs=[]
        observed=[]
        for (_,j,y),x in zip(rows,side,strict=True):
            g,p=model.predict(j,x)
            keys.append([j,g])
            probs.append(p)
            model.reveal(y)
            observed.append(y)
        files.append((np.array(keys,dtype='i4'),np.array(probs),np.array(observed,dtype='i4')))
        commit(donor,rows,side)
    return donor,files
