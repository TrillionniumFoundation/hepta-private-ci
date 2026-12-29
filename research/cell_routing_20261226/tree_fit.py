"""Exact elimination on a suffix tree with exclusive event counts."""
from collections import Counter
import json
import math
from pathlib import Path
import numpy as np

from suffix_inputs import LANG, SIZES, check, sha
from suffix_train import EOS, MASK, ORDER, RADIX, features, pack
from tree_panel import train


def levels(input_path,reference_path):
    original = train(input_path)
    observed = [Counter() for _ in LANG]
    receipts = [json.loads((Path(reference_path)/lang/"report.json").read_bytes()) for lang in LANG]
    start = 0
    for stage,n in enumerate(SIZES):
        for counts,lang,r in zip(observed,LANG,receipts,strict=True):
            items = original[lang][start:n]
            counts.update(k for line in items for k in features(line))
            ref = r["records"][stage]
            check(ref["state"]==sha(pack(counts)) and ref["limit"]==n and
                  r["name"]==lang and ref["active"]==len(counts),"training receipt")
        yield n,observed
        start = n


class Tree:
    def __init__(self,counts):
        check(counts and all(type(k) is int and type(v) is int and 0<k<2**36 and
                             0<v<=2**31-1 for k,v in counts.items()),"positive counts")
        edges = np.fromiter(counts,dtype=np.int64)
        tokens = edges&31
        check(tokens.max()<RADIX,"symbol")
        self.keys,row = np.unique(edges>>5,return_inverse=True)
        keys = self.keys
        check(keys[0]==1 and keys[-1]<(2<<(5*ORDER)),"root and depth")
        total = np.zeros((len(keys),RADIX),dtype=np.int64)
        total[row,tokens] = np.fromiter(counts.values(),dtype=np.int64)
        self.bands = []
        parent = np.zeros(len(keys),dtype=np.int64)
        cursor = 1
        for depth in range(1,ORDER+1):
            mark = 1<<(5*depth)
            end = int(keys.searchsorted(mark*2))
            band = slice(cursor,end)
            names = keys[band]
            check(np.all(names>=mark),"key prefix")
            check(np.all(((names>>(5*(depth-1)))&31)<EOS),"forbidden history")
            prev = mark>>5
            want = prev|(names&(prev-1))
            p = keys.searchsorted(want)
            check(np.all(p<cursor) and np.array_equal(keys[p],want),"suffix closure")
            parent[band] = p
            self.bands.append(band)
            cursor = end
        check(cursor==len(keys),"coverage")
        count = total.copy()
        np.subtract.at(count,parent[1:],total[1:])
        check(count.min()>=0 and np.array_equal(count.sum(axis=0),total[0]),"exclusivity")
        self.parent = parent
        self.total = total
        self.count = count
        self.n = count.sum(axis=1)
        self.size = len(keys)
        self.degree = 1+np.bincount(parent[1:],minlength=self.size)

    def solve(self,strength):
        check(strength>0 and math.isfinite(strength),"positive penalty")
        h = self.n.astype(np.float64)
        v = self.count.astype(np.float64)
        for s in reversed(self.bands):
            p = self.parent[s]
            ratio = strength/(h[s]+strength)
            np.add.at(h,p,ratio*h[s])
            np.add.at(v,p,ratio[:,None]*v[s])
        v[0] = (v[0]+strength/RADIX)/(h[0]+strength)
        for s in self.bands:
            v[s] = (v[s]+strength*v[self.parent[s]])/(h[s,None]+strength)
        return v

    def forward(self,strength=8.0):
        check(strength>0 and math.isfinite(strength),"forward penalty")
        w = np.empty_like(self.count,dtype=np.float64)
        den = self.total.sum(axis=1)+strength
        w[0] = (self.total[0]+strength/RADIX)/den[0]
        for s in self.bands:
            w[s] = (self.total[s]+strength*w[self.parent[s]])/den[s,None]
        return w

    def residual(self,w,strength):
        check(w.shape==self.count.shape,"weight shape")
        dif = w-w[self.parent]
        dif[0] = w[0]-1/RADIX
        g = self.n[:,None]*w-self.count+strength*dif
        np.subtract.at(g,self.parent[1:],strength*dif[1:])
        return g

    def objective(self,w,strength):
        dif = w-w[self.parent]
        dif[0] = w[0]-1/RADIX
        return float(0.5*(self.n.sum()+np.sum(self.n[:,None]*w*w-2*self.count*w)+
                          strength*np.sum(dif*dif)))

    def verify(self,w,strength=None):
        check(w.shape==self.count.shape and np.all(np.isfinite(w)) and w.min()>0 and
              np.max(np.abs(w.sum(axis=1)-1))<1e-11,"probability simplex")
        if strength is not None:
            err = float(np.max(np.abs(self.residual(w,strength))))
            check(err<=1e-8,"stationarity")
            return err

    def index(self,h,length):
        # Vectorized longest suffix, falling back at the first missing edge.
        index = np.zeros(len(h),dtype=np.int64)
        for depth in range(1,min(length,ORDER)+1):
            mark = 1<<(5*depth)
            key = mark|(h&(mark-1))
            slot = np.minimum(self.keys.searchsorted(key),self.size-1)
            hit = self.keys[slot]==key
            index[hit] = slot[hit]
        return index
