"""Chronological, one exercise per unique hour. No row data or weights exported."""
import os,hashlib,csv,json,itertools
from pathlib import Path
from types import SimpleNamespace as NS
from collections import defaultdict,Counter
for v in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[v]='1'
import numpy as np
if not __debug__:raise SystemExit('enable Python assertions')
D=Path(__file__).resolve().parent
PIN='d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a'
H=3600000
G=15/16
S=np.array([1,-1])
ALGO='AYWXZ'
def sha(s):return hashlib.sha256(s).hexdigest()
def dump(k,x):
    def conv(v):return v.tolist() if isinstance(v,np.ndarray) else v.item()
    (D/k).write_text(json.dumps(x,indent=2,allow_nan=False,default=conv)+'\n')
def csvout(k,x):
    with (D/k).open('w',newline='')as f:
        w=csv.DictWriter(f,x[0]);w.writeheader();w.writerows(x)
def source():
    p=Path(os.environ.get('HEPTA_ARCHIVE_ROOT','.'))/'R13/control/sample.npz'
    assert sha(p.read_bytes())==PIN
    return dict(np.load(p,allow_pickle=False))

def scheduled(s,tags):
    candidates=defaultdict(list)
    for k in tags:
        t=s[k+'_t'].reshape(-1,4)
        assert np.all(t[:,1:]-t[:,:-1]==900000) and np.all(t//H==t[:,:1]//H)
        for j,dt in enumerate(t[:,0]):
            h,o=divmod(int(dt),H)
            key=sha(f'first-r17/{h}/{o}'.encode())
            candidates[h].append((key,k,j,o))
    return candidates

def choose(tab,order=None):
    out=[]
    for h,rows in sorted(tab.items()):
        assert len({r[3] for r in rows})==len(rows)
        f=None if order is None else lambda row:order.index(row[1])
        _,tag,j,o=min(rows,key=f)
        out.append((h,tag,j,o))
    return out

def collect(s,picks,unique=True):
    # A selected clock is never replaced, even with no inputs or settlements.
    n=len(picks);shape=n,4
    t=np.zeros(shape,'i8');cost=np.full(shape,np.nan);age=cost.copy()
    y=np.zeros((*shape,3,2))
    for k in set(r[1] for r in picks):
        ii,jj=zip(*[(i,r[2])for i,r in enumerate(picks) if r[1]==k])
        i,j=np.array(ii),np.array(jj)
        t[i]=s[k+'_t'].reshape(-1,4)[j];y[i]=s[k+'_pay'].reshape(-1,4,3,2)[j]
        for attr,a in [('age',age),('cost',cost)]:
            c=np.full(len(s[k+'_t']),np.nan);c[s[k+'_ix']]=s[k+'_'+attr]
            a[i]=c.reshape(-1,4)[j]
    ok=np.isfinite(cost)
    assert np.array_equal(ok,np.isfinite(age))
    assert (age[ok]>=0).all() and (age[ok]<=5000).all() and (cost[ok]>0).all()
    if unique:
        assert np.all(np.diff(t[:,0]//H)>0)
        assert np.min(np.diff(t.ravel()))>311000
    assert np.array_equal(np.isfinite(y[:,:,:,0]),np.isfinite(y[:,:,:,1]))
    assert np.nanmin(y[:,:,:,1])>=0
    return NS(n=n,t=t,day=t[:,0]//(24*H),ok=ok,cost=cost,age=age,y=y,picks=picks)

def summary(b):
    return dict(hours=b.n,dates=len(set(b.day)),counts=dict(Counter(k+str(o)for h,k,j,o in b.picks)),
                inputs=b.ok.sum(),no_input=(~b.ok.any(1)).sum(),valid_mid=(b.ok&np.isfinite(b.y[:,:,1,0])).sum())

def basis(b):
    theta=b.t%(H*24)*(2*np.pi/(24*H));slot=np.tile(np.arange(4),(b.n,1))*np.pi/2
    X=np.stack([np.cos(theta),np.sin(theta),np.cos(2*theta),np.sin(2*theta),
                np.cos(slot),np.sin(slot),b.cost,np.log1p(b.age)],axis=2)
    return X

def design(b,name,center,scale):
    X=((basis(b)-center)/scale).clip(-4,4)
    if name=='clock':X[:,:,6:]=0
    if name=='liquidity':X[:,:,:6]=0
    X[~b.ok]=0
    return np.concatenate((X,b.ok[:,:,None]),axis=2)
def fit(T,name):
    x=basis(T)[T.ok];mu=x.mean(0);scale=x.std(0).clip(.01)
    X=design(T,name,mu,scale)
    price=T.y[:,:,1][T.ok]
    Y=np.nan_to_num((price[:,:1]*S-price[:,1:]-.1).clip(-4,4),nan=-4.)
    A=X[T.ok][:,:-1];U=A-A.mean(0);V=Y-Y.mean(0)
    reg=.5*len(U);L=U.T@U+reg*np.eye(U.shape[1])
    d=np.linalg.solve(L,U.T@V);g=np.zeros_like(d)
    rate=1/np.linalg.eigvalsh(L)[-1]
    for _ in range(512):g-=rate*(U.T@(U@g-V)+reg*g)
    build=lambda w:np.vstack([w,Y.mean(0)-A.mean(0)@w]).astype('<f4')
    w=build(d);grad=build(g)
    assert np.array_equal(w,grad)
    v=0.;wait=np.zeros(4);q=(X@w).max(2)
    for t in (3,2,1,0):
        wait[t]=G*v
        v=np.where(T.ok[:,t],np.maximum(q[:,t],wait[t]),wait[t]).mean()
    return NS(name=name,mu=mu,scale=scale,w=w,wait=wait,err=float(np.max(abs(d-g))),
              spread=np.median(T.cost[T.ok]),age=np.median(T.age[T.ok]))

def pick(mask):
    # Prefix-only first arrival. Future True flags cannot change earlier actions.
    return mask & (mask.cumsum(1)==1)
def decide(b,model):
    out=design(b,model.name,model.mu,model.scale)@model.w
    side=S[out.argmax(2)]
    timing={'first':pick(b.ok),
            'liquid':pick(b.ok&(b.age<=model.age)&(b.cost<=model.spread)),
            'stop':pick(b.ok&(out.max(2)>model.wait))}
    return side,timing
def utility(x):return x.clip(-4,4)
def timing_choices(b,sig,ii=1,fee=.1):
    # Hindsight choices on priced opportunities; can decline for zero.
    g,c=b.y[:,:,ii].transpose(2,0,1)
    for label,s in [('best_time_fitted',sig),('best_time_side',np.where(g>=0,1,-1))]:
        value=np.where(b.ok&np.isfinite(g),utility(s*g-c-fee)*G**np.arange(4),-np.inf)
        k=np.c_[np.zeros(b.n),value].argmax(1)
        yield label,s*(np.arange(1,5)==k[:,None])
def evaluate(b,act,lag=1,fee=.1):
    g,c=b.y[:,:,lag].transpose(2,0,1)
    m=act!=0;assert m.sum(1).max()<=1 and not m[~b.ok].any()
    known=m&np.isfinite(g);holes=m&~known
    gross=np.where(known,g*act,0.);cost=np.where(known,c,0.);fees=fee*known
    net=gross-cost-fees;discount=G**np.arange(4)
    clipped=utility(net);real=clipped*discount;missing=4*holes*discount
    collapse=lambda x:x.sum(1)
    return {key:collapse(v)for key,v in dict(call=act>0,put=act<0,holes=holes,paid=known,
          gross=gross,opportunity=abs(gross),right_mass=gross.clip(0),spread=cost,fee=fees,cash=net,
          clipping=clipped-net,discounting=real-clipped,lower=real-missing,upper=real+missing).items()}

def reduce(d,ix=None):
    v={k:x if ix is None else x[ix] for k,x in d.items()};n=len(v['call'])
    r={k:y.sum() for k,y in v.items()}
    r['lower']/=n;r['upper']/=n
    r['w_accuracy']=r['right_mass']/r['opportunity'] if r['opportunity']>0 else ''
    r['w_breakeven']=.5*(1+(r['spread']+r['fee'])/r['opportunity']) if r['opportunity']>0 else ''
    r['hours']=n
    return r
def robust(b,d):
    days=np.unique(b.day);answer=[]
    for n in (0,1,2):
        groups=[np.ones(len(b.day),bool)] if n==0 else [~np.isin(b.day,j)for j in itertools.combinations(days,n)]
        valid=np.stack(groups,axis=0)
        vals=lambda key:valid@d[key]
        l=vals('lower')/valid.sum(1);u=vals('upper')/valid.sum(1)
        answer.append(dict(deleted=n,count=len(groups),min_cash=vals('cash').min(),max_cash=vals('cash').max(),
                      min_lower=l.min(),max_upper=u.max(),passes=((vals('holes')==0)&(vals('cash')>0)&(l>0)).sum()))
    return answer

def diagnostics(b,mask,sig):
    g=b.y[:,:,1,0]
    return {'fitted':mask*sig,'reversed':-mask.astype(int)*sig,'all_call':mask.astype(int),
            'all_put':-mask.astype(int),'perfect_side':mask*np.where(g>=0,1,-1)}

def prefix(b,m,sig,timing):
    for j in range(4):
        # No outcomes supplied. Mask even input availability after current slot.
        dummy=NS(ok=b.ok.copy(),cost=b.cost.copy(),age=b.age.copy(),t=b.t,n=b.n)
        dummy.ok[:,j+1:]=False;dummy.cost[:,j+1:]=np.nan;dummy.age[:,j+1:]=np.nan
        side,t=decide(dummy,m)
        assert np.array_equal(side[:,:j+1],sig[:,:j+1])
        for key in timing:assert np.array_equal(t[key][:,:j+1],timing[key][:,:j+1])

def main():
    s=source();t0=scheduled(s,'T');h0=scheduled(s,ALGO)
    T=collect(s,choose(t0));assert len(t0)==121 and len(h0)==204
    models={k:fit(T,k) for k in ('joint','clock','liquidity')}
    B=collect(s,choose(h0))
    assert T.t.max()+311000<B.t.min()-5000 and B.t.max()<2**53
    assert len(set(B.day))==16
    records=[];daily=[];grid=[];checks=[];schedules=[]
    schemes={}
    for i in itertools.permutations(ALGO):
        k=tuple(choose(h0,i))
        schemes[k]=schemes.get(k,0)+1
    arms={}
    for name,model in models.items():
        side,timing=decide(B,model);prefix(B,model,side,timing)
        for timing_name,mask in timing.items():
            for label,act in diagnostics(B,mask,side).items():
                arms[name,timing_name,label]=act
        for label,act in timing_choices(B,side):
            arms[name,'oracle',label]=act
    for (name,timing,label),a in arms.items():
        result=evaluate(B,a)
        rec=dict(model=name,timing=timing,side=label)
        records.append(dict(**rec,**reduce(result)))
        if (name,timing,label)==('joint','liquid','fitted'):
            for day in np.unique(B.day):
                row=reduce(result,B.day==day);assert row['paid']>=5
                daily.append(dict(**rec,date=str(np.datetime64(int(day),'D')),**row))
        for record in robust(B,result):checks.append(dict(**rec,**record))
        if timing!='oracle' and label=='fitted':
            for j,lag in enumerate((1,250,1000)):
                for fee in (0.,.1,.25,.5):
                    u=evaluate(B,a,j,fee);r=robust(B,u)
                    grid.append(dict(**rec,lag=lag,extra=fee,**reduce(u),
                             all_pass=int(all(t['passes']==t['count']for t in r))))
    for i,(clock,multi) in enumerate(schemes.items()):
        b=collect(s,clock)
        side,timing=decide(b,models['joint'])
        for tn,mask in timing.items():
            for label,a in diagnostics(b,mask,side).items():
                schedules.append(dict(order=i,priority_lists=multi,timing=tn,side=label,**reduce(evaluate(b,a))))
    for n,v in [('first.csv',records),('daily.csv',daily),('drop.csv',checks),('grid.csv',grid),('schedules.csv',schedules)]:csvout(n,v)
    dump('audit.json',dict(source=PIN,train=summary(T),future=summary(B),strictly_chronological=True,
        clock_priority_lists=sum(schemes.values()),unique_routes=len(schemes),prefix_tests=12,
        full_gradient_step_count=512,weights_identical_f32=True,
        pin_models={k:dict(gradient_max_diff=m.err,image_sha256=sha(m.w.tobytes()))for k,m in models.items()},
        input_thresholds=dict(spread=models['joint'].spread,age=models['joint'].age),
        exact_decision_digest=sha(b''.join(a.astype('i1').tobytes() for a in arms.values()))))
if __name__=='__main__':main()
