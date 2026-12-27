"""Optional column generation for January duals. Only the integer verifier has authority."""
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog

from january_exact import prepare,prove,check


def discover(x,c,margins):
    scores = x[:,:,0]
    caps = scores.max(0)
    levels = [sorted({int(b) for b in c[:,i,0] if b<caps[i]}) for i in range(len(caps))]
    active = set(np.argmax(margins[:,2:],axis=0))|set(np.argmax(scores,axis=0))
    active.update(np.argmax(margins[:,:2],axis=0))
    cuts,seen = [],set()
    width = margins.shape[1]

    def separate(node):
        sites = [i for i,b in enumerate(node) if b is not None]
        rhs = [node[i] for i in sites]
        mat = np.c_[margins,scores[:,sites]-np.asarray(rhs)]
        strict = np.r_[np.arange(width)%2==0,np.ones(len(sites))]
        for _ in range(150):
            ids = np.array(sorted(active))
            size = len(ids)
            result = linprog(np.r_[np.zeros(size),-1],np.c_[-mat[ids].T,strict],np.zeros(mat.shape[1]),
                             [np.r_[np.ones(size),0]],[1],bounds=[(0,None)]*size+[(None,None)])
            check(result.success and result.x[-1]<=1e-7)
            dual = -result.ineqlin.marginals
            prices = mat@dual
            if prices.max()<1e-6:
                w = np.rint(10**6*dual).astype(np.int64).tolist()
                check(min(w)>=0 and sum(w)<10**9 and np.abs(mat).max()<10**9)
                terms = [[i,node[i],a] for i,a in zip(sites,w[width:],strict=True) if a]
                upper = int((mat@w).max())
                check(terms and upper<0)
                cuts.append([w[:width],terms,upper])
                return terms
            active.update(np.argpartition(-prices,6)[:6])
        raise ValueError("no complete separating proof")

    def visit(node):
        if node in seen:
            return
        seen.add(node)
        if min(sum(b is not None and b>=r for b,r in zip(node,row)) for row in c[:,:,0])<9:
            return
        terms = next((t for _,t,_ in reversed(cuts)
                      if all(node[i] is not None and node[i]>=b for i,b,a in t)),None)
        if terms is None:
            terms = separate(node)
        for i,b,_ in terms:
            prev = max((v for v in levels[i] if v<b),default=None)
            visit(node[:i]+(prev,)+node[i+1:])

    visit(tuple(max(seq,default=None) for seq in levels))
    prove(x,c,margins,cuts)
    return cuts


if __name__=="__main__":
    print(json.dumps(discover(*prepare(*map(Path,sys.argv[1:]))),separators=(",",":")))
