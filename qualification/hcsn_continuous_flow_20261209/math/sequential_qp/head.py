"""Exact additive update in real arithmetic. All numerical storage is binary64."""
from dataclasses import dataclass
import numpy as np
from scipy.linalg import cho_factor,cho_solve
from hx_direct_gain_edit.qp import _edge_point,feasible_exact
EPS=1/16
CAP=15/16
HIGH=14/16
LAM=.001
V=np.array([[EPS,EPS],[HIGH,EPS],[EPS,HIGH]])
EDGES=((0,2),(0,1),(1,2))

@dataclass
class Moments:
    count: int
    gram: np.ndarray     # sum H' H
    cross: np.ndarray    # H' [B1 B2 z] per head
    blocks: np.ndarray   # [B1 B2 z]' [B1 B2 z] per head

    def add(self,chunk):
        self.count+=chunk.count
        self.gram+=chunk.gram
        self.cross+=chunk.cross
        self.blocks+=chunk.blocks
    def payload(self): return 8+self.gram.nbytes+self.cross.nbytes+self.blocks.nbytes
    def save(self): return self.gram.copy(),self.cross.copy(),self.blocks.copy()

def moments(H,T):
    n,d=H.shape
    if T.ndim!=3 or T.shape[0]!=n or T.shape[2]!=3 or n==0: raise ValueError("incompatible H, T")
    # T has shape (n, number of heads, 3) and column order [U,N,z].
    P=H.T@T.reshape(n,-1)
    D=T.transpose(1,0,2)
    return Moments(n,H.T@H,P.reshape(d,-1,3),D.transpose(0,2,1)@D)

def triangle(S,t):
    if not np.isfinite(S).all() or S[0,0]<=0 or S[0,0]*S[1,1]<=S[1,0]**2:
        raise ArithmeticError("Schur complement failed")
    x=np.linalg.solve(S,t)
    candidates=[]
    if feasible_exact(x,EPS): candidates.append(x)
    for edge,(i,j) in enumerate(EDGES):
        direction=V[j]-V[i]
        alpha=float(direction@(t-S@V[i]))/float(direction@S@direction)
        u,_=_edge_point(edge,min(1.,max(0.,alpha)),EPS,CAP,HIGH)
        candidates.append(u)
    best=min(candidates,key=lambda u:.5*(u@S@u)-t@u)
    if not feasible_exact(best,EPS): raise ArithmeticError("infeasible binary gains")
    return best

def solve(m):
    d,k,_=m.cross.shape
    penalty=m.count*LAM
    A=m.gram.copy()
    A.flat[::d+1]+=penalty
    chol=cho_factor(A,lower=True,check_finite=True)
    X=cho_solve(chol,m.cross.reshape(d,-1),check_finite=True).reshape(d,k,3)
    # R is the Schur complement in the two normalized gain columns and code.
    R=m.blocks-np.einsum("dki,dkj->kij",m.cross,X)
    S=R[:,:2,:2]
    S=.5*(S+S.transpose(0,2,1))+penalty*np.eye(2)
    t=R[:,:2,2]
    u=np.vstack([triangle(M,r) for M,r in zip(S,t,strict=True)]).T
    W=X[:,:,2]-np.einsum("dki,ik->dk",X[:,:,:2],u)
    if not np.isfinite(W).all(): raise ArithmeticError("nonfinite weights")
    return W,u
