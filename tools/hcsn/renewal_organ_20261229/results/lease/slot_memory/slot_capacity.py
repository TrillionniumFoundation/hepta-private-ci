"""Single-ready-slot resolution for the exact ordered binary64 transition."""
from fractions import Fraction as F
from itertools import combinations
from math import comb
from struct import pack,unpack
from slot_trace import need

def wrap(x):return unpack('<Q',pack('<d',x))[0]
def real(x):return unpack('<d',pack('<Q',x))[0]

class Tail:
    def __init__(self,h):
        self.h=h
        self.par=[(F(d),F(a))for d,a in h.fixed]
        self.u=[(wrap(d),wrap(a)) for d,a in h.fixed]
        self.calls=self.verified=0
        top=.5
        for i in range(64):
            new=self.push(top,0,True)
            if new==top:break
            need(top<new<.78,'increasing upper sequence')
            top=new
        else:raise AssertionError('no finite upper state')
        self.saturated=i
        bottom=.5
        self.boundaries=(bottom,self.push(bottom,1,True),self.push(top,1,True),self.push(bottom,0,True),top)
        need(all(l<r for l,r in zip(self.boundaries,self.boundaries[1:])),'IFS ordering')
    def once(self,x,b,proof=False):
        d,g=self.u[b]
        y=real(self.h.ready(wrap(x),d,g));self.calls+=1
        if proof:
            a,r=self.par[b]
            ref=float(F(float(a*F(x)))+r)
            need(y==ref,'ordered binary64 arithmetic')
            self.verified+=1
        return y
    def push(self,x,b,proof=False):
        return self.once(self.once(x,b,proof),2,proof)
    def run(self,w,start=.5,proof=False):
        y=start
        for k in w:y=self.push(y,int(k),proof)
        return y
    def decode(self,y,k=22):
        """Return the last k bits in chronological order, padding on the left."""
        need(1<=k<=22,'certified capacity')
        suffix=''
        for _ in range(k):
            z,l,h,m,r=[self.run(suffix,x) for x in self.boundaries]
            if y==z:return suffix.zfill(k)
            if l<=y<=h:suffix='1'+suffix
            elif m<=y<=r:suffix='0'+suffix
            else:raise ValueError('not in any admissible interval')
        return suffix
    def proof(self):
        alpha,lo,hi,lo0,beta=self.boundaries
        (x0,y0),(x1,y1),(e,f)=self.par
        for d,g in [(x0,y0),(x1,y1)]:
            need(d*F(beta)<F('.5') and d*F(beta)+g+F(3,2**55)<F('.84'),'pulse rounding')
        need(e*F('.84')<F('.5') and e*F('.84')+f<F('.9'),'idle rounding')
        d0,d1=e*x0,e*x1
        need(0<d1<d0<1,'slopes')
        per_half=F(3,2**55)
        error=per_half*(1+e)
        two_tail=2*error/(1-d0)
        intervals=[(alpha,lo),(hi,lo0)]
        def scan(n,pairs):
            gap=min(F(r)-F(l)for l,r in pairs)
            checked=excluded=0;delta=2**64
            for zeros in range(n+1):
                if gap*d0**zeros*d1**(n-zeros)>two_tail:
                    excluded+=comb(n,zeros)
                    continue
                for positions in combinations(range(n),zeros):
                    w=['1']*n
                    for ix in positions:w[ix]='0'
                    for a,b in pairs:
                        p=self.run(w,a,True);q=self.run(w,b,True)
                        need(p<q,'rounding collision')
                        delta=min(delta,wrap(q)-wrap(p))
                    checked+=1
            need(checked+excluded==2**n,'coverage')
            return dict(suffix=n,analytic=excluded,exact=checked,
                        min_exact_ulps=delta if checked else None)
        first=[scan(i,intervals)for i in range(22)]
        same=scan(22,[(lo,lo0)])
        need(sum(row['exact']for row in first)==22 and same['exact']==254,'exceptional tails')
        suffix='1110'+'1'*18
        x='01'+suffix;y='10'+suffix
        a=self.run(x,proof=True);b=self.run(y,proof=True)
        need(a==b and x[-23]!=y[-23] and self.decode(a)==suffix,'witness')
        return dict(boundaries_hex=[v.hex()for v in self.boundaries],zeros_at_upper=self.saturated,
             uniform_point_error=float(error/(1-d0)),sums=dict(exact=sum(k['exact']for k in first),
             analytic=sum(k['analytic']for k in first)),last_exception=first[-1],fixed_length_23=same,
             witness=dict(words=[x,y],common_hex=a.hex(),decoded=self.decode(b)),
             exact_rational_checks=self.verified)
