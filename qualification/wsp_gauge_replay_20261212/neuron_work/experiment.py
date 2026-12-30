"""Standalone retrospective analysis. No live access or orders. See README.zh-CN.md."""
import os
for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax
import sys, csv, json, time, hashlib, itertools, math
from types import SimpleNamespace as Box
D=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('DATA_ROOT','/mnt/data'))
OUT=Path(os.environ.get('OUTPUT',str(D/'results')))
OUT.mkdir(parents=True,exist_ok=True)
FILES={
 'R13/control/sample.npz':'d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a',
 'WSP12/quality/panel.npz':'4c7a16808ab17537bcae296efbd4594e958de9027b647f5ead454b82b024cef6',
 'R14/interaction/pred.npz':'0bb1c381482fe72a8ae15d0826c49c2d23525d2ff03be06749da26d3ff8749d0',
 'R14/interaction/weights.npz':'a2112950d60333061e7d3c7757c40fe1b6eb3906acdab43d75d6e07657d6012e',
 'R14/causal/tape.npz':'cb4fffe8ad6f1f668665b0a8e4cdf7d82fd87eba183d39c3ba54ec9258966555',
 'R14/outtime/heads.json':'b8e2037decad6a7efef1f422fe82d7990165822c07be161ca08d9011c534e119'}
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(name,rows):
    with (OUT/(name+'.csv')).open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
def report(name,rec):
    (OUT/(name+'.json')).write_text(json.dumps(rec,indent=2,sort_keys=True,allow_nan=False,default=lambda x:x.item())+'\n')
G=15/16; DAY=86400000; LAGS=[1,250,1000]
POLICY=['WAIT','Call','Put']
primary='ridge_day_slot'
def read(k):
    # Never load test payments here.
    db=np.load(ROOT/'R13/control/sample.npz',allow_pickle=False)
    src='A' if k in 'ND' else k
    t=db[src+'_t'];idx=db[src+'_ix'];d=t//DAY
    use=d<20788 if k=='N' else d>=20788 if k=='D' else np.ones(len(t),bool)
    assert np.all(use.reshape(-1,4)==use[::4,None])
    sel=use[idx]; ix=use.cumsum()[idx[sel]]-1
    x=Box(**{n:db[src+'_'+n][sel].copy() for n in ['code','z','age','post','cost']})
    x.key=k;x.nt=len(ix);x.ix=ix;x.j=ix%4;x.time=t[use];x.mark=x.time[ix]
    x.day=x.mark//DAY;x.h=x.time[::4]//DAY;x.hr=len(x.h);x.mask=use;x.select=sel
    assert len(np.unique(x.mark))==x.nt and x.age.max()<=5000 and x.age.min()>=0
    assert (np.diff(x.time.reshape(-1,4),axis=1)==900000).all()
    assert (x.time.reshape(-1,4)//DAY==x.h[:,None]).all()
    return x
def pay(x):
    db=np.load(ROOT/'R13/control/sample.npz',allow_pickle=False)
    return db[('A' if x.key in 'ND' else x.key)+'_pay'][x.mask]
def path(x):
    db=np.load(ROOT/'WSP12/quality/panel.npz',allow_pickle=False)
    marks=[];out=[];codes=[];labels=[];zs=[]
    for k in ('NSZ' if x.key=='T' else x.key):
        stamp=db[k+'_t'][db[k+'_id']]
        use=(stamp//DAY<=20776 if x.key=='T' else stamp//DAY>=20788)
        marks.append(stamp[use]);out.append(db[k+'_path'][use])
        labels.append(db[k+'_lab'][use]);codes.append(db[k+'_code'][use]%4)
        zs.append(db[k+'_z'][use])
    assert np.array_equal(x.mark,np.concatenate(marks))
    assert np.array_equal(x.code,np.concatenate(codes))
    assert np.array_equal(x.z,np.vstack(zs))
    f,ms,u,d,total,signed,reset=np.vstack(out)[:,:7].T
    ok=np.concatenate(labels)>=0
    assert np.array_equal(reset[ok],(total>np.abs(signed))[ok])
    assert np.all((u*d)[ok]<=reset[ok]) and np.all((ms[ok]<=300000)&(ms[ok]>=0))
    hit=np.where(f==0,0,1+6*(f>0)+3*(ms>60000)+reset+u*d)
    assert np.all((hit[ok]>=0)&(hit[ok]<13))
    return np.where(ok,hit,13)
def encoder(x,w,mirror=False):
    z=x.z-x.z.mean(1,keepdims=True)
    if mirror:z=z[:,::-1]
    l=z[:,:3];r=z[:,6:3:-1];cycle=x.mark%DAY/DAY*(np.pi*2);h=x.j*np.pi*.5
    e=np.c_[.5*(l+r),x.code//2,x.post[:,0],np.log(x.post[:,2].clip(1e-12)),
            x.cost,np.log1p(x.age),np.cos(cycle),np.sin(cycle),np.cos(2*cycle),np.sin(2*cycle),np.cos(h),np.sin(h)]
    o=np.c_[.5*(r-l),(2.*(x.code%2)-1.)*(-1. if mirror else 1.)]
    if x.key=='T' and not mirror:
        for name,v in [('mu',e.mean(0)),('s',e.std(0).clip(.01)),('r',np.sqrt(np.mean(o*o,0)).clip(.01))]:
            assert np.max(abs(w[name]-v))<1e-12
    e=((e-w['mu'])/w['s']).clip(-4,4);o=(o/w['r']).clip(-4,4)
    def cross(a,b,tri=False):
        m=a[:,:,None]*b[:,None,:]
        return (m[:,*np.triu_indices(a.shape[1])] if tri else m.reshape(len(a),-1))/np.sqrt(18.)
    return np.c_[e,cross(e,e,True),cross(o,o,True)],np.c_[o,cross(o,e)]
def block(w):
    return np.vstack([w['odd_1'].T]+[w[str(j)+'_diff_1'].T for j in range(4)])
def decode(x,w):
    e,o=encoder(x,w);e2,o2=encoder(x,w,True)
    assert np.allclose(e,e2,atol=1e-11,rtol=0) and np.allclose(o,-o2,atol=1e-11,rtol=0)
    def head(k):return w[k+'_0']+e@w[k+'_1']
    p=head('gate').clip(.001,.999)
    base=head('even')-x.cost[:,None]-.1
    b=np.zeros((x.nt,2));assert not w['odd_0'].any()
    for j in range(4):
        a=head(str(j)+'_mean');hole=head(str(j)+'_hole').clip(-8,0)
        b[x.j==j]=(p*(base+a)+(1-p)*hole)[x.j==j]
        assert not w[str(j)+'_diff_0'].any()
    x.o=o;x.e=e;x.b=b;x.p=p.ravel();x.f=p*o
    x.baseline=predict(x,block(w))
def predict(x,V):
    return np.einsum('nd,nrd->nr',x.f,V[0]+V[1:].reshape(4,2,-1)[x.j])
def action(x,z):
    # Persistent tie order WAIT, Call, Put. No realized labels.
    q=np.stack([x.b+z,x.b-z],axis=2)
    a=np.zeros((4*x.hr,2),dtype=np.int8)
    a[x.ix]=np.where((x.p[:,None]>=.90)&(q.max(2)>0),np.where(z>=0,1,-1),0)
    return a
def tape(x,tab):
    a=tab.reshape(-1,4,2);r=np.full(x.hr,2);out=np.zeros((x.hr,4),np.int8)
    for j in range(4):
        out[:,j]=np.where(r>0,a[np.arange(x.hr),j,r-1],0)
        r-=np.abs(out[:,j])
    assert (r>=0).all()
    return out.ravel()
def tables(x,z,y,strict=False):
    # Parent suffix and exact local one-step deviations under the nominal utility law.
    # strict=True implements the 3-lag-complete training convention.
    a=action(x,z);ok=np.isfinite(y).all((1,2))
    gross,cost=y[:,1,:].T
    price=np.c_[np.zeros(len(y)),gross-cost-.1,-gross-cost-.1]
    if strict:price[~ok,1:]=np.nan
    n=x.hr;V=np.zeros((n,5,3));Q=np.zeros((n*4,2,3))
    for j in range(3,-1,-1):
        k=np.arange(j,n*4,4)
        for r in [1,2]:
            Q[k,r-1,0]=G*V[:,j+1,r]
            Q[k,r-1,1:]=np.nan_to_num((price[k,1:]+G*V[:,j+1,r-1,None]).clip(-4,4),nan=-4.)
            V[:,j,r]=Q[k,r-1,np.abs(a[k,r-1])+(a[k,r-1]<0)]
    return V,Q
def odd_mask(m):
    # PRICE bit=1, historical first side bit=2, Reset proxy bit=4, Belief bit=8.
    odd=np.array([1,1,1,2]);even=np.array([1,1,1,4,8,8]+[0]*8)
    tag=np.r_[odd,(odd[:,None]|even).ravel()]
    return ((tag&m)==tag)
def design(x,mask):
    f=x.f[:,mask];d=f.shape[1]
    X=np.zeros((x.nt,2,9*d))
    X[:,:,:d]=f[:,None,:]
    for j in range(4):
        for r in range(2):
            k=1+j*2+r;X[x.j==j,r,d*k:d*(k+1)]=f[x.j==j]
    return X.reshape(x.nt*2,-1) if d else np.empty((x.nt*2,0))
def conditions(x,X,mode):
    if mode=='none' or not X.shape[1]:return np.empty((0,X.shape[1]))
    grid=X.reshape(x.nt,2,-1)
    idx=x.j if mode=='slot' else x.day*4+x.j
    eligible=x.p>=.9 if mode=='gated' else np.ones(x.nt,bool)
    C=np.vstack([grid[(idx==s)&eligible].mean(0) for s in np.unique(idx[eligible])])
    return C
def direct(x,target,valid,w,mask=15,mode='daily',method='closed'):
    t=time.process_time();keep=odd_mask(mask)
    X=design(x,keep);C=conditions(x,X,mode);old=w[:,keep].ravel()
    sel=valid.repeat(2);A=X[sel];b=target.ravel()[sel]
    lam=.5;n=len(b);steps=0
    if len(C):
        _,s,V=np.linalg.svd(C,full_matrices=False)
        rank=int(np.sum(s>s[0]*1.e-11))
        basis=V[:rank]
    else:rank=0;basis=C
    def proj(v):return v-basis.T@(basis@v)
    x0=proj(old)
    if not len(old) or method=='projection':v=x0
    elif method=='closed':
        # Constrained solution in the full parameter space, no nullspace truncation.
        P=np.eye(len(old))-basis.T@basis
        F=A@P
        v=proj(x0+np.linalg.solve(F.T@F/n+lam*np.eye(len(old)),F.T@(b-A@x0)/n))
        steps=1
    else:
        v=x0.copy();rate=1./(np.linalg.eigvalsh(A.T@A/n)[-1]+lam)
        for _ in range(16 if method=='gd16' else 100000):
            g=proj(A.T@(A@v-b)/n+lam*(v-old))
            if np.linalg.norm(g)<1e-12:break
            v=proj(v-rate*g);steps+=1
    cost=time.process_time()-t
    residual=np.max(np.abs(C@v),initial=0.)
    grad=np.linalg.norm(proj(A.T@(A@v-b)/n+lam*(v-old)))
    if method in ('closed','gd'):assert grad<1.e-8
    assert residual<1e-9
    V=np.zeros_like(w);V[:,keep]=v.reshape(9,-1)
    return V,dict(width=len(v),constraints=len(C),rank=rank,steps=steps,cpu=cost,
        norm=float(np.linalg.norm(V-w)),max_constraint=residual,projected_grad=grad,
        objective=float(.5*np.mean((A@v-b)**2)+.5*lam*np.sum((v-old)**2)))
def mlp(x,y,valid,seed):
    # Three odd, nonlinear alternatives. No intercept. Input and target shared.
    t=time.process_time()
    def features(x):
        return np.c_[x.f,np.repeat(x.f,4,axis=0).reshape(x.nt,4,-1).reshape(x.nt,-1)*np.repeat(np.eye(4)[x.j],60,axis=1)]
    X=features(x)[valid];Y=y[valid]
    h=16;d=X.shape[1];reg=.02
    def unpack(v):return v[:-2*h].reshape(d,h),v[-2*h:].reshape(h,2)
    def fg(v):
        A,B=unpack(v);q=np.tanh(X@A);err=q@B-Y
        loss=np.mean(err*err)*.5+reg*(v@v)*.5
        grad=np.r_[(X.T@((err@B.T)*(1-q*q))).ravel(),(q.T@err).ravel()]/Y.size+reg*v
        return loss,grad
    v=np.random.default_rng(seed).normal(0,.05,(d+2)*h)
    r=minimize(fg,v,method='L-BFGS-B',jac=True,options={'maxiter':1000,'gtol':1.e-9,'ftol':1.e-13,'maxcor':20})
    A,B=unpack(r.x)
    return lambda q:np.tanh(features(q)@A)@B,dict(seed=seed,steps=r.nit,cpu=time.process_time()-t,
             objective=r.fun,maxgrad=float(np.max(abs(r.jac))),success=bool(r.success))
def path_x(x):
    angle=(x.mark%DAY)/DAY*2*np.pi
    return np.c_[x.z-x.z.mean(1,keepdims=True),x.cost+.1,np.log1p(x.age),np.cos(angle),np.sin(angle),
        x.code%2,x.code//2,x.post[:,2]>2.7814719749663652e-08,x.post[:,0],np.log(x.post[:,2].clip(1e-12))]
def pathfit(T,P):
    # Joint path classes are mutually exclusive, normalized after linear prediction.
    h=path(T);Y=np.eye(14)[h];n=len(h);prior=(Y.sum(0)+.5)/(n+7)
    col=path_x(T);mu=col.mean(0);s=col.std(0).clip(.01)
    def design(x):return ((path_x(x)-mu)/s).clip(-4,4)
    def proj(M):
        v=np.sort(M,1)[:,::-1];t=(np.cumsum(v,1)-1)/np.arange(1,15)
        p=.95*np.maximum(M-t[np.arange(len(v)),(v>t).sum(1)-1,None],0)+.05*prior
        assert np.max(abs(p.sum(1)-1))<1e-10
        return p
    def emit(label,f):
        for k,x in P.items():
            if k in 'YWXZ':yield (k,label),f(design(x))
    out=dict(emit('T_prior',lambda z:np.tile(prior,(len(z),1))))
    rows=[];weights=None;direct=None
    programs={'full':[],'no_PRICE':range(7),'no_first':[11],'no_reset':[12],'no_belief':[13,14,15],
              'clock_spread':[0,1,2,3,4,5,6,11,12,13,14,15], 'gd':[]}
    for name,nuke in programs.items():
        A=design(T);A[:,nuke]=0.;H=A.T@A/n+.5*np.eye(A.shape[1]);b=A.T@(Y-prior)/n
        if name=='gd':
            W=np.zeros_like(b);lr=1./np.linalg.eigvalsh(H)[-1]
            for steps in range(1,10001):
                W-=lr*(A.T@(A@W-(Y-prior))/n+.5*W)
                if np.linalg.norm(H@W-b)<1e-12:break
            assert np.max(abs(W-direct))<1e-9
        else:
            W=np.linalg.solve(H,b);steps=1
            if name=='full':direct=W.copy()
        W=W.astype('<f4').astype(float)
        if name=='full':weights=W.copy()
        out.update(emit(name,lambda z:proj(z@W+prior)))
        rows.append(dict(method=name,steps=steps,residual=np.linalg.norm(H@W-b),success=1,
                         identical_to_direct_f32=int(np.array_equal(weights,W))))
    # Nonlinear multinomial model with CE and a log-prior intercept.
    for seed in (0,1,2):
        d=16;r=16;m=14;X=design(T)
        def unpack(v):return v[:d*r].reshape(d,r),v[d*r:].reshape(r,m)
        def func(v):
            a,b=unpack(v);f=np.tanh(X@a);p=softmax(f@b+np.log(prior),1);e=(p-Y)/n
            return -np.log(p[np.arange(n),h]).mean()+.01*(v@v),np.r_[(X.T@((e@b.T)*(1-f*f))).ravel(),(f.T@e).ravel()]+.02*v
        v=np.random.default_rng(seed).normal(0,.12,(d+m)*r)
        res=minimize(func,v,jac=True,method='L-BFGS-B',options={'maxiter':1000,'gtol':1e-9,'ftol':1e-13})
        a,b=unpack(res.x);label='mlp'+str(seed)
        out.update(emit(label,lambda z:softmax(np.tanh(z@a)@b+np.log(prior),1)))
        rows.append(dict(method=label,steps=res.nit,residual=float(np.linalg.norm(res.jac)),success=int(res.success),identical_to_direct_f32=0))
    save('path_train',rows)
    # Verify all three historical "orig" action families in the separate one-right study.
    heads=json.loads((ROOT/'R14/outtime/heads.json').read_text())
    inferred=proj(design(T)@weights+prior)
    for j in (3,5,7):
        head=heads['orig'+str(j)]
        logits=np.einsum('nd,nrd->nr',np.c_[np.ones(len(h)),inferred],np.array(head['W'])[T.j])
        idx=np.flatnonzero(logits.max(1)>0)
        assert [[int(i),1-2*int(np.argmax(logits[i]))] for i in idx]==head['targets']
    return out
def pathscore(out,P):
    rows=[];perday=[]
    C=np.arange(14)
    # First side, recomputed reset, both fixed barriers and unknown. Keep disjoint semantics.
    merge={'joint':C,'side':np.where(C==13,3,np.where(C==0,0,1+(C>=7))),
          'reset':np.where(C==13,2,((C>0)&((C-1)%3>0)).astype(int)),
          'dual':np.where(C==13,2,((C>0)&((C-1)%3==2)).astype(int))}
    for (k,label),p in out.items():
        x=P[k];h=path(x);y=np.eye(14)[h]
        for typ,L in merge.items():
            M=np.eye(L.max()+1)[L];a=p@M;b=y@M
            sq=np.sum((a-b)**2,axis=1);nll=-np.log(np.sum(a*b,axis=1))
            ref=out[k,'T_prior']@M
            dsq=sq-np.sum((ref-b)**2,axis=1)
            # Date-centered diagnostics use only paired outcome contrasts after predictions freeze.
            gain=[];cut=[]
            for d in np.unique(x.day):
                use=x.day==d
                aa=a[use]-a[use].mean(0);bb=b[use]-b[use].mean(0)
                sse=((aa-bb)**2-bb**2).sum(1)
                gain.extend(sse)
                cut.append(dsq[~use].mean())
                perday.append(dict(panel=k,arm=label,target=typ,day=d,n=use.sum(),delta_prior=dsq[use].mean(),centered_delta_prior=sse.mean()))
            rows.append(dict(panel=k,arm=label,target=typ,states=x.nt,unknown=(h==13).sum(),
                             brier=sq.mean(),nll=nll.mean(),delta_prior=dsq.mean(),centered_delta_prior=np.mean(gain),
                             worst_loo_delta=max(cut),best_loo_delta=min(cut)))
    save('path_test',rows);save('path_by_day',perday)
def archive(w,P):
    db=np.load(ROOT/'R14/interaction/pred.npz')
    err=0.;count=0;a=0
    for k,x in P.items():
        orig=('A' if k in 'DN' else k)
        q=db['edit_'+orig+'_Q'][x.select]
        check=np.stack([x.b+x.baseline,x.b-x.baseline],2)
        err=max(err,np.max(abs(q-check)))
        old=db['edit_'+orig+'_A'][x.mask]
        assert np.array_equal(old,tape(x,action(x,x.baseline)))
        a+=np.abs(old).sum();count+=x.nt
    assert count==1125 and err<1e-10
    return dict(max_q_difference=err,decisions=count,transactions=a)
def make_predictions():
    assert all(sha(ROOT/f)==v for f,v in FILES.items())
    w={k[5:]:v for k,v in np.load(ROOT/'R14/interaction/weights.npz').items()if k.startswith('edit_')}
    T=read('T');decode(T,w);y=pay(T)
    V,Q=tables(T,T.baseline,y,strict=True)
    target=(Q[T.ix,:,1]-Q[T.ix,:,2])*.5
    orig=block(w);assert orig.shape==(9,60)
    ok=np.isfinite(y[T.ix]).all((1,2));assert ok.sum()==362
    g,cost=y[T.ix,1].T
    instant=((g-cost-.1).clip(-4,4)-(-g-cost-.1).clip(-4,4))*.5
    cash=g
    tlog=[];arms={};nets={};bl=[]
    for m in range(16):
        name=primary if m==15 else 'subset_%02d'%m
        v,rec=direct(T,target,ok,orig,mask=m)
        arms[name]=v;tlog.append(dict(arm=name,**rec))
    for name,mode,method,ytr in [
      ('unconstrained','none','closed',target),('by_slot','slot','closed',target),('on_gate','gated','closed',target),
      ('project_only','daily','projection',target),('gd','daily','gd',target),('gd16','daily','gd16',target),
      ('no_continuation','daily','closed',np.repeat(instant[:,None],2,axis=1)),
      ('cash_target','daily','closed',np.repeat(cash[:,None],2,axis=1))]:
        v,rec=direct(T,ytr,ok,orig,mode=mode,method=method)
        arms[name]=v;tlog.append(dict(arm=name,**rec))
    arms['parent']=orig
    for seed in (0,1,2):
        net,r=mlp(T,target,ok,seed);nets['bp'+str(seed)]=net;bl.append(r)
    save('fit',tlog);save('bp',bl)
    # Keep output-ready weights for the primary candidate only, and the preimage for rollback.
    np.savez_compressed(OUT/'patch.npz',parent=orig,candidate=arms[primary])
    per_slot=np.stack([np.where(target[ok&(T.j==j)].mean(0)>=0,1,-1) for j in range(4)])
    mean=np.sign(target[ok].mean()) or 1
    # Remaining reads use only the test features; test payments are never passed to these functions.
    P={k:read(k)for k in 'NDYWXZ'}
    for k,x in P.items():
        assert T.time.max()+311000<x.time.min()-695000
        decode(x,w)
    assert P['N'].time.max()+311000<min(x.time.min()for k,x in P.items()if k!='N')-695000
    archived=archive(w,P)
    path_preds=pathfit(T,P)
    cache={};maxgd=0.;maxday=0.
    for k,x in P.items():
        pred={n:predict(x,W) for n,W in arms.items()}
        pred.update({n:net(x) for n,net in nets.items()})
        pred['no_difference']=np.zeros_like(x.baseline)
        pred['swap_sides']=-pred[primary]
        # Baselines never choose a sign by looking at future returns.
        const=dict(T_side=np.full((x.nt,2),mean),T_slot=per_slot[x.j],Call=np.ones((x.nt,2)),Put=-np.ones((x.nt,2)),
                   first_proxy=np.tile(2.*(x.code%2)-1.,(2,1)).T)
        maxgd=max(maxgd,np.max(abs(pred[primary]-pred['gd'])))
        assert np.array_equal(action(x,pred[primary]),action(x,pred['gd']))
        for day in np.unique(x.day):
            # Independent per-day forward, no inference across dates.
            use=x.day==day
            frag=Box(**{key:getattr(x,key)[use]for key in ('code','z','age','post','cost','j','mark')})
            frag.nt=int(use.sum());frag.key='probe';decode(frag,w)
            z=predict(frag,arms[primary]);maxday=max(maxday,np.max(abs(z-pred[primary][use])))
            assert np.array_equal(action(x,pred[primary])[x.ix[use]],np.where((frag.p[:,None]>=.9)&(frag.b+abs(z)>0),np.where(z>=0,1,-1),0))
        cache[k]=(pred,const)
    assert maxgd<1.e-8 and maxday<1.e-10
    preds={k+'_'+n:z for k,(a,b) in cache.items()for n,z in {**a,**b}.items()}
    preds.update({'path_'+k+'_'+n:p for (k,n),p in path_preds.items()})
    np.savez_compressed(OUT/'archive.npz',**preds)
    report('freeze',dict(inputs=FILES,protocol=sha(D/'protocol.json'),program=sha(__file__),parent_check=archived,
                     patch_sha=sha(OUT/'patch.npz'),predictions_sha=sha(OUT/'archive.npz'),
                     gd_max_dz=maxgd,gd_max_dw=np.max(abs(arms[primary]-arms['gd'])),daily_forward_error=maxday,
                     max_T_day=int(T.day.max()),T_n=T.nt,train_complete=int(ok.sum()),T_first=int(T.time.min()),
                     T_last=int(T.time.max()),T_side=mean,T_slot=per_slot.tolist(),
                     panels={k:dict(days=len(set(x.day)),hours=x.hr,inputs=x.nt,first=x.time.min(),last=x.time.max()) for k,x in P.items()}))
    return P,path_preds,cache
def quality(x,y,pred):
    V,Q=tables(x,x.baseline,y,strict=True)
    ok=np.isfinite(y[x.ix]).all((1,2))
    target=(Q[x.ix,:,1]-Q[x.ix,:,2])*.5
    rows=[];loss={}
    for name,z in pred.items():
        y0=target[ok];z0=z[ok]
        raw=((z0-y0)**2-y0*y0).mean(1)
        d=x.day[ok];dl=[];sub=[];rescale=[]
        for day in np.unique(d):
            s=d==day;zc=z0[s]-z0[s].mean(0);yc=y0[s]-y0[s].mean(0)
            dl.extend(np.mean((zc-yc)**2-yc**2,1))
            for j in range(4):
                m=s&(x.j[ok]==j)
                if not m.any():continue
                a=z0[m]-z0[m].mean(0);b=y0[m]-y0[m].mean(0)
                sub.extend(np.mean((a-b)**2-b**2,1))
            rescale.append(raw[~s].mean())
        loss[name]=[raw.mean(),np.mean(dl),np.mean(sub)]
        rows.append(dict(panel=x.key,arm=name,complete=ok.sum(),nonzero_target=np.count_nonzero(y0),mean_score=z0.mean(),
                         rms_score=np.sqrt(np.mean(z0**2)),mse=np.mean((y0-z0)**2),delta_zero=raw.mean(),
                         centered_delta=np.mean(dl),day_slot_centered_delta=np.mean(sub),
                         best_drop=min(rescale),worst_drop=max(rescale)))
    # Exact four-variable Shapley attribution to changes in held directional MSE.
    S={m:np.array(loss[primary if m==15 else 'subset_%02d'%m])for m in range(16)}
    vals=[]
    for j,name in enumerate(['PRICE','First','Reset','Belief']):
        bit=1<<j
        effect=sum((S[m|bit]-S[m])/(4*math.comb(3,m.bit_count())) for m in range(16) if not m&bit)
        vals.append(dict(panel=x.key,group=name,raw=effect[0],daily=effect[1],day_slot=effect[2]))
    assert np.max(abs(sum(np.array([v['raw'],v['daily'],v['day_slot']])for v in vals)-S[15]+S[0]))<1e-12
    return rows,vals
def frozen(x,ref,choice):
    # Replace only direction. The schedule and remaining right count are unchanged.
    tab=np.zeros((x.hr*4,2));tab[x.ix]=choice
    r=np.full(x.hr,2);out=np.zeros((x.hr,4),np.int8)
    for j in range(4):
        m=np.arange(j,4*x.hr,4)
        out[:,j]=np.where(ref[m]==0,0,np.where(tab[m,r-1]>=0,1,-1))
        r-=np.abs(out[:,j])
    assert np.array_equal(abs(out.ravel()),abs(ref))
    return out.ravel()
def stresses(x,y,policies):
    names=list(policies);a=np.stack(list(policies.values()))
    assert a.shape==(len(names),len(x.time))
    assert (abs(a.reshape(len(names),x.hr,4)).sum(2)<=2).all()
    assert np.count_nonzero(a[:,np.setdiff1d(np.arange(x.hr*4),x.ix)])==0
    days=np.unique(x.h)
    keep=np.stack([~np.isin(x.h,cell) for k in range(3)for cell in itertools.combinations(days,k)],1)
    keep=keep/keep.sum(0);n=len(a)
    totals=[];rows=[];nom=None;union=(~np.isfinite(y).all((1,2))&(a!=0)).sum(1)
    for l,lag in enumerate(LAGS):
        for fee in (0.,.1,.25,.5):
            gross,spread=y[:,l].T
            pnl=np.where(a!=0,a*gross-spread-fee,0.).reshape(n,x.hr,4)
            holes=(~np.isfinite(pnl)).sum((1,2));cash=np.nansum(pnl,axis=2)
            lo=hi=0.
            for j in (3,2,1,0):
                lo=np.nan_to_num((pnl[:,:,j]+G*lo).clip(-4.,4.),nan=-4.)
                hi=np.nan_to_num((pnl[:,:,j]+G*hi).clip(-4.,4.),nan=4.)
            wc=(cash@keep).min(1);wu=(lo@keep).min(1)
            ok=(wc>0.)&(wu>0.)&(holes==0)
            totals.append(np.c_[wc,wu,ok])
            if lag==250 and fee==.1:nom=holes,cash,lo,hi
            for i,name in enumerate(names):
                rows.append(dict(panel=x.key,arm=name,delay=lag,fee=fee,holes=holes[i],known_cash=cash[i].sum(),
                                 lower=lo[i].mean(),upper=hi[i].mean(),known_cash_floor=wc[i],utility_floor=wu[i],passed=int(ok[i])))
    H,C,U,R=nom
    cell=np.stack(totals,1)
    stats=[dict(panel=x.key,arm=name,trades=abs(a[i]).sum(),calls=(a[i]==1).sum(),puts=(a[i]==-1).sum(),
                active_days=len(np.unique(x.h[abs(a[i].reshape(x.hr,4)).sum(1)>0])),
                holes_any=union[i],holes_nom=H[i],known_cash=C[i].sum(),lower=U[i].mean(),upper=R[i].mean(),
                known_cash_floor=cell[i,:,0].min(),utility_floor=cell[i,:,1].min(),
                passes=int(cell[i,:,2].sum()),changed_from_parent=np.sum(a[i]!=policies['parent']))for i,name in enumerate(names)]
    return stats,rows
def secants(x,y,z):
    # Exact finite-difference identity, nominal settlement, missing outcomes at lower endpoint.
    old,q=tables(x,x.baseline,y)
    new,p=tables(x,z,y)
    olda=action(x,x.baseline);newa=action(x,z)
    r=np.full(x.hr,2);weight=np.ones(x.hr);by={n:np.zeros(x.hr)for n in ['open','cancel','reverse']}
    cnt={n:0 for n in by};zero=0;interior=0
    for j in range(4):
        k=np.arange(j,4*x.hr,4)
        oldact=np.where(r,olda[k,r-1],0);newact=np.where(r,newa[k,r-1],0)
        idx=np.abs(newact)+(newact<0);mr=np.arange(x.hr)
        a=old[mr,j,r];b=new[mr,j,r];mv=np.where(r>0,q[k,r-1,idx],0.)
        diff=mv-a
        for typ,cond in [('open',(oldact==0)&(newact!=0)),('cancel',(oldact!=0)&(newact==0)),('reverse',oldact*newact<0)]:
            by[typ]+=np.where(cond,weight*diff,0.)
            cnt[typ]+=int(cond.sum())
        r-=abs(newact)
        u=new[mr,j+1,r]-old[mr,j+1,r]
        raw=np.divide(b-mv,u,out=np.zeros_like(u),where=abs(u)>1e-13)
        assert np.all((raw>=-1e-10)&(raw<G+1e-10))
        zero+=int(np.sum((abs(u)>1e-13)&(abs(raw)<1e-12)))
        interior+=int(np.sum((raw>1e-12)&(raw<G-1e-12)))
        weight*=raw
    err=np.abs(sum(by.values())-new[:,0,2]+old[:,0,2])
    assert err.max()<1e-11
    return dict(panel=x.key,delta=np.mean(new[:,0,2]-old[:,0,2]),**{n:v.mean()for n,v in by.items()},
                **{'n_'+n:i for n,i in cnt.items()},slope_zero=zero,slope_interior=interior,max_error=err.max())
def q32(x,y,pol):
    # Integer reference for the Q32 scalar convention. Each split has one nontrivial discount.
    B=4<<32;S=1<<32
    def clip(v):return max(-B,min(B,v))
    def discount(v):
        n,rem=divmod(v*15,16)
        return n+int(rem>8 or (rem==8 and n%2))
    # Exhaustive comparison on the observed action tapes across costs and lags.
    names=list(pol);choices=np.unique(np.stack(list(pol.values())),axis=0)
    seen=bad=naivebad=0;naivegap=0.;maxgap=0.;missing=0;old=0;primary_ct=0
    for lag in [0,1,2]:
        for fee in (0.,.1,.25,.5):
            gross,cost=y[:,lag,:].T
            for a in choices:
                values=np.where(a!=0,gross*a-cost-fee,0.)
                old+=int(np.array_equal(a,pol['parent']))*int(np.sum(abs(values)>4))
                primary_ct+=int(np.array_equal(a,pol[primary]))*int(np.sum(abs(values)>4))
                for episode in values.reshape(-1,4):
                    u=0;naive=0;v=0.
                    for f in episode[::-1]:
                        if not np.isfinite(f):
                            u=naive=-B;v=-4.;missing+=1;continue
                        seen+=1
                        r=round(float(f)*S);bad+=int(abs(r)>B)
                        exact=clip(r+discount(u));r1=clip(r);r2=clip(r-r1)
                        u=clip(r2+clip(r1+discount(u)))
                        assert u==exact
                        naive=clip(clip(r)+discount(naive))
                        naivebad+=int(u!=naive);naivegap=max(naivegap,abs(u-naive)/S)
                        v=max(-4.,min(4.,f+G*v));maxgap=max(maxgap,abs(v-u/S))
    assert maxgap<4./S
    return dict(panel=x.key,distinct_tapes=len(choices),finite_events=seen,unavailable=missing,raw_oob=bad,
                parent_oob=old,candidate_oob=primary_ct,wrong_values_if_preclipped=naivebad,
                naive_max_diff=naivegap,split_max_float_diff=maxgap)
def assess(P,path_preds,cache):
    assert sha(OUT/'archive.npz')==json.loads((OUT/'freeze.json').read_text())['predictions_sha']
    pathscore(path_preds,P)
    quality_rows=[];shap=[];performance=[];stress=[];sec=[];bound=[];frozen_deltas=[];day=[];tapes={}
    causal=np.load(ROOT/'R14/causal/tape.npz')
    for k,x in P.items():
        pred,const=cache[k]
        y=pay(x)
        a,b=quality(x,y,pred);quality_rows+=a;shap+=b
        policies={n:tape(x,action(x,z)) for n,z in pred.items()}
        policies['wait']=np.zeros_like(policies['parent'])
        for j,name in [(0,'T'),(3,'joint')]:
            policies['causal_'+name]=causal[('A' if k in 'ND' else k)+'actions'][j][x.mask]
        # Schedule depends only on the named reference. Direction swaps preserve all transactions.
        for ref in ('parent',primary):
            for n,z in {**pred,**const}.items():
                v=frozen(x,policies[ref],z)
                if n==ref:assert np.array_equal(v,policies[ref])
                policies[ref+'@'+n]=v
        for n,v in policies.items():tapes[k+'_'+n]=v
        a,b=stresses(x,y,policies);performance+=a;stress+=b
        sec.append(secants(x,y,pred[primary]))
        bound.append(q32(x,y,policies))
        # Paired differences carry the same missing quotes, so their nominal known-cash difference is defined.
        index={r['arm']:r for r in a}
        for ref in ('parent',primary):
            for n in ['parent',primary,'T_side','T_slot','Call','Put','first_proxy','swap_sides','bp0','bp1','bp2']:
                ia=index[ref+'@'+primary];ib=index[ref+'@'+n]
                assert ia['holes_any']==ib['holes_any']and ia['trades']==ib['trades']
                frozen_deltas.append(dict(panel=k,schedule=ref,competitor=n,trades=ia['trades'],holes=ia['holes_any'],
                    delta_known_cash=ia['known_cash']-ib['known_cash'],delta_lower=ia['lower']-ib['lower'],
                    delta_upper=ia['upper']-ib['upper']))
        # Mean bias is a train restriction. Retain shifts in all test day-slot strata.
        for name in ('parent',primary,'project_only','unconstrained','by_slot'):
            for d in np.unique(x.day):
                for j in range(4):
                    use=(x.day==d)&(x.j==j)
                    if not use.any():continue
                    z=pred[name][use]
                    day.append(dict(panel=k,arm=name,day=d,slot=j,n=use.sum(),right1=z[:,0].mean(),right2=z[:,1].mean()))
    save('quality',quality_rows);save('shapley',shap);save('execution',performance);save('stress',stress)
    save('secants',sec);save('q32',bound);save('directions',frozen_deltas);save('drift',day)
    np.savez_compressed(OUT/'tapes.npz',**tapes)
    feasible=[r['arm'] for r in performance if r['panel']=='N' and all(s['passes']==12 for s in performance if s['arm']==r['arm'])]
    # Simulated rollback on a disposable buffer. Never touch source files.
    patch=np.load(OUT/'patch.npz');live=bytearray(patch['parent'].tobytes());start=hashlib.sha256(live).hexdigest()
    live[:]=patch['candidate'].tobytes();mid=hashlib.sha256(live).hexdigest();assert start!=mid
    if primary not in feasible:live[:]=patch['parent'].tobytes()
    end=hashlib.sha256(live).hexdigest()
    report('verdict',dict(arms=len(tapes)//6,test_panels=6,all_pass=feasible,primary=primary,
          update='accept_research_only' if primary in feasible else 'rollback',
          before=start,candidate=mid,after=end,word_count=patch['parent'].size,word_changes=int(np.sum(patch['parent']!=patch['candidate'])),
          local_only=True,src_unchanged=all(sha(ROOT/f)==v for f,v in FILES.items())))
if __name__=='__main__':
    assess(*make_predictions())
