"""Post hoc diagnostic. Uniform observation strata plus conditional latent-state integration."""
from pathlib import Path
from math import comb,prod,sqrt
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
import r9_slice as sim
import r9_artifact as old
import r10_load as last
import r11_deploy as new
from r11_deploy import sha,need,c,f,fields,SELECT,live
SEED=int(sha(b'r11/strata/v1'+bytes.fromhex(new.PINS['r11_uniform.json']))[:8],16)
B=8192
REPS=4
def bucket(cc,r):
    offset=r-cc*(48-cc)//24
    return sum((offset>=i)for i in (-1,1,3))
def group_count(cc,g):
    need(0<cc<48,'interior')
    ans=0
    for changes in range(1,48):
        if bucket(cc,changes)!=g:continue
        for first in (0,1):
            pos=(changes+1+first)//2
            neg=changes+1-pos
            ans+=comb(cc-1,pos-1)*comb(48-cc-1,neg-1)
    return ans
def multiset(rng,n,width,count):
    x=np.full((n,width),-1,dtype='i1')
    x[:,:count]=1
    return rng.permuted(x,axis=1)
def draw(rng,cell):
    cc,g,q,z=cell
    total=group_count(cc,g)
    need(sum(group_count(cc,k)for k in range(4))==comb(48,cc)and total>0,'run count')
    head=np.empty((B,48),'i1')
    w=0
    while w<B:
        v=multiset(rng,2*B,48,cc)
        t=(v[:,:-1]!=v[:,1:]).sum(1)
        keep=v[bucket(cc,t)==g][:(B-w)]
        head[w:w+len(keep)]=keep
        w+=len(keep)
    end=q-z.bit_count()
    tail=multiset(rng,B,9,end)
    bits=np.broadcast_to(np.array([1 if z>>i&1 else -1 for i in range(6,-1,-1)],'i1'),(B,7))
    X=np.column_stack((head,tail,bits))
    return X,total*comb(9,end)
def masses(X):
    a=b=np.full(len(X),.5)
    for t,z in enumerate(X.T):
        h=.18 if t else 0.
        x,y=np.where(z<0,.8,.2),np.where(z>0,.8,.2)
        if t==63:hold=(x*a,y*b)
        a,b=x*((1-h)*a+h*b),y*((1-h)*b+h*a)
    return (a,b),hold
def main():
    rng=np.random.Generator(np.random.PCG64(SEED))
    _,child,_=sim.s.run.load()
    coeff=np.array(sim.s.run.patch.m.table(child))
    W=[old.load(child),last.load(child),new.field(child)]
    hot=[{k for k in live.decode(w)if k<f.BASES[96]}for w in W]
    selected=sorted(hot[0]^hot[2])
    need(len(selected)==28 and hot[1]^hot[2]==set(SELECT),'disjoint')
    raw=c.bits(f.origin()[-1])
    means=np.zeros((2,2,3));variance=np.zeros((2,2))
    control=0
    for i in selected:
        key=f.key(64,i)
        vote=[f.lift(64,raw,i)^(i in group)for group in hot]
        results=[]
        for r in range(REPS):
            X,size=draw(rng,key)
            pos=sim.s.batch.old.reference(X,coeff)>0
            neg=sim.s.batch.old.reference(-X,coeff)<0
            weight=size*(pos.astype(float)+neg.astype(float))*1e6
            if not r and pos.any():
                x=X[np.flatnonzero(pos)[0]].tolist()
                state=child.initial(),0
                for v in x:state=live.step(child,state,v)
                need(live.addresses(state[1],1)[2]==i,'bucket')
                need([live.query(child,state,w)for w in W]==[-1 if b else 1 for b in vote],'official')
                control+=1
            temp=np.zeros((2,2,3,B))
            for t,(a,b)in enumerate(masses(X)):
                for k,old_bit in enumerate(vote[:2]):
                    if old_bit==vote[2]:continue
                    repair=(b if old_bit else a)*weight
                    damage=(a if old_bit else b)*weight
                    temp[t,k]=repair-damage,repair,damage
            results.append(temp)
        values=np.concatenate(results,axis=3)
        means+=values.mean(axis=3)
        variance+=values[:,:,0,:].var(axis=2,ddof=1)/(B*REPS)
        print(i,control,file=sys.stderr,flush=True)
    rows={}
    for j,name in enumerate(('nominal','terminal_hold')):
        rows[name]={}
        for k,tag in enumerate(('vs_r9','vs_r10')):
            x,y,z=means[j,k]
            rows[name][tag]=dict(net_ppm=round(float(x),6),repair_ppm=round(float(y),6),
                 damage_ppm=round(float(z),6),estimated_se_ppm=round(sqrt(variance[j,k]),6))
    return dict(seed=SEED,per_address=B*REPS,strata=len(selected),paths=B*REPS*len(selected),
               official=control,results=rows)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
