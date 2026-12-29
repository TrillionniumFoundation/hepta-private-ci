"""The role-only comparator selected for follow-up, after reading historical outcomes."""
import math
import numpy as np
from scipy.special import softmax
from local import Local,ROLES,EXPERTS,FADING,need


class RoleEditor:
    """State is local to one file and never serializes raw bytes."""
    def __init__(self,weights,direct=False):
        need(type(direct) is bool,'projection switch')
        self.weights=weights
        self.which=int(direct)
        self.coefficients=np.zeros((len(ROLES),len(EXPERTS)),dtype=np.float64)
        self.position=320
        self.local=None
        self.pending=None

    @property
    def selector_bytes(self):
        return self.coefficients.nbytes

    def start(self,prefix,first):
        need(self.position==320 and self.pending is None,'unfinished previous window')
        local=Local(prefix,self.weights)
        local.observe(first)
        self.local=local
        self.position=0

    def distribution(self):
        need(self.pending is None and self.position<320,'no window or pending outcome')
        role,laws=self.local.experts()
        probabilities=laws[self.which]
        pred=softmax(self.coefficients[role])@probabilities
        need(pred.min()>0 and abs(float(pred.sum())-1)<1e-12,'distribution')
        self.pending=(role,probabilities,pred)
        return pred.copy()

    def reveal(self,y):
        need(self.pending is not None and type(y) is int and 0<=y<=255,'pending byte')
        role,probabilities,pred=self.pending
        self.coefficients[role]=FADING*self.coefficients[role]+np.log(probabilities[:,y])
        self.local.observe(y)
        self.position+=1
        self.pending=None
        return -math.log(float(pred[y]))
