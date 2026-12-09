"""Outward primal verification and global continuous-gain/causal-policy lower bounds."""
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import heapq
import json
from pathlib import Path
import sys
import numpy as np
from intervals import down,up,exp_point,sums
from model import Model


def pos_sum(x,axis,high):
    n=x.shape[axis];eps=np.finfo(float).eps
    assert np.min(x)>=0
    f=1+3*n*eps if high else 1-3*n*eps
    return (up if high else down)(np.sum(x,axis=axis)*f)


def exp_range(x,high):
    if abs(x).max()<=64:return exp_point(x)[int(high)]
    y=exp_range(x/2,high)
    return (up if high else down)(y*y)


def probs(z,s):
    x=z-z.max(1,keepdims=True)
    lo=exp_range(down(down(x)*s),False);hi=exp_range(up(up(x)*s),True)
    return np.maximum(0,down(lo/pos_sum(hi,1,True)[:,None])),np.minimum(1,up(hi/pos_sum(lo,1,False)[:,None]))


def phys(m,ids,target):
    left=np.arange(16*156)
    n=1 if target else len(ids)
    lo=np.zeros((len(left),n));hi=lo.copy()
    for k,scale in [('audio',32767),('image',255),('video',255)]:
        A=np.concatenate([v[k] for v in m.cases],axis=0).reshape(len(left),-1).astype(float)
        B=m.target[k].reshape(1,-1).astype(float) if target else A[ids]
        norms=(A*A).sum(1)[:,None]+(B*B).sum(1)[None,:]
        assert max(s.shape[1]*abs(s).max()**2 for s in (A,B))<2**50
        raw=norms-2*A@B.T
        assert np.min(raw)>=0
        v=raw/(A.shape[1]*scale**2)
        lo=down(lo+down(v));hi=up(hi+up(v))
    return np.maximum(0,lo),hi


def bands(d):
    return [(exp_range(down(-d[1]*up(c)),False),exp_range(up(-d[0]*down(c)),True))
            for c in (50.,50./9,.5)]


def joint_k(b,similarity,high):
    rd=up if high else down
    ans=0.
    for c,r in zip((50.,50./9,.5),b):
        u0=exp_point(down(-up(c)))[0];u1=exp_point(up(-down(c)))[1]
        base=u1 if high else u0
        w=rd(1-(u0 if high else u1))
        tm=[rd(base+rd(w*q)) for q in similarity]
        ans=rd(ans+rd(rd(r[int(high)]*tm[0])*tm[1]))
    return rd(ans/3)


def cross_probs(q,ref,high):
    a=[]
    for i in range(2):
        k=int(high);z=q[i][k]@ref[i][k].T
        eps=4*q[i][k].shape[1]*np.finfo(float).eps
        a.append(np.minimum(1,up(z*(1+eps))) if high else np.maximum(0,down(z*(1-eps))))
    return a


def masses(m,pi):
    out={}
    for j in range(16):
        for i,word in enumerate(m.words):
            events=m.records[j][i]['events'];h=();w=F(1,16)
            for a,b in zip(word,events):
                row=pi.get(json.dumps(h,separators=(',',':')),{'stop':2**48})
                w*=F(row.get(a,0),2**48)
                h+=((a,b),)
            row=pi.get(json.dumps(h,separators=(',',':')),{'stop':2**48})
            w*=F(row.get('stop',0),2**48)
            if w:out[j*156+i]=w
    assert sum(out.values())==1
    ids=np.array(sorted(out))
    w=np.array([float(out[k]) for k in ids])
    return ids,(np.maximum(0,down(w)),up(w))


def native_w(m,st,pi,high):
    rd=up if high else down;opp=down if high else up;V=[]
    for i,h in enumerate(m.hist):
        n=len(m.terminal[i])
        row=pi.get(m.hkeys[i],{'stop':2**48})
        total=0.
        for a,num in row.items():
            p=num/2**48
            if a=='stop':w=rd(sums(st[m.terminal[i]],0,high)/n)
            else:
                children=m.edges[i][('shared','image','audio','video','text').index(a)]
                z=0.
                for j in children:z=rd(z+rd(len(m.terminal[j])*V[j]))
                z=rd(z/n);w=rd(z/opp(1+opp(z/16)))
            total=rd(total+rd(w*p))
        V.append(total)
    return float(V[-1])


def price_min(m,lc):
    # Terminal costs may have either sign. Every arithmetic operation rounds outward.
    v=np.zeros(len(m.hist))
    for col in range(16):
        indices=m.pad[:,col];used=m.mask[:,col].astype(bool)
        v[used]=down(v[used]+lc[indices[used]])
    v=down(v/m.count)
    for d in (2,1,0):
        h=m.depths[d];x=v[m.child[h]]
        pair=np.where(m.child_n[h]>0,down(x*m.child_n[h]),0)
        q=down(down(pair[:,:,0]+pair[:,:,1])/m.count[h,None])
        v[h]=np.minimum(v[h],q.min(axis=1))
    return float(v[-1])


class Certificate:
    def __init__(self,m,s,pi,rho,eta):
        self.m=m;self.gain=s;self.pi=pi;self.rho=rho;self.eta=eta
        self.ids,self.weight=masses(m,pi)
        z=[x.reshape(16*156,-1) for x in m.heads];self.z=z
        self.pref=[probs(x[self.ids],s) for x in z]
        self.refbands=bands(phys(m,self.ids,False))
        self.tgtbands=bands(phys(m,[],True))
        self.depth=np.tile([len(w) for w in m.words],16)/16
        self.hrange=sum(np.maximum(0,up(x.max(1)-x.min(1))) for x in z)
        osc=up(m.stophi.max(2).ravel()-m.stoplo.min(2).ravel())
        H=up(self.hrange+1e-13)
        # |E c| restricted to a single physical atom. Popoviciu bounds Var(score).
        self.curv=up((osc*H**2/4+(3/8)*(osc*H/4)**2+2*eta*2*H**2/4)*(1+1e-12)+1e-14)
        p=[(a[0][self.ids],a[1][self.ids]) for a in [probs(x,s) for x in z]]
        sub=[(a[self.ids],b[self.ids]) for a,b in self.refbands]
        fl=joint_k(sub,cross_probs(p,self.pref,False),False)
        fu=joint_k(sub,cross_probs(p,self.pref,True),True)
        w0,w1=self.weight
        self.kk0=float(pos_sum(down(pos_sum(down(fl*w0[None,:]),1,False)*w0),0,False))
        self.kk1=float(pos_sum(up(pos_sum(up(fu*w1[None,:]),1,True)*w1),0,True))
        self.constant=float(down(down(1-self.kk1)-up(rho)))

    @lru_cache(maxsize=48)
    def values(self,s):
        p=[probs(x,s) for x in self.z]
        w0,w1=self.weight
        cl=joint_k(self.refbands,cross_probs(p,self.pref,False),False)
        ref=pos_sum(down(cl*w0[None,:]),1,False)
        ts=[[p[j][k][:,int(a),None] for j,a in enumerate(self.m.target['text'])] for k in (0,1)]
        t0=joint_k(self.tgtbands,ts[0],False)[:,0];t1=joint_k(self.tgtbands,ts[1],True)[:,0]
        # Point-only stop enclosure using the same positive two-head probability law.
        lp=[v[:,0] for v in ts[1]];cm=[np.maximum(0,down(1-v)) for v in lp]
        st=self.m.stoplo.reshape(-1,3)
        terms=[down(down(a*b)*st[:,i]) for a,b,i in ((lp[0],lp[1],0),(lp[0],cm[1],1),(cm[0],lp[1],1),(cm[0],cm[1],2))]
        stop=np.maximum(0,pos_sum(np.stack(terms,axis=1),1,False))
        descendant=down(stop/up(1+up(self.depth*stop)))
        val=down(descendant+down((2*self.eta)*down(ref-t1)))
        return val,t0,t1

    def primal(self):
        m=self.m;s=self.gain;w0,w1=self.weight
        wr=[native_w(m,m.stopped(s,s,h),self.pi,h) for h in (False,True)]
        _,tl,tu=self.values(s)
        u=float(up(up(1+self.kk1)-down(2*pos_sum(down(w0*tl[self.ids]),0,False))))
        l=float(down(down(1+self.kk0)-up(2*pos_sum(up(w1*tu[self.ids]),0,True))))
        assert u<=self.rho
        return {'gain':s,'W':wr,'R':[l,u],'positive_terminal_atoms':len(self.ids)}

    def bound(self,a,b):
        loss=up(self.curv*up((b-a)**2/8))
        ret=min(price_min(self.m,down(self.values(s)[0]-loss)) for s in (a,b))
        return float(down(ret+down(self.eta*self.constant)))

    def solve(self,primal,iterations=128):
        spans=[(self.bound(.5,2.),.5,2.)];trace=[]
        for k in range(iterations):
            lo,a,b=heapq.heappop(spans);c=(a+b)/2
            for d,e in [(a,c),(c,b)]:heapq.heappush(spans,(self.bound(d,e),d,e))
            if k in (0,7,31,63,127):trace.append([len(spans),spans[0][0]])
        return {'price_eta':self.eta,'selected_gain':self.gain,'global_W_lower':spans[0][0],
          'global_inverse_gap':float(up(primal['W'][1]-spans[0][0])),'progress':trace,
          'interval_partition':sorted(spans),'max_curvature':float(self.curv.max())}


def main(t,out):
    out.mkdir(exist_ok=False)
    m=Model(t/'run',t/'joint-head-control-v1/decoder-coordinates-v2','fit')
    search=t/'joint-head-control-v1/cap-search-source-v1/fit'
    old=json.loads((search/'RESULT.json').read_bytes())
    for k,v in old['best'].items():
        pi=json.loads((search/('POLICY-'+k+'.json')).read_bytes())
        c=Certificate(m,v['gain'],pi,float(k),float(v['eta']))
        primal=c.primal()
        print('verified primal',k,primal,flush=True)
        bound=c.solve(primal)
        assert bound['global_inverse_gap']>=0
        res={'primal':primal,'continuous_gain_and_all_history_bound':bound,'parent':hashlib.sha256((search/'RESULT.json').read_bytes()).hexdigest()}
        (out/(k+'.json')).write_text(json.dumps(res,indent=2)+'\n')
        print('whole interval',k,bound['global_W_lower'],bound['global_inverse_gap'],flush=True)


if __name__=='__main__':main(*(Path(z) for z in sys.argv[1:]))
