"""Independent full152-matrix Fraction oracle; never uses the factored runtime."""
from fractions import Fraction as F
import io
import numpy as np


def rational(value):
    return F.from_float(float(value))


class MatrixOracle:
    def __init__(self, raw):
        with np.load(io.BytesIO(raw),allow_pickle=False) as a:
            outer=[rational(x) for x in a["branch_prior"]]
            outer=[x/sum(outer) for x in outer]
            reset=[rational(x) for x in a["reset"]]
            rt=[[rational(x) for x in row] for row in a["transition"]]
            re=[[rational(x) for x in row] for row in a["emission"]]
            ro=[[rational(x) for x in row] for row in a["readout"]]
            base_raw=a["base_npz"].tobytes()
        with np.load(io.BytesIO(base_raw),allow_pickle=False) as b:
            bp=[rational(x) for x in b["prior"].ravel()]
            bp=[x/sum(bp) for x in bp]
            bt=b["transition"].copy();be=b["emission"].copy();bo=b["readout"].copy()
        self.transition=[[F(0) for v in range(152)] for u in range(152)]
        for k in range(12):
            for u in range(2):
                for v in range(2):self.transition[2*k+u][2*k+v]=rational(bt[k,u,v])
        for u in range(128):
            for v in range(128):self.transition[24+u][24+v]=rt[u][v]
        for v in range(152):assert sum(self.transition[u][v] for u in range(152))==1
        self.emission=[[rational(be[k,y,s]) for k in range(12) for s in range(2)]+re[y] for y in range(2)]
        self.readout=[[rational(x) for x in bo[y]]+ro[y] for y in range(2)]
        self.joint=[outer[0]*x for x in bp]+[outer[1]*x for x in reset]
        self.cursor=0
        assert sum(self.joint)==1

    def predicted(self):
        if not self.cursor:return list(self.joint)
        return [sum((a*b for a,b in zip(row,self.joint)),F(0)) for row in self.transition]

    def step(self, observed):
        if observed not in (-1,1):raise ValueError("binary observation")
        prediction=self.predicted()
        weighted=[p*e for p,e in zip(prediction,self.emission[(observed+1)//2])]
        evidence=sum(weighted)
        self.joint=[x/evidence for x in weighted];self.cursor+=1
        assert sum(self.joint)==1
        return evidence

    def forecast_plus(self):
        return sum(p*e for p,e in zip(self.predicted(),self.emission[1]))

    def outputs(self):
        return [sum(a*b for a,b in zip(row,self.joint)) for row in self.readout]
