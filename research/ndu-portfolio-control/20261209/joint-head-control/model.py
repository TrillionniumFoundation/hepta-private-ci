"""Conditional text integration and complete three-step history dynamic programming."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path

import numpy as np
from intervals import bounded_probabilities,down,exp_point,sums,target_probs,up

READ=lambda p:json.loads(p.read_bytes())
ACTIONS=('shared','image','audio','video','text')


def physical_distance(a,b):
    return sum(Fraction(int(np.square(a[k].astype(np.int64)-b[k].astype(np.int64)).sum()),a[k].size*d*d)
               for k,d in [('audio',32767),('image',255),('video',255)])


@lru_cache(maxsize=40000)
def kernel_bounds(d):
    ex=[]
    for c in (Fraction(50),Fraction(50,9),Fraction(1,2)):
        x=-d*c
        # Raw squared distance is <= 6+2. Force the exponent into the proved range
        # by halving, enclosing exp, then repeatedly squaring both positive ends.
        steps=0
        while abs(x)>63:
            x/=2
            steps+=1
        f=float(x)
        l=exp_point(down(f))[0];u=exp_point(up(f))[1]
        for _ in range(steps):l=down(l*l);u=up(u*u)
        ex.append((l,u))
    return down(sums(np.array([v[0] for v in ex]),0,False)/3),up(sums(np.array([v[1] for v in ex]),0,True)/3)


class Model:
    def __init__(self,root,logits,fold,*,continuation_utility=1/16):
        if not np.isfinite(continuation_utility) or continuation_utility < 0:
            raise ValueError("continuation_utility must be finite and nonnegative")
        self.continuation_utility = float(continuation_utility)
        self.words=[tuple(v) for v in READ(root/'words.json')]
        self.N=16
        self.L=156
        self.cases=[]
        self.records=[]
        groups=defaultdict(list)
        with np.load(root/'target.npz') as d:self.target={k:d[k] for k in d.files}
        for j in range(self.N):
            rec=READ(root/fold/f'seed-{j:02d}.json')['records']
            self.records.append(rec)
            with np.load(root/fold/f'seed-{j:02d}-observations.npz') as d:self.cases.append({k:d[k] for k in d.files})
            for i,w in enumerate(self.words):
                h=tuple(zip(w,rec[i]['events'],strict=True))
                groups[h].append(j*self.L+i)
        self.hist=sorted(groups,key=lambda h:(-len(h),h))
        self.ind={h:i for i,h in enumerate(self.hist)}
        self.terminal=[np.array(groups[h]) for h in self.hist]
        self.edges=[]
        for h in self.hist:
            choices=[]
            if len(h)<3:
                for a in ACTIONS:
                    children=[self.ind[k] for k in (h+((a,0),),h+((a,1),)) if k in self.ind]
                    assert sum(len(self.terminal[i]) for i in children)==len(groups[h])
                    choices.append(children)
            self.edges.append(choices)
        self.logits=np.load(logits/(fold+'.npz'))['logits']
        assert self.logits.shape==(16,156,80) and np.isfinite(self.logits).all()
        self.heads=np.split(self.logits,[63],axis=-1)
        self.deltas=[bounded_probabilities(z,int(t)) for z,t in zip(self.heads,self.target['text'],strict=True)]
        self.stoplo=np.zeros((16,156,3));self.stophi=np.zeros_like(self.stoplo)
        self.phys=[]
        for j,case in enumerate(self.cases):
            distances=[]
            for i,rec in enumerate(self.records[j]):
                d=physical_distance({k:v[i] for k,v in case.items()},self.target)
                fee=float(Fraction(190-rec['cost'],760))
                distances.append(float(d))
                for m in range(3):
                    k0,k1=kernel_bounds(d+m)
                    self.stoplo[j,i,m]=down(1/up(up(1+k1)+up(fee)))
                    self.stophi[j,i,m]=up(1/down(down(1+k0)+down(fee)))
            self.phys.append(distances)
        self.phys=np.array(self.phys)
        H=len(self.hist)
        self.count=np.array([len(v) for v in self.terminal])
        self.pad=np.zeros((H,self.N),dtype=int)
        self.mask=np.zeros_like(self.pad)
        self.child=np.zeros((H,5,2),dtype=int)
        self.child_n=np.zeros_like(self.child)
        for i,ids in enumerate(self.terminal):
            self.pad[i,:len(ids)]=ids
            self.mask[i,:len(ids)]=1
            for a,children in enumerate(self.edges[i]):
                for k,ch in enumerate(children):
                    self.child[i,a,k]=ch
                    self.child_n[i,a,k]=self.count[ch]
        self.depths=[np.array([i for i,h in enumerate(self.hist) if len(h)==k]) for k in range(4)]
        self.hkeys=[json.dumps(h,separators=(',',':')) for h in self.hist]



    def stopped(self,s,t,high):
        # Larger match probabilities decrease inverse value. Evaluate this corner
        # with outward arithmetic; the four branch probabilities are multiplied.
        i=0 if high else 1
        pa,pb=[target_probs(d,s,t)[i] for d in self.deltas]
        rounded=up if high else down
        ac=rounded(1-pa);bc=rounded(1-pb)
        c=self.stophi if high else self.stoplo
        v=[rounded(rounded(a*b)*c[:,:,k]) for a,b,k in ((pa,pb,0),(pa,bc,1),(ac,pb,1),(ac,bc,2))]
        return sums(np.stack(v,axis=2),2,high).ravel()


    def bellman(self,stop,high,table=None,word=None,allow_initial_stop=True):
        rd=up if high else down
        opp=down if high else up
        term=rd(sums(stop[self.pad]*self.mask,1,high)/self.count)
        v=term.copy()
        act=np.zeros(len(v),dtype=int)
        if table is not None:
            chosen=np.array([('stop',*ACTIONS).index(table.get(k,'stop')) for k in self.hkeys])
        for k in (2,1,0):
            ix=self.depths[k]
            pair=rd(v[self.child[ix]]*self.child_n[ix])
            # Padded zero child represents absent edge; do not outward-round it negative.
            pair=np.where(self.child_n[ix]>0,pair,0.)
            z=rd(rd(pair[:,:,0]+pair[:,:,1])/self.count[ix,None])
            q=rd(z/opp(1+opp(z*self.continuation_utility)))
            cand=np.concatenate([term[ix,None],q],axis=1)
            if table is not None:sel=chosen[ix]
            elif word is not None:sel=np.full(len(ix),1+ACTIONS.index(word[k]) if k<len(word) else 0)
            else:
                if k == 0 and not allow_initial_stop:
                    cand[:,0] = np.inf
                sel=cand.argmin(1)
            v[ix]=cand[np.arange(len(ix)),sel];act[ix]=sel
        choice={h:('stop',*ACTIONS)[a] for h,a in zip(self.hkeys,act)}
        return float(v[-1]),choice


    def risk(self,s,policy):
        # Plug-in exact categorical moments in binary64, plus no-EXP interval proof
        # below for deciding feasibility. Physical empirical atoms have mass 1/N.
        ids=[]
        for j in range(self.N):
            h=()
            while policy.get(json.dumps(h,separators=(',',':')),'stop')!='stop':
                a=policy[json.dumps(h,separators=(',',':'))];w=tuple(k for k,_ in h)+(a,)
                i=self.words.index(w);h+=((a,self.records[j][i]['events'][-1]),)
            ids.append(self.words.index(tuple(a for a,_ in h)))
        qlo=[];qhi=[]
        for z in self.heads:
            zz=z[np.arange(self.N),ids];zz=zz-zz.max(axis=1,keepdims=True)
            elo=exp_point(down(down(zz)*s))[0];ehi=exp_point(up(up(zz)*s))[1]
            qlo.append(down(elo/sums(ehi,1,True)[:,None]))
            qhi.append(up(ehi/sums(elo,1,False)[:,None]))
        def average(i,j):
            a={k:v[ids[i]] for k,v in self.cases[i].items()}
            b=self.target if j is None else {k:v[ids[j]] for k,v in self.cases[j].items()}
            d=physical_distance(a,b)
            ls=[];us=[]
            for l in range(2):
                if j is None:
                    ta=int(b['text'][l]);ls.append(qlo[l][i,ta]);us.append(qhi[l][i,ta])
                else:
                    ls.append(sums(down(qlo[l][i]*qlo[l][j]),0,False))
                    us.append(sums(up(qhi[l][i]*qhi[l][j]),0,True))
            def expectation(probs,high):
                rd=up if high else down
                pa,pb=probs
                x=rd(1-pa);y=rd(1-pb)
                ker=[kernel_bounds(d+m)[int(high)] for m in range(3)]
                terms=[rd(rd(p*q)*ker[k]) for p,q,k in ((pa,pb,0),(pa,y,1),(x,pb,1),(x,y,2))]
                return sums(np.array(terms),0,high)
            return expectation(np.clip(ls,0,1),False),expectation(np.clip(us,0,1),True)
        pp=[average(i,j) for i in range(self.N) for j in range(self.N)]
        pt=[average(i,None) for i in range(self.N)]
        # np.mean error includes all positive additions; divisors 256,16 are powers of 2.
        l=down(down(1+down(sums(np.array([x[0] for x in pp]),0,False)/256))-up(2*sums(np.array([x[1] for x in pt]),0,True)/16))
        u=up(up(1+up(sums(np.array([x[1] for x in pp]),0,True)/256))-down(2*sums(np.array([x[0] for x in pt]),0,False)/16))
        return [float(l),float(u)],ids
