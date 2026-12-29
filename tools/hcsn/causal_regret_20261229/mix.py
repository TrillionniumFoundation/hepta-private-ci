"""FP32 mixture head on the 32 codebook responses from an unchanged 0.1B model."""
import numpy as np
from reserve import valid


def normalize(p):
    return p/p.sum(axis=-1,keepdims=True)


def softmax(z):
    return normalize(np.exp(z-z.max(axis=-1,keepdims=True)))


class Adaptive:
    def __init__(self,k,field):
        self.k=k
        self.H=field.H
        self.pin=field.dual[:,:32].T
        self.local=np.zeros((32,k))
        self.file=np.zeros(k)
        self.share=np.full(k,1/k)
        self.selector=np.full(3,1/3)
        self.pending=None
        self.writes=0
        self.max_error=0.
        self.max_log=0.
        self.silent=0.
        self.write()

    def write(self):
        # Rebuild all addresses. The file and switching components are shared.
        local=softmax(self.local)
        once=softmax(self.file)
        a,b,c=self.selector
        z=np.log(a*local+b*once+c*self.share)
        self.W=(z.T@self.pin).astype('<f4')
        self.target=z
        self.silent=max(self.silent,float(abs(self.W@self.H[-1]).max()))
        self.writes+=1

    def new_file(self):
        valid(self.pending is None,'unfinished')
        self.file.fill(0.)
        self.write()

    def predict(self,j,p):
        valid(self.pending is None and type(j) is int and 0<=j<32,'sequence')
        valid(p.shape==(self.k,6) and p.min()>0 and abs(p.sum(1)-1).max()<1e-12,'experts')
        branches=np.stack([softmax(self.local[j]),softmax(self.file),self.share])
        z=(self.W@self.H[j]).astype(float)
        raw=softmax(z)@p
        direct=(self.selector@branches)@p
        self.max_error=max(self.max_error,float(abs(z-self.target[j]).max()))
        self.max_log=max(self.max_log,float(abs(np.log(raw)-np.log(direct)).max()))
        valid(self.max_error<2e-4 and self.max_log<2e-4,'field')
        self.pending=j,p.copy(),branches
        return raw,direct

    def reveal(self,y):
        valid(self.pending is not None and type(y) is int and 0<=y<6,'feedback')
        j,p,prior=self.pending
        ly=p[:,y]
        self.selector=.99*normalize(self.selector*(prior@ly))+.01/3
        self.share=(63/64)*normalize(self.share*ly)+1/(64*self.k)
        self.local[j]+=np.log(ly)
        self.file+=np.log(ly)
        self.pending=None
        self.write()
