"""The optimizer discovers candidates only. All constraints and dual witnesses are rechecked exactly."""
from fractions import Fraction as F
import sys
import numpy as np
from scipy.optimize import linprog

from market_advance import CASES,DIMENSION,body,read,require,rows,verify_pair


def find(v,f,mode,scale):
    cons=list(rows(v,f,mode,scale))
    matrix=np.zeros((len(cons),DIMENSION))
    b=np.zeros(len(cons))
    for i,(coeff,rhs,tag) in enumerate(cons):
        for j,value in coeff.items():
            matrix[i,j]=-float(value)
        b[i]=-float(rhs)
    c=np.zeros(DIMENSION)
    c[-1]=1.
    fit=linprog(c,matrix,b,method="highs-ds")
    require(fit.success,fit.message)
    def rational(x):
        return str(F(float(x)).limit_denominator(10**7))
    dual={str(i):rational(-p) for i,p in enumerate(fit.ineqlin.marginals) if p<-1e-12}
    # Tie-break after discovering width: ask for full early release in
    # every state except 9. Keep the original dual, which never assumes that.
    a=matrix.copy()
    bounds=b.copy()
    for i,(_,_,label) in enumerate(cons):
        if label[0]=="min" and label[1]!=9:
            a[i,-1]=0.
    sharp=linprog(c,a,bounds,method="highs-ds")
    require(sharp.success,sharp.message)
    proof=dict(primal=list(map(rational,sharp.x)),dual=dual)
    verify_pair(v,f,mode,scale,proof)
    return proof


if __name__=="__main__":
    v,f=read()
    result={mode+"_"+scale:find(v,f,mode,scale) for mode,scale in CASES}
    sys.stdout.buffer.write(body(result)+b"\n")
