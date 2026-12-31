"""Dual-reference bit editing. Deterministic mathematical tests, isolated controller only."""
from pathlib import Path
from fractions import Fraction as F
import json,sys,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_preserve as p
import r6_joint as j
import r6_h as h
import r5_robust as robust
import r5_frontier as f
import r4_exact as r
from r4_verify import out
N=r.DEN
S=10**9
ROOT='50d6459ea4d3e62c39cabd1be33cd0a487752ac71c4b20a51329ea0d84e761ba'
CORE='ee3f07b90db06c2103d0c26b92d99b7c65950f32dac6a2692aca27778b14ab7b'
REFERENCE='63d66a84c3724647b62e382c83ce8bc7ed467259c2f16c5d328505e33bf151f1'
def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def initial():
    payload=(HERE/'r6_checked.json').read_bytes()
    need(sha(payload)=='b4f978dbd328a6ac2819cd494aa953a038635e8266f3db9c16f84e0724b3e8b3','seed package')
    w=bytes.fromhex(json.loads(payload)['fast']['u8_hex'])
    need(sha(w)==ROOT,'seed head')
    return w
def bits(W):
    need(type(W) is bytes and len(W)==6664,'readout bytes')
    return [(W[k//8]>>(k%8))&1 for k in range(f.SIZE)]
def edits(a,b):
    return [i for i,(x,y) in enumerate(zip(bits(a),bits(b))) if x!=y]
def apply(W,idx):
    bits(W)
    need(tuple(idx)==tuple(sorted(set(idx)))and all(type(j)is int and 0<=j<f.SIZE for j in idx),'sorted distinct indices')
    a=bytearray(W)
    for i in idx:a[i//8]^=1<<(i%8)
    return bytes(a)
def scaled(a):
    return (a.numerator*N+a.denominator-1)//a.denominator
def summarize(X,W):
    rows=[]
    for law,data in zip(r.LAWS,X):
        z=j.stats(data,law[1],W)
        margin=robust.solve(z,law[1],law[2],law[3],int(law[0]in('static','long')),True)
        rows.append(dict(net=z['net'],old=z['old'],absolute=z['absolute'],
            conditional=z['conditional'],damage=z['damage'],repair=z['repair'],ordinary=margin))
    return rows
class Case:
    def __init__(self):
        if not __debug__:raise RuntimeError('assertions required')
        name,old,new=p.cases()[0]
        need(name=='fast','case')
        s=j.status(old,new,8)
        self.X=[j.mass(law,s,8)for law in r.LAWS]
        self.short=[self.X[i] for i in (0,1,2,4)]
        self.Y=h.data(new,8)
    def constraint(self,W,ppm,slack=20):
        # Return exact integer A x >= b, plus context for regrading.
        bit=bits(W)
        W0,base,G,D,O,U=p.rows(self.short)
        M=[[(-v if b else v)for v,b in zip(row,bit)] for row in W0]
        net=[];harm=[]
        for (Y,u,_),o in zip(self.short,O):
            repair=sum(c if flip else b for flip,(a,b,c,d)in zip(bit,Y))
            damage=sum(d if flip else a for flip,(a,b,c,d)in zip(bit,Y))
            net.append(repair-damage-u);harm.append(damage+u)
        goals=[max(56650000,50000000+4420*ppm),max(30000,4226*ppm),
               max(30000,2654*ppm),max(300000,3808*ppm)]
        reserve=[1190,2943,1809,2476]
        b=[scaled(F(g,S))-a for g,a in zip(goals,net)]
        b+=[l+scaled(F(k*ppm,S)-F(o,100*N))for l,o,k in zip(harm,O,reserve)]
        improvements=[];damages=[];prev=[]
        for (X,_) in self.Y:
            R,L,U0,V=X
            improvements.append([l-x-u if flip else x-l-v for flip,x,l,u,v in zip(bit,R,L,U0,V)])
            damages.append([-(x+u if flip else l+v)for flip,x,l,u,v in zip(bit,R,L,U0,V)])
            prev.append(sum(x if flip else l for flip,x,l in zip(bit,R,L)))
        M.extend(improvements);M.extend(damages);M.append([sum(row)for row in zip(*improvements)])
        b.extend(scaled(F(t,10**6))for t in (1,1-slack,1,1))
        b.extend(scaled(-F(a,1000*N))for a in prev)
        b.append(scaled(F(4,10**6)))
        return M,b
    def previous(self,W,new):
        B=bits(W);dx=edits(W,new)
        ans=[]
        for (R,L,U,V),_ in self.Y:
            hit=sum(x if b else y for b,x,y in zip(B,R,L))
            wrong=sum(y if b else x for b,x,y in zip(B,R,L))
            good=sum(L[i]if B[i]else R[i]for i in dx)
            lost=sum(R[i]if B[i]else L[i]for i in dx)
            gift=sum(V[i]if B[i]else U[i]for i in dx)
            risk=sum(U[i]if B[i]else V[i]for i in dx)
            ans.append(dict(net=out((F(good-lost-risk,N),F(good+gift-lost,N))),
                old=out((F(hit,N),F(N-wrong,N))),conditional=out((F(lost,N-wrong),F(lost+risk,hit)))))
        return ans
    def validate(self,W,new,ppm,slack=20,contract=None):
        M,b=self.constraint(W,ppm,slack)if contract is None else contract
        idx=edits(W,new)
        need(len(idx)>0,'empty update')
        margins=[sum(row[i]for i in idx)-v for row,v in zip(M,b)]
        need(min(margins)>=0,'linear guard')
        post=summarize(self.X,new)
        need(min(z['ordinary'][0]for z in post)>=ppm and post[0]['absolute'][0]>=810000000,'rate guard')
        prev=self.previous(W,new)
        need(all(z['conditional'][1]<=1000000 for z in prev),'previous harm')
        need(all(z['net'][0]>=k*1000 for z,k in zip(prev,(1,1-slack,1,1))),'previous gains')
        return dict(original=post,previous=prev,flips=idx,before=sha(W),after=sha(new),ppm=ppm,
             summed_gain_floor=4000,least_linear_margin_numerator=str(min(margins)))
def dual(M,b,w):
    need(len(w)==len(b) and min(w)>=0 and all(type(v)is int for v in w),'nonnegative rational multiplier')
    rhs=sum(a*y for a,y in zip(b,w))
    values=sorted((v for v in f.project(M,w)if v>0),reverse=True)
    s=0;k=0;last=None
    while s<rhs and k<len(values):
        last=s;s+=values[k];k+=1
    return dict(multipliers=w,needed=str(rhs),support=str(s),support_before=str(last),
        lower_bound=k if s>=rhs else None,infeasible=s<rhs)
