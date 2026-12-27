"""Reversible fixed-feature updates for a normalized, count-adjusted ridge bank."""
import numpy as np
from .mass_inputs import need
from .mass_direct import best


class Bank:
    def __init__(self,d=64,classes=60):
        self.d,self.classes = d,classes
        self.inv = 4*np.eye(d)
        self.sums = np.zeros((d,classes))
        self.count = np.zeros(classes,dtype=np.int64)
        self.items = {}
        self.minimum = np.inf

    def _update(self,x,y,sign):
        u = self.inv@x
        q = float(1.+sign*(x@u))
        need(q>1.e-10 and np.isfinite(q),"rebuild required")
        self.minimum = min(self.minimum,q)
        self.inv -= (sign/q)*np.outer(u,u)
        self.sums[:,y] += sign*x
        self.count[y] += sign
        if self.count[y]==0:
            self.sums[:,y] = 0.

    def receive(self,k,vector,label,source):
        need(type(source) is int and source in (1,2,4),"source")
        need(type(label) is int and 0<=label<self.classes,"label")
        row = np.asarray(vector,dtype=np.float64)
        length = np.linalg.norm(row)
        need(row.shape==(self.d,) and np.isfinite(length) and length>0.,"features")
        z = row/length
        if k in self.items:
            x,y,bits = self.items[k]
            need(np.array_equal(z,x) and y==label,"conflicting row")
            self.items[k] = (x,y,bits|source)
            return False
        self._update(z,label,1)
        self.items[k] = (z,label,source)
        return True

    def remove(self,k,source):
        need(type(source) is int and source in (1,2,4),"source")
        if k not in self.items:
            return False
        z,y,bits = self.items[k]
        if bits&~source:
            self.items[k] = (z,y,bits&~source)
            return False
        self._update(z,y,-1)
        del self.items[k]
        return True

    def weights(self):
        return (self.inv@self.sums)/np.sqrt(np.maximum(1,self.count))

    def decide(self,x):
        norm = np.linalg.norm(x,axis=1)[:,None]
        need(np.all(norm>0.) and bool(self.items),"no decision")
        return best((x/norm)@self.weights())
