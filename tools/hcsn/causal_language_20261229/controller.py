"""Fixed algorithms for prediction on HIA operator contexts."""
import sys
import numpy as np
from extract import ROOT,OPS
sys.path.insert(0,str(ROOT.parent/'causal_stem_20261229'))
from stem import check,word,Q,law,step
from native import Native

PROFILES=('authored','global_kt','markov_kt','context_kt','local_markov_kt',
          'hcsn75','hcsn92','prior_count')
R=np.repeat([.75,.92],len(OPS))


def normalized(x):
    return x/x.sum(axis=-1,keepdims=True)


def prior():
    # eq, ne, lt, ge, gt, le. Simple, entirely specified ratios.
    p=np.full((32,6),1.)
    for ids,row in [
        ([0,1,2,5,7],(2,2,9,3,3,1)),
        ([3,6,16,23,24],(11,3,2,2,1,1)),
        ([4,8,12,17,18,19,26,27],(8,8,1,1,1,1)),
        ([9,10,11],(1,2,9,2,5,1)),
        ([13,20],(6,5,1,1,6,1)),
        ([14,21],(3,1,7,7,1,1)),
        ([15,22],(3,1,1,1,7,7)),
        ([25,28,29],(4,2,5,4,4,1))]:
        p[ids]=row
    return normalized(p)


PRIOR=prior()


def physical():
    v=np.tile(np.eye(6),(1,2))
    eq=(22+6*v)/64
    rate=.5/eq
    dt=-np.log(R)/rate
    drive=.825-.5*np.log((1.5-rate)/.375)
    clock=np.log((dt-.05)/(1-dt))
    q=law(drive,clock)
    check(np.max(abs(q[3]-R))<2e-15 and np.max(abs(q[4]-(1-R)*eq))<2e-15,'flow')
    return tuple(word(x) for x in q)


COEFF=physical()


class Observer:
    def __init__(self,op=None):
        self.seen=np.zeros((32,6))
        self.trans=np.zeros((7,6))
        self.local=np.zeros((32,7,6))
        self.prev=6
        self.last=np.full(32,6,int)
        self.posterior=np.zeros((32,8))
        self.shared=np.zeros(8)
        self.b=np.full((32,12),3*Q//8,np.int64)
        self.a=np.full((32,12),22*Q//64,np.int64)
        self.op=op
        self.pending=None
        self.tick=0

    def predict(self,j):
        check(type(j)==int and 0<=j<32 and self.pending is None,'observation sequence')
        beliefs=np.maximum(0.,(self.a[j]/Q*64-22)/6).reshape(2,6)
        ps=normalized(np.stack([PRIOR[j],self.seen.sum(axis=0)+.5,
            self.trans[self.prev]+.5,self.seen[j]+.5,self.local[j,self.last[j]]+.5,
            beliefs[0]+.05*PRIOR[j],beliefs[1]+.05*PRIOR[j],self.seen[j]+2*PRIOR[j]]))
        def mix(log):
            return normalized(np.exp(log-log.max())) @ ps
        out={k:v.copy() for k,v in zip(PROFILES,ps)}
        out['shared']=mix(self.shared)
        out['fixed']=ps.mean(axis=0)
        out['editor']=mix(self.posterior[j])
        out['uniform']=np.ones(6)/6
        out['repeat']=normalized((np.arange(6)==self.prev).astype(float)+.05)
        self.pending=(j,ps)
        return out

    def reveal(self,y):
        check(type(y)==int and 0<=y<6 and self.pending is not None,'revelation sequence')
        j,ps=self.pending
        self.posterior[j]+=np.log(ps[:,y])
        self.shared+=np.log(ps[:,y])
        self.seen[j,y]+=1
        self.trans[self.prev,y]+=1
        self.local[j,self.last[j],y]+=1
        self.last[j]=self.prev=y
        q=tuple(c[y] for c in COEFF)
        b,a=self.b[j],self.a[j]
        if self.op is not None:
            b,a=self.op(q,b,a,j,self.tick)
        else:
            b,a=step(q,b,a)
        self.b[j],self.a[j]=b,a
        self.tick+=1
        self.pending=None
