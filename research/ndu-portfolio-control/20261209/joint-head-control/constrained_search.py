"""Numerical feasible joint proposals for binding risks, using analytic categorical moments."""
import json
from fractions import Fraction
from pathlib import Path
import sys

import numpy as np
from scipy.special import softmax
from constrained_by_fold import Relaxation,evaluate_behavior
from tree_model import TreeModel,canonical


class Law:
    def __init__(self,t,fold):
        m=self.m=TreeModel(t/'run',fold)
        z=np.load(t/'joint-head-control-v1/decoder-coordinates-v2'/(fold+'.npz'))['logits'].reshape(-1,80)
        self.z=(z[:,:63],z[:,63:])
        with np.load(t/'run/target.npz') as a:target={k:a[k] for k in a.files}
        self.token=target['text']
        n=len(z);d=np.zeros((n,n));dt=np.zeros(n)
        for k,s in [('image',255),('audio',32767),('video',255)]:
            X=np.concatenate([o[k] for o in m.observations]).reshape(n,-1).astype(float)
            y=target[k].ravel().astype(float)
            gram=X@X.T;norm=gram.diagonal()
            d+=(norm[:,None]+norm[None,:]-2*gram)/(X.shape[1]*s*s)
            dt+=np.sum((X-y)**2,axis=1)/(X.shape[1]*s*s)
        self.rates=np.array([50.,50/9,.5])
        self.Kphys=np.stack([np.exp(-r*d) for r in self.rates])
        self.d=dt
        kt=np.stack([np.exp(-(dt[:,None]+np.arange(3)[None,:])*r) for r in self.rates]).mean(0)
        self.kt=kt
        fee=np.array([(190-r['cost'])/760 for row in m.records for r in row])
        self.wstop=1/(1+kt+fee[:,None])

    def weighted(self,s):
        q=[softmax(s*z,axis=1) for z in self.z]
        p,b=[head[:,int(i)] for head,i in zip(q,self.token)]
        m=np.stack([p*b,p*(1-b)+(1-p)*b,(1-p)*(1-b)],axis=1)
        stop=(m*self.wstop).sum(1)
        target=(m*self.kt).sum(1)
        qs=[np.clip(a@a.T,0,1) for a in q]
        K=np.zeros_like(self.Kphys[0])
        for r,A in zip(self.rates,self.Kphys):
            u=np.exp(-r)
            K+=A*(u+(1-u)*qs[0])*(u+(1-u)*qs[1])/3
        return stop,target,K


class Relax(Relaxation):
    def __init__(self,law,s):
        self.m=m=law.m
        self.nwords=len(m.words)
        self.shape=(m.N,self.nwords)
        stop,self.target,self.K=law.weighted(s)
        self.stop=stop.reshape(self.shape)
        self.loss=np.zeros(self.shape)
        self.leaves={}
        bounds={};chords={}
        for h in m.depths:
            ids=np.asarray(m.cells[h])*self.nwords+m.index[tuple(a for a,b in h)]
            self.leaves[h]=ids
            terminal=stop[ids].mean()
            plo=[terminal];phi=[terminal]
            if len(h)<3:
                for a in m.actions:
                    edges=m.edges[h,a]
                    l=sum(float(p)*bounds[k][0] for k,p in edges)
                    u=sum(float(p)*bounds[k][1] for k,p in edges)
                    v=1/((1+l/16)*(1+u/16))
                    chords[h,a]=(v,l*u*v/16)
                    plo.append(l/(1+l/16));phi.append(u/(1+u/16))
            bounds[h]=(min(plo),max(phi))
        chain={(): (1.,0.)}
        for h in reversed(m.depths):
            v,c=chain[h]
            ids=self.leaves[h];self.loss.ravel()[ids]=c+v*stop[ids]
            if len(h)<3:
                for a in m.actions:
                    slope,off=chords[h,a]
                    for k,p in m.edges[h,a]:chain[k]=(v*slope,c+v*off)
        self.ids=[];self.columns=[];self.means=[];self.linear=[];self.mt=[];self.keys={};self.gram=np.zeros((0,0))


def solve_gain(law,s,out):
    rel=Relax(law,s);m=law.m
    ids=np.arange(m.N)*rel.nwords
    static=[(j,)*m.N for j in range(rel.nwords)]
    def risk(t):
        v=ids+np.array(t)
        return 1-2*rel.target[v].mean()+rel.K[np.ix_(v,v)].mean()
    rel.register(min(static,key=risk));rel.register(rel.lmo(rel.loss.ravel())[1])
    initial=np.zeros(len(rel.ids));initial[0]=1
    w,tr=rel.search(initial,limit=90)
    rm=rel.risk(np.pad(w,(0,len(rel.ids)-len(w))))
    ans={'gain':s,'numeric_min_risk_upper':rm,'numeric_min_risk_lower':max(x['lower'] for x in tr),'caps':{}}
    for rho in (.65,.70):
        if rm>=rho-1e-8:continue
        u,trace=rel.search(w,rho-1e-8,limit=100)
        pi,columns=rel.strategy(u)
        value=evaluate_behavior(rel,pi)
        assert value['R']<=rho+3e-11
        lo=max(z['lower']-z['eta']*1e-8 for z in trace)
        ans['caps'][str(rho)]={'U':value['U'],'W':value['W'],'R':value['R'],'cost':value['mean_credits'],
          'numeric_fixed_gain_lower':lo,'eta':trace[-1]['eta'],'columns':[{'units':n,'ids':rel.ids[k]} for k,n in columns],
          'policy':{canonical(h):a for h,a in pi.items()}}
    path=out/(f'{s:.12f}.json')
    path.write_text(json.dumps(ans,sort_keys=True)+'\n')
    print(s,rm,{k:[v['U'],v['R']] for k,v in ans['caps'].items()},flush=True)
    return ans


def main(t,out):
    out.mkdir(exist_ok=False);law=Law(t,'fit')
    # Deterministic grid with four local refinements around each current best.
    vals={};levels=[[.5,.6875,.875,1.,1.0625,1.25,1.4375,1.625,1.8125,2.]]
    for iteration in range(5):
        for s in levels[-1]:
            if s not in vals:vals[s]=solve_gain(law,s,out)
        best={k:min((s for s in vals if k in vals[s]['caps']),key=lambda s:vals[s]['caps'][k]['W']) for k in ('0.65','0.7') if any(k in v['caps'] for v in vals.values())}
        ordered=sorted(vals);points=set()
        for s in best.values():
            i=ordered.index(s)
            if i:points.add((s+ordered[i-1])/2)
            if i+1<len(ordered):points.add((s+ordered[i+1])/2)
        levels.append(sorted(points))
    result={'status':'numerical candidates, independent interval certificate required','gains':sorted(vals),'best':{}}
    for k,s in best.items():
        b=vals[s]['caps'][k];result['best'][k]={'gain':s,**{q:v for q,v in b.items() if q!='policy'}}
        (out/('POLICY-'+k+'.json')).write_text(json.dumps(b['policy'],sort_keys=True)+'\n')
    (out/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main(*(Path(z) for z in sys.argv[1:]))
