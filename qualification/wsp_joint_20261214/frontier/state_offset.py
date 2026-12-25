"""Exhaust all pairs of state-dependent opportunity costs in a quantized policy.
The remaining-one intercept is always zero. The data supply historical inputs only.
"""
from pathlib import Path
import json
import sys
from joint import score_scalar
import numpy as np
from sweep import load,SCALE
from offset_panels import data,path,evaluate


def features(s,key,reference):
    # Comparison levels use only the initial Y fit block. No settlement fields.
    ids=s[key+'_ix']
    code=s[key+'_code']
    z=s[key+'_post']
    variables=dict(age=s[key+'_age'],spread=s[key+'_cost'],belief_low=z[:,0],belief_high=z[:,2])
    tags=dict(no_state=ids<0,first_side=code%2,reset=code//2,late_slot=ids%4>=2)
    for k,v in variables.items():
        if reference is None: continue
        tags[k]=v>reference[k]
    if reference is None:
        return {k:np.median(v[ids<120]) for k,v in variables.items()}
    out={}
    for k,v in tags.items():
        x=np.zeros(len(s[key+'_t']),dtype='i1')
        x[ids]=v
        assert np.isin(x,[0,1]).all()
        out[k]=x.reshape(-1,4)
    return out


class Block:
    def __init__(self,q,y,state):
        self.q=np.rint(q*SCALE)
        self.y=y
        self.n=len(q)
        self.tags=state
        self.cut=-self.q[:,:,1,:].max(-1)
        self.direction=1-2*self.q.argmax(-1)
        assert self.n>0

    def plans(self,name,grid):
        bit=self.tags[name]
        rights=np.full((len(grid),self.n),2)
        actions=np.zeros((len(grid),self.n,4),dtype='i1')
        for t in range(4):
            rr=np.maximum(rights-1,0)
            side=self.direction[np.arange(self.n),t,rr]
            activate=(rights==2)&(grid[:,bit[:,t]]>self.cut[:,t])
            use=activate|((rights==1)&(self.q[:,t,0].max(-1)>0))
            actions[:,:,t]=np.where(use,side,0)
            rights-=use
        return actions

    def score(self,name,grid):
        action=self.plans(name,grid)
        z=evaluate(action,self.y).sum(2)
        good=((z[:,:,3]==0)&(z[:,:,0]>0)&(z[:,:,1]>0)).all(1)
        return action,z,good


def domain(blocks,name):
    r=[]
    for j in [0,1]:
        x=np.concatenate([b.cut[(b.tags[name]==j)&np.isfinite(b.cut)] for b in blocks])
        r.append(np.unique(np.r_[0,x,x+1].astype('i8')))
    return np.stack(np.meshgrid(*r,indexing='ij'),axis=-1).reshape(-1,2)


def chunks(grid):
    for k in range(0,len(grid),512): yield grid[k:k+512]


def choose(c,name):
    best=None
    seen=set()
    for g in chunks(domain([c],name)):
        acts,z,ok=c.score(name,g)
        for j in np.flatnonzero(ok):
            seen.add(acts[j].tobytes())
            key=(z[j,:,1].min(),z[j,:,0].min(),-abs(g[j,0]-g[j,1]),-abs(g[j]).sum(),-g[j,0],-g[j,1])
            if best is None or key>best[0]: best=(key,g[j].copy())
    return len(seen),best[1] if best else None


def inspect(blocks,name):
    c=blocks['C']
    count,w=choose(c,name)
    assert w is not None
    selected={}
    for k,b in blocks.items():
        x,z,ok=b.score(name,w[None])
        selected[k]=dict(passes=int(((z[0,:,3]==0)&(z[0,:,0]>0)&(z[0,:,1]>0)).sum()),
             calls=int((x==1).sum()),puts=int((x==-1).sum()),worst_ndu=float(z[0,:,1].min()),
             worst_cash_observed=float(z[0,:,0].min()),max_holes=int(z[0,:,3].max()))
    complete=domain(blocks.values(),name)
    # Cache only whether the induced C action string passes. This avoids
    # scoring the same string many times when extending to all other clocks.
    cgrid=domain([c],name)
    passed=set()
    for g in chunks(cgrid):
        x,z,ok=c.score(name,g)
        passed.update(row.tobytes() for row in x[ok])
    assert len(passed)==count
    joint=set()
    panel_tally={k:set() for k in ['W','X','Z']}
    together=set()
    for g in chunks(complete):
        x=c.plans(name,g)
        good=np.array([v.tobytes() in passed for v in x])
        if not good.any(): continue
        h=g[good]
        xf,z,ok=blocks['F'].score(name,h)
        if not ok.any(): continue
        pair=[a.tobytes()+b.tobytes() for a,b in zip(x[good][ok],xf[ok])]
        joint.update(pair)
        allowed=np.ones(len(pair),bool)
        for k in panel_tally:
            _,_,p=blocks[k].score(name,h[ok])
            panel_tally[k].update(v for v,q in zip(pair,p) if q)
            allowed&=p
        together.update(v for v,q in zip(pair,allowed) if q)
    return dict(C_paths=count,C_selected=w.tolist(),selected=selected,representative_points=len(complete),
               CF_positive_paths=len(joint),CF_extendible={k:len(v) for k,v in panel_tally.items()},
               CF_joint_all_clocks=len(together))


def independent(blocks):
    rng=np.random.default_rng(192026)
    checks=0
    comparisons=0
    for name in blocks['C'].tags:
        for key,b in blocks.items():
            grid=rng.integers(-10**7,10**7,size=(20,2))
            for i in range(2):
                cuts=b.cut[(b.tags[name]==i)&np.isfinite(b.cut)]
                if len(cuts):
                    grid[:10,i]=rng.choice(cuts,size=10)
                    grid[10:,i]=grid[:10,i]+1
            plans,v,_=b.score(name,grid)
            for w,pattern,score in zip(grid,plans,v):
                move=[]
                for row,labels in zip(b.q,b.tags[name]):
                    left=2
                    for pair,bit in zip(row,labels):
                        u=0
                        if left:
                            offset=int(w[bit]) if left==2 else 0
                            a,c=pair[left-1]
                            if max(a,c)+offset>0:
                                u=1 if a>=c else -1
                        move.append(u)
                        left-=abs(u)
                assert np.array_equal(pattern.ravel(),move)
                if key in ('C','F'):
                    z=np.asarray(score_scalar(move,b.y.reshape(120,3,2))).sum(1)
                    np.testing.assert_allclose(z,score,rtol=0,atol=1e-10)
                    comparisons+=1
                checks+=1
    return dict(scalar_paths=checks,payment_panels=comparisons)


def run(root):
    m=load(root)
    s=dict(np.load(root/'control/sample.npz',allow_pickle=False))
    s['Y_z']=m['logits']
    s['Y_cost']=m['cost']-.1
    reference=features(s,'Y',None)
    blocks={}
    for k in ['Y','W','X','Z']:
        d,q,y=data(s,k)
        bits=features(s,k,reference)
        if k=='Y':
            for j,n in enumerate(['C','F'],1):
                mask=slice(30*j,30*j+30)
                blocks[n]=Block(q[mask],y[mask],{k:v[mask] for k,v in bits.items()})
        else: blocks[k]=Block(q,y,bits)
    control=np.array([[-730286,-730286],[0,0],[-90000000,-90000000]])
    for block in blocks.values():
        baseline=path(block.q,control[:,0])
        for name in block.tags:
            np.testing.assert_array_equal(block.plans(name,control),baseline)
    tests=independent(blocks)
    r={name:inspect(blocks,name) for name in blocks['C'].tags}
    assert r['no_state']['CF_positive_paths']==1
    return dict(validation=tests,scale=SCALE,reference='median of 116 initial Y observations',arms=r)


if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
