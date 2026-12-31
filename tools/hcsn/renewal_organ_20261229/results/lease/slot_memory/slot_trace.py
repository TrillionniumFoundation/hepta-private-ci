"""Replay the historical V2 with its released HIA implementation."""
from pathlib import Path
from fractions import Fraction as F
import sys,math,hashlib,struct
import numpy as np

def need(x,m):
    if not x:raise ValueError(m)
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def bootstrap(source,deps,leases,loop,tmp):
    sys.path.insert(0,str(Path(loop).resolve()))
    from lease_setup import load
    from inspect_rows import reconstruct
    m,_,identity=load(source,deps,tmp)
    v=reconstruct(m,leases)[-1]
    need(v.identity=='d47af798a236644d2d8e834e27ff98b16b7767cd57959cf601ec8075732aa35d','V2 pin')
    for layer in range(2):
        pre=f'blocks.{layer}.drive.'
        need(max(abs(float(y))for y in v.core[pre+'bias'])<.25 and
             max(sum(F(float(z))**2 for z in row)for row in v.core[pre+'weight'])<F('.251')**2,'drive')
    need(min(v.rates)>.00014,'slowest mode')
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
    class Checking(NativeAffineStep):
        def step(self,b,a,c):
            if self.phase==0:
                coeff=float(c['da'][63]),float(c['ra'][63])
                if self.capture:self.fixed[self.expected]=coeff
                need(self.fixed[self.expected]==coeff,'slot arithmetic contract changed')
            if self.phase<2:
                lo=c['db']*.0001+c['g']*.25+c['rb']
                hi=c['db']*.997+c['g']*.999+c['rb']
                alo=c['da']*.25+c['ra']
                ahi=c['da']*.999+c['ra']
                need(min(c['db'])>=0 and min(c['da'])>=0 and min(c['g'])>=0 and
                     min(lo)>.000101 and max(hi)<.996999 and min(alo)>.250001 and max(ahi)<.998999,
                     'renewal box')
            elif self.checked_time:
                low=c['db']*.00005+c['g']*.0001
                hi=c['db']*.998+c['g']*.997
                need(np.min(c['db'])>=0 and np.min(c['g'])>=0 and np.min(low)>.0000500001
                     and np.max(hi)<.9979999999,'mode box')
            self.phase+=1
            return super().step(b,a,c)
        def pulse(self,m,s,b,dt):
            x=np.zeros(32)
            self.expected=2 if b is None else b
            if b is not None:x[1]=2*b-1
            self.phase=0;self.checked_time=dt>=.5
            result=m.step(x,s,native=self,elapsed=dt)
            need(self.phase==3,'release phase')
            return result
    h=Checking(tmp);h.fixed=[None]*3;h.capture=True
    for b in [0,1,None]:h.pulse(v,None,b,1.)
    h.capture=False
    return v,h,identity

B=2**180
def dy(x):
    a,b=float(x).as_integer_ratio()
    need(B%b==0,'dyadic scale')
    return a*(B//b)
def labels(s):
    return int(s[-1])+2*(int(s[-2]) if len(s)>1 else 0)

def full(v,h,arm,limit=10):
    W=v.readout[4:6].astype(float)
    need(not W[:,68:70].any(),'receipt free')
    nz=[[(k,dy(x))for k,x in enumerate(row[:64])if x] for row in W]
    biases=[dy(r[70])*B for r in W]
    # All successful calls validate each mode over [-1e-12,1+1e-12].
    need(sum(map(F,v.memory_weights))<=1,'positive weights')
    guard=F(142,2**53-142)*F('1.1')+F(1000,2**1022)
    allowance=[]
    for row in W:
        need(sum(abs(F(x))for x in row)<F('1.02'),'logit bound')
        z=sum(abs(F(x))for x in row[64:68])*F('1.000000001')+guard
        allowance.append(math.ceil(z*B*B))
    start=h.calls
    states=[(v.initial(),32)]
    levels=[]
    for depth in range(1,limit+1):
        more=[];wrong=[0,0];worst=[None,None];margins=[None,None];absmin=[None,None]
        examples=[None,None];fail=[0,0]
        for prev,six in states:
            for bit in (0,1):
                s=format(len(more),f'0{depth}b')
                target=labels(s)
                _,mid,_=h.pulse(v,prev,bit,1.)
                result,q,f=h.pulse(v,mid,None,1.)
                need(np.max(abs(f))<=1.000000001,'magnitude')
                for j in (0,1):
                    T=1 if target&(1<<j)else -1
                    z=T*(biases[j]+sum(int(w)*dy(f[k])for k,w in nz[j]))
                    need(abs(z)>allowance[j] and (z>0)==(T*result[4+j]>0),'full theta sign')
                    if z<0:
                        wrong[j]+=1
                        if examples[j]is None:examples[j]=s
                    if margins[j]is None or z<margins[j]:margins[j]=z;worst[j]=s
                    rem=abs(z)-allowance[j]
                    if absmin[j]is None or rem<absmin[j]:absmin[j]=rem
                state,ans6=arm.six(six,bit)
                ans8=arm.answer(q)
                fail[0]+=int(ans6!=target);fail[1]+=int(ans8!=target)
                more.append((q,state))
        levels.append(dict(length=depth,count=len(more),failure_count=wrong,
                         minimum_signed_no_theta=[x/B**2 for x in margins],
                         min_distance_after_allowance=[math.nextafter(x/B**2,0.)for x in absmin],
                         worst=worst,first_wrong=examples,repaired_wrong=fail))
        states=more
    need(all(sum(x['failure_count'])==0 for x in levels[:9]) and levels[9]['failure_count']==[0,42],'shortest')
    need(all(x['repaired_wrong']==[0,0]for x in levels),'repaired')
    need(h.calls-start==2*376*(2**(limit+1)-2),'physical steps')
    return dict(levels=levels,guard=[x/B**2 for x in allowance],calls=h.calls-start)
