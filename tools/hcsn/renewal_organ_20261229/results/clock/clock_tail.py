"""Edit the integer comparison layer of guard v2. The static mass pair also encodes the count."""
from math import comb
from pathlib import Path
import numpy as np,json
from guard_check import reopen,SEAL2,consume,compare,Engine
from clock_conditional import DYNAMIC,histogram,evidence
from clock_draw import save,sha
from clock_guard import batch
from clock_live import Live
from clock_bayes import _masses,_integer,decide
from mass_live import MassLive,PROGRAM
from clock_apply import native_cells
from hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep

LEVEL=512
def require(ok,why):
    if not ok:raise ValueError(why)
def generate():
    # The sign mirror makes the minority-count coordinate sufficient.
    bank={}
    for n in (32,96):
        p,m=histogram(n)
        q=[]
        for j in range(n//2):
            z=sum(p[j][i]for i in DYNAMIC)
            require(z==sum(m[n-j][i]for i in DYNAMIC),'mirror')
            q.append(LEVEL*z//comb(n,j))
        bank[str(n)]=q
    return dict(j=3,parent=SEAL2,version='exchangeable-conditional-terminal-v1',
        minority_thresholds=bank,mass_program=PROGRAM,level=LEVEL,dynamic=list(DYNAMIC),
        sources={k:sha(Path(__file__).with_name(k).read_bytes())for k in
        ('clock_tail.py','clock_conditional.py','clock_guard.py','guard_check.py','clock_bayes.py',
         'mass_live.py','mass_asm.py','clock_live.py')})
def emit(d):save(d,'proposal3.json',generate())
def load(path,pin):
    b=path.read_bytes()
    require(sha(b)==pin and json.loads(b)==generate(),'field drift')
    return {int(k):tuple(v)for k,v in json.loads(b)['minority_thresholds'].items()}
def count(n,p,m):
    # Static slot 3 has no transition hazard and reliability 4/5.
    a=p[3].bit_length()-1
    k=(a-7*n)//2
    require(n in (32,96) and 0<=k<=n and p[3]==1<<(7*n+2*k) and m[3]==1<<(9*n-2*k),'static code')
    return k
def terminal(base,fee,p,m,n,bank,engine=None):
    """Return previous terminal or its opposite. Strict comparison. No dependence on other samples."""
    k=count(n,p,m)
    require(base in (-1,1) and fee in (8,16),'ports')
    if base*(2*k-n)<=0:return base
    r,s=(m,p)if base>0 else(p,m)
    minority=tuple(r[i]for i in DYNAMIC)+(0,0,0)
    cutoff=bank[n][min(k,n-k)]
    if engine is not None:
        opp=engine.gather(r)
        same=engine.gather(s)
        value=engine.gather(minority)
        eligible=engine.score(opp,same,0,0,64,fee,0)[0]>0
        strong=engine.score(value,cutoff,0,0,1,0,0)[0]>0
    else:
        eligible=64*(sum(r)-sum(s))>fee*sum(s)
        strong=sum(minority)>cutoff
    return -base if eligible and strong else base
def select(x,cells,contract,bank):
    scores,act,v=batch(x,cells,contract)
    prev=scores['edited'].astype('i1')
    parent=np.where(scores['parent']>0,1,-1)
    fee=8+8*np.all(parent[:,None]*act[:,:,1]>0,axis=1)
    p,m=_masses(x)
    E=evidence(x,p,m,'minor')
    offered=(prev*x.sum(1)>0)&(E>=LEVEL*(1-1e-8))
    edited=prev.copy()
    # Require an exact integer decision for every eligible observation, even far from a boundary.
    for i in np.flatnonzero(offered):
        u,v=_integer(x[i])
        require(count(x.shape[1],u,v)==int((x[i]>0).sum()),'count')
        edited[i]=terminal(int(prev[i]),int(fee[i]),u,v,x.shape[1],bank)
    all_pred=np.column_stack([prev,edited,parent,scores['no_static'],scores['ewma_safe'],
                          scores['unknown_bayes'],decide(x),scores['majority']])
    audit=np.minimum(abs(scores['parent']),abs(act[:,:,1]).min(1))
    return np.where(all_pred>0,1,-1).astype('i1'),audit,int(offered.sum()),int(np.sum(abs(E/LEVEL-1)<1.e-8))
def verify(xs,cells,c,bank,build,engine):
    blocks=[x for x,y in xs]
    base=compare(blocks,cells,c,build,engine)
    hc=native_cells(cells)
    native=NativeAffineStep(build)
    s0=engine.steps;c0=engine.calls
    changes=0;tested=0
    for x,y in xs:
        for row,(old,new)in zip(x,y,strict=True):
            prev,_,_,b=consume(row,hc,c,native,engine)
            z=MassLive.restore_trusted(b,engine)
            p,m=z.weights()
            require(prev['edited']==old and (list(p),list(m))==_integer(row),'mass identity')
            fee=int(prev['fee'])
            a=terminal(int(old),fee,p,m,len(row),bank,engine)
            require(new==a==terminal(int(old),fee,p,m,len(row),bank),'cold and live')
            require(count(len(row),p,m)==int((row>0).sum()),'count identity')
            changes+=int(new!=old);tested+=1
    return dict(base=base,n=tested,changes=changes,steps=engine.steps-s0,calls=engine.calls-c0,
                native_scalar_calls=native.calls)
def smoke(d,proposal,build,deps):
    cells,c=reopen(proposal,SEAL2)
    field=generate()
    bank={int(k):tuple(v)for k,v in field['minority_thresholds'].items()}
    engine=Engine(deps)
    tested=[]
    for n in (32,96):
        x=np.array([[1]*(n-i)+[-1]*i for i in range(n+1)],dtype='i1')
        xs=np.vstack((x,-x))
        y,*_=select(xs,cells,c,bank)
        ix=np.unique(np.r_[0,1,n//4,n//2,n, np.flatnonzero(y[:,0]!=y[:,1])[:3]])
        tested.append((xs[ix],y[ix,:2]))
        for i,row in enumerate(xs):
            p,m=_integer(row)
            require(count(n,p,m)==int((row>0).sum()),'encoder')
            for old in (-1,1):
                for fee in (8,16):
                    require(terminal(old,fee,p,m,n,bank,engine)==terminal(old,fee,p,m,n,bank),'hia')
    for t in (*bank[32],*bank[96]):
        for k in (-1,0,1):
            require(engine.score(t+k,t,0,0,1,0,0)[0]==k,'strict inequality')
    save(d,'tail_smoke.json',dict(maxbits=max(x.bit_length()for v in bank.values()for x in v),
          slots=sum(map(len,bank.values())),counts=260,decisions=1040,boundaries=192,
          verified=verify(tested,cells,c,bank,build,engine)))
