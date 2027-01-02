"""Definition-only heat quotient evaluator plus separate analytic FIRST derivatives."""
from fractions import Fraction
import mpmath as mp

def n(value):
    if isinstance(value,mp.mpf):
        return value
    if isinstance(value,Fraction):
        return mp.mpf(value.numerator)/value.denominator
    value=Fraction(str(value))
    return mp.mpf(value.numerator)/value.denominator

def matrix(rows):
    return mp.matrix([[n(v) for v in row] for row in rows])

def softmax(column):
    maximum=max(column)
    e=mp.matrix([mp.exp(v-maximum) for v in column])
    return e/mp.fsum(e)

def center_rows(B):
    result=mp.matrix(B)
    for i in range(result.rows):
        mean=mp.fsum(result[i,j] for j in range(result.cols))/result.cols
        for j in range(result.cols):
            result[i,j]-=mean
    return result

def frobenius(B):
    return mp.sqrt(mp.fsum(v*v for v in B))

def maxabs(B):
    return max([abs(v) for v in B]+[mp.mpf(0)])

class HeatLogitField:
    def __init__(self,config,readout=None,centers=None):
        self.sigma=n(config["sigma"])
        self.T=n(config["terminal_time"])
        self.tau=n(config["terminal_variance"])
        self.centers=matrix(centers if centers is not None else config["centers"])
        self.masses=mp.matrix([n(v) for v in config["masses"]])
        self.B=matrix(config["readout"]) if readout is None else mp.matrix(readout)
        self.A=matrix(config["forward_A"])
        self.K,self.d,self.V=self.centers.rows,self.centers.cols,self.B.cols
        assert self.B.rows==self.K and self.A.rows==self.d and self.A.cols==self.V
        assert self.sigma>0 and self.tau>0 and min(self.masses)>0

    def values(self,t,point):
        """Direct definitions only: no derivative or BSDE formula."""
        t=n(t);x=mp.matrix([n(v) for v in point])
        w=self.tau+self.sigma**2*(self.T-t)
        if w<=0: raise ValueError("nonpositive heat variance")
        normal=(2*mp.pi*w)**(-mp.mpf(self.d)/2)
        h=mp.matrix(self.K,1)
        for j in range(self.K):
            distance=mp.fsum((x[a]-self.centers[j,a])**2 for a in range(self.d))
            h[j]=self.masses[j]*normal*mp.exp(-distance/(2*w))
        H=mp.fsum(h)
        p=h/H
        R=self.B.T*p
        Q=softmax(R)
        return {"h":h,"H":H,"p":p,"R":R,"Q":Q,"w":w}

    def first_derivatives(self,t,point):
        """Analytic first derivatives; never computes a softmax Hessian."""
        value=self.values(t,point)
        x=mp.matrix([n(v) for v in point])
        p,w,Q=value["p"],value["w"],value["Q"]
        mean=self.centers.T*p
        dp=mp.matrix(self.K,self.d)
        for j in range(self.K):
            for a in range(self.d):
                dp[j,a]=p[j]*(self.centers[j,a]-mean[a])/w
        DR=self.B.T*dp
        average=Q.T*DR
        DQ=mp.matrix(self.V,self.d)
        for i in range(self.V):
            for a in range(self.d):
                DQ[i,a]=Q[i]*(DR[i,a]-average[0,a])
        b0=self.sigma**2*(mean-x)/w
        Z=self.sigma*DQ
        return {**value,"DR":DR,"DQ":DQ,"Z":Z,"b0":b0}

def probability_drift(Y,Z,A,b0,sigma):
    """Forward differential convention dY=G dt+Z dW; BSDE driver f=-G."""
    V,d=Z.rows,Z.cols
    if min(Y)<=0: raise ValueError("strictly positive probability required")
    v=mp.matrix(V,d)
    for i in range(V):
        for a in range(d):
            v[i,a]=Z[i,a]/Y[i]
    norms=mp.matrix([mp.fsum(v[i,a]**2 for a in range(d)) for i in range(V)])
    mean=mp.fsum(Y[i]*norms[i] for i in range(V))
    curvature=mp.matrix([Y[i]*(norms[i]-mean)/2 for i in range(V)])
    transport=Z*(A*Y-b0)/sigma
    return {"transport":transport,"curvature":curvature,
            "drift":transport+curvature,"v":v}

def positive_centered_log(probabilities):
    Q=mp.matrix(probabilities)
    if min(Q)<=0:
        raise ValueError("finite-logit inverse requires every probability to be positive")
    for i in range(Q.rows):
        if abs(mp.fsum(Q[i,j] for j in range(Q.cols))-1)>n("1e-70"):
            raise ValueError("probability row sum")
    return center_rows(mp.matrix([[mp.log(Q[i,j]) for j in range(Q.cols)] for i in range(Q.rows)]))

def solve_columns(A,Y):
    columns=[mp.lu_solve(A,Y[:,j]) for j in range(Y.cols)]
    return mp.matrix([[columns[j][i] for j in range(Y.cols)] for i in range(A.cols)])

