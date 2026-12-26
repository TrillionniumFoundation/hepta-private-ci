"""Exact mutable pooled bounds on fixed finite binary64 reward supports."""
from fractions import Fraction as F
from ...dominance.bounds import DEN,floor_word
from ...reproduce import require


class Side:
    def __init__(self,support,scale):
        self.scale = scale
        self.points = [int(s*scale) for s in support]
        self.n = len(support)
        self.mass = [0]*(self.n+1)
        self.moment = [0]*(self.n+1)
        self.levels = [0]*self.n
        self.total = self.sum = self.calls = 0
        self.ops = 0

    def point(self,k,weight):
        if not weight:
            return
        value = weight*self.points[k]
        self.total += weight
        self.sum += value
        self.levels[k] += weight
        require(self.levels[k]>=0,"negative point")
        k += 1
        while k<=self.n:
            self.mass[k] += weight
            self.moment[k] += value
            self.ops += 1
            k += k & -k

    def metrics(self,size):
        require(self.total==DEN*size>0,"invalid total")
        # Find the largest prefix containing strictly less than the target mass.
        i = taken = subtotal = 0
        bit = 1<<(self.n.bit_length()-1)
        while bit:
            j = i+bit
            if j<=self.n and 20*(taken+self.mass[j])<self.total:
                taken += self.mass[j]
                subtotal += self.moment[j]
                i = j
            bit >>= 1
        remainder = self.total-20*taken
        require(i<self.n and 0<remainder<=20*self.levels[i],"boundary")
        risk = -F(20*subtotal+remainder*self.points[i],self.scale*self.total)
        mean = F(self.sum,self.scale*self.total)
        calls = F(self.calls,self.total)
        return dict(mean=mean,pooled_CVaR95=risk,calls=calls,J=mean-risk/4-calls/100)


class Pool:
    def __init__(self,support):
        points = sorted(set(support))
        require(points and all(isinstance(x,F) and x.denominator & (x.denominator-1)==0
                              for x in points),"finite dyadic support")
        self.scale = max(v.denominator for v in points)
        self.index = {v:i for i,v in enumerate(points)}
        self.lower = Side(points,self.scale)
        self.upper = Side(points,self.scale)
        self.rows = {}

    def encode(self,row):
        original = row["payoff"]
        require(original and sum(original.values())==1 and min(original.values())>0,"probability")
        require(set(original)<=self.index.keys(),"unknown payoff")
        weights = {self.index[v]:floor_word(x) for v,x in original.items()}
        remainder = DEN-sum(weights.values())
        require(0<=remainder<len(weights),"remainder")
        return weights,remainder,floor_word(row["calls"]),-floor_word(-row["calls"])

    def update(self,i,row):
        encoded = self.encode(row)
        def apply(record,sign):
            weights,left,lo,hi = record
            self.lower.calls += sign*hi
            self.upper.calls += sign*lo
            for k,v in weights.items():
                self.lower.point(k,sign*v)
                self.upper.point(k,sign*v)
            if left:
                self.lower.point(min(weights),sign*left)
                self.upper.point(max(weights),sign*left)
        if i in self.rows:
            apply(self.rows[i],-1)
        apply(encoded,1)
        self.rows[i] = encoded

    def metrics(self):
        a = self.lower.metrics(len(self.rows))
        b = self.upper.metrics(len(self.rows))
        out = {k:(a[k],b[k]) if k in ("J","mean") else (b[k],a[k]) for k in a}
        require(all(0<=v-u<=F(1,10**18) for u,v in out.values()),"interval width")
        return out
