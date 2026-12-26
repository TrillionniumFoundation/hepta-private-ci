"""Frozen historical NDU policy-improvement comparison. No online operation."""
import os,sys
from pathlib import Path
sys.dont_write_bytecode=True
LOC=Path(__file__).resolve().parent
sys.path.insert(0,str(LOC.parent/'neuron_work'))
os.environ['OUTPUT']=os.environ.get('OUTPUT',str(LOC/'results'))
import experiment as e
from experiment import np,Box,G,DAY,OUT,ROOT
from scipy.optimize import minimize
import hashlib,json,time,csv
DATA=ROOT/'R13/control/sample.npz';PARENT=ROOT/'R14/interaction/weights.npz'
TEST='NDYWXZ'
PRIMARY='direct'
def old():
    with np.load(PARENT)as f:return {n[5:]:f[n]for n in f.files if n.startswith('edit_')}
def digest(x):return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()
def pin():
    assert e.sha(DATA)==e.FILES['R13/control/sample.npz']and e.sha(PARENT)==e.FILES['R14/interaction/weights.npz']
def cut(x,y,by_hour):
    select=by_hour.repeat(4);keep=select[x.ix]
    X=Box(**{n:getattr(x,n)[keep]for n in ('age','cost','mark','day','j','z','code','post')})
    X.ix=(select.cumsum()-1)[x.ix[keep]];X.time=x.time[select];X.nt=len(X.ix)
    X.h=X.time[::4]//DAY;X.hr=len(X.h);X.key='teacher'
    assert (X.j==X.ix%4).all() and (X.time[X.ix]==X.mark).all()
    return X,y[select]
def normalize(x):
    z=x.z-x.z.mean(1,keepdims=True);l=z[:,:3];r=z[:,6:3:-1]
    cyc=x.mark%DAY/DAY*2*np.pi;h=x.j*np.pi*.5
    a=np.c_[.5*(l+r),x.code//2,x.post[:,0],np.log(x.post[:,2].clip(1e-12)),
            x.cost,np.log1p(x.age),np.cos(cyc),np.sin(cyc),np.cos(2*cyc),np.sin(2*cyc),np.cos(h),np.sin(h)]
    b=np.c_[.5*(r-l),2.*(x.code%2)-1.]
    return dict(mu=a.mean(0),s=a.std(0).clip(.01),r=np.sqrt(np.mean(b*b,0)).clip(.01))
def feats(x,p):
    a,b=e.encoder(x,p)
    return np.c_[a,np.ones(x.nt)],b
def rewards(y,fee=.1):
    gross,cost=y.transpose(2,0,1)
    return gross[:,:,None]*np.array([1.,-1.])-cost[:,:,None]-fee
def advance(values,reward,j,miss=-4.,factor=G):
    # values[episode,lag,rights]; reward[slot,lag,side].
    wait=factor*values[:,:,1:]
    run=np.nan_to_num((reward[j::4,:,None,:]+factor*values[:,:,:2,None]).clip(-4,4),nan=miss)
    candidates=np.concatenate((wait[:,:,:,None],run),axis=3)
    return candidates,run-wait[:,:,:,None]
def rollout(candidates,act):
    code=(abs(act)+(act<0))[:,None,:,None]
    chosen=np.take_along_axis(candidates,code,axis=3)[:,:,:,0]
    return np.concatenate((np.zeros((*chosen.shape[:2],1)),chosen),axis=2)
def targets(x,y,tab,fee=.1,miss=-4.,factor=G):
    raw=rewards(y,fee);u=np.zeros((x.hr,3,3));a=np.zeros((len(x.time),3,2,2))
    for j in (3,2,1,0):
        can,a[j::4]=advance(u,raw,j,miss,factor)
        u=rollout(can,tab[j::4])
    return a[x.ix],u
def lin(X,Y):
    n=len(X);return np.linalg.solve(X.T@X/n+.5*np.eye(X.shape[1]),X.T@Y/n)
def pick(b,d):
    return np.where(b+abs(d)>0,np.where(d>=0,1,-1),0)
def fit_teacher(x,y):
    # No R14 fitted output or gate, no held date, no intercept subtraction.
    p=normalize(x);E,O=feats(x,p)
    U=np.zeros((x.hr,3,3));raw=rewards(y)
    for j in (3,2,1,0):
        can,adv=advance(U,raw,j)
        rows=x.j==j;ii=x.ix[rows]//4
        Y=adv[ii].mean(1)
        a=lin(E[rows],Y.mean(2))
        d=lin(O[rows],.5*(Y[:,:,0]-Y[:,:,1]))
        p[f'e{j}']=a;p[f'o{j}']=d
        act=np.zeros((x.hr,2),int)
        act[ii]=pick(E[rows]@a,O[rows]@d)
        U=rollout(can,act)
    return p
def teach(x,p):
    E,O=feats(x,p);t=np.zeros((x.hr*4,2),np.int8);q=np.zeros((x.nt,2,2))
    for j in range(4):
        r=x.j==j;b=E[r]@p[f'e{j}'];d=O[r]@p[f'o{j}']
        t[x.ix[r]]=pick(b,d);q[r]=np.stack((b+d,b-d),axis=2)
    return t,q
def crossfit(x,y):
    tab=np.zeros((len(x.time),2),np.int8);summary=[]
    for day in sorted(set(x.day)):
        keep=x.h!=day
        t,z=cut(x,y,keep)
        assert day not in t.day and day not in t.h
        p=fit_teacher(t,z)
        # Never send any payment to inference. Poison held-day receipts and rebuild the training slice.
        poison=y.copy();poison[(~keep).repeat(4)]=np.nan
        t2,z2=cut(x,poison,keep);v=fit_teacher(t2,z2)
        assert all(np.array_equal(p[n],v[n])for n in p)
        val,_=cut(x,poison,~keep)
        T,_=teach(val,p);tab[(~keep).repeat(4)]=T
        summary.append(dict(omitted_day=day,train_rows=t.nt,held_rows=val.nt,train_hours=t.hr,
            held_hours=val.hr,held_actions=int(abs(e.tape(val,T)).sum()),identical_after_censoring=True,
            teacher_digest=digest(np.concatenate([a.ravel()for a in p.values()]))))
    assert sum(a['held_rows']for a in summary)==x.nt
    return tab,summary
def fitblock(X,Y,method):
    n,d=X.shape
    t=time.process_time();nu=.5
    H=X.T@X/n+nu*np.eye(d);R=X.T@Y/n
    def grad(W):return X.T@(X@W-Y)/n+nu*W
    if method=='direct':W=np.linalg.solve(H,R);step=1
    else:
        W=np.zeros_like(R)
        if method=='adam':
            m=0.;v=0.
            for step in range(1,513):
                g=grad(W);m=.9*m+.1*g;v=.999*v+.001*(g*g)
                lr=.01*(.5+.5*np.cos(np.pi*(step-1)/512))
                W-=lr*m/(1-.9**step)/(np.sqrt(v/(1-.999**step))+1e-8)
        else:
            rate=1./np.linalg.eigvalsh(H)[-1]
            for step in range(1,17 if method=='gd16' else 50001):
                W-=rate*grad(W)
                if np.linalg.norm(grad(W))<1e-11:break
    elapsed=time.process_time()-t
    if method in ('direct','gd'):assert np.max(abs(grad(W)))<1e-9
    loss=.5*np.square(X@W-Y).sum()/n+nu*.5*np.square(W).sum()
    return W,dict(n=n,dim=d,steps=step,cpu=elapsed,objective=loss,residual=np.max(abs(grad(W))),success=True)
def nonlinear(X,Y,seed):
    t=time.process_time();d=X.shape[1];hidden=16;n=len(Y);nu=.02
    def unpack(v):return v[:d*hidden].reshape(d,hidden),v[d*hidden:].reshape(hidden,2)
    def fg(v):
        a,b=unpack(v)
        z=np.tanh(X@a);r=z@b-Y
        loss=np.sum(r*r)/(2*n)+nu/2*(v@v)
        grad=np.r_[(X.T@((r@b.T)*(1-z*z))).ravel(),(z.T@r).ravel()]/n+nu*v
        return loss,grad
    init=np.random.default_rng(seed).normal(0,.04,(d+2)*hidden)
    r=minimize(fg,init,jac=True,method='L-BFGS-B',options={'maxiter':6000,'maxcor':12,'ftol':1e-12,'gtol':1e-8})
    return unpack(r.x),dict(n=n,dim=d,steps=r.nit,cpu=time.process_time()-t,objective=r.fun,residual=abs(r.jac).max(),success=bool(r.success))
def student(x,A,method):
    # A[n,remaining-rights,direction] covers both counterfactual actions per right.
    w=old();net={};logs=[];support=0
    E=np.c_[x.e,np.ones(x.nt)]*x.p[:,None];O=x.f
    for j in range(4):
        keep=x.j==j
        for category,X,Y in [
            ('mean',E,A.mean(2)-x.b),
            ('diff',O,.5*(A[:,:,0]-A[:,:,1])-x.baseline)]:
            f=X[keep];r=Y[keep];key=f'{j}_{category}'
            if method.startswith('net'):
                (a,b),stats=nonlinear(f,r,1000*int(method[-1])+2*j+(category=='diff'))
                net[key+'_A']=a;net[key+'_B']=b;support+=a.size+b.size
            else:
                W,stats=fitblock(f,r,method)
                if category=='mean':
                    w[key+'_1']+=W[:-1];w[key+'_0']+=W[-1]
                else:w[key+'_1']+=W
                support+=W.size
            logs.append(dict(slot=j,component=category,input_sha=digest(f),residual_target_sha=digest(r),**stats))
    return w,net,logs,support
def infer(x,w,net,ablation='none'):
    e.decode(x,w);b=x.b.copy();d=x.baseline.copy()
    if net:
        E=np.c_[x.e,np.ones(x.nt)]*x.p[:,None]
        for j in range(4):
            rows=x.j==j
            for label,f,z in [('mean',E,b),('diff',x.f,d)]:
                key=f'{j}_{label}'
                z[rows]+=np.tanh(f[rows]@net[key+'_A'])@net[key+'_B']
    if ablation=='reverse':d=-d
    adv=np.stack((b+d,b-d),axis=2)
    q=adv.copy()
    if ablation!='ungated':q[x.p<.9]=-np.inf
    if ablation=='no_call':q[:,:,0]=-np.inf
    if ablation=='no_put':q[:,:,1]=-np.inf
    table=np.zeros((len(x.time),2),np.int8)
    table[x.ix]=np.array([0,1,-1],np.int8)[np.argmax(np.concatenate([np.zeros((x.nt,2,1)),q],axis=2),axis=2)]
    return table,adv
def freeze():
    pin()
    T=e.read('T');Y=e.pay(T)
    assert T.nt==509
    base=old();e.decode(T,base)
    cf,folds=crossfit(T,Y);e.save('folds',folds)
    teacher=fit_teacher(T,Y);it,_=teach(T,teacher)
    A,V=targets(T,Y,cf)
    assert np.isfinite(A).all()
    labels={'primary':A.mean(1),'nominal':A[:,1],
        'fee50':targets(T,Y,cf,fee=.50)[0].mean(1),
        'myopic':targets(T,Y,cf,factor=0.)[0].mean(1),
        'optimistic':targets(T,Y,cf,miss=4.)[0].mean(1),
        'insample':targets(T,Y,it)[0].mean(1)}
    arms={};data={};cost=[];fit=[];placement=[]
    for name,lab,method in [(n,'primary',n)for n in ('direct','gd','gd16','adam','net0','net1','net2')]+[(n,n,'direct')for n in labels if n!='primary']:
        w,m,rows,size=student(T,labels[lab],method)
        arms[name]=(w,m,'none')
        if name=='direct':
            placement=[k for k in w if not np.array_equal(w[k],base[k])]
            assert sum(base[k].size for k in placement)==1520
            assert all(k[1:] in ('_mean_1','_mean_0','_diff_1')for k in placement)
        if not m:
            assert size==1520 and all(np.array_equal(w[n],base[n])for n in w if n not in placement)
        for key,v in (m if m else {n:w[n]for n in placement}).items():data[name+'__'+key]=v
        fit.extend(dict(arm=name,**r)for r in rows)
        cost.append(dict(arm=name,target=lab,method=method,params=size,
            updates=sum(r['steps']for r in rows),cpu=sum(r['cpu']for r in rows),
            residual=max(r['residual']for r in rows),blocks_success=sum(r['success']for r in rows),
            train_objective=sum(r['objective']for r in rows),target_sha=digest(labels[lab])))
    for row in fit:
        if row['arm'] in ('gd','gd16','adam','net0','net1','net2'):
            a=next(z for z in fit if z['arm']=='direct' and z['slot']==row['slot']and z['component']==row['component'])
            assert (row['input_sha'],row['residual_target_sha'])==(a['input_sha'],a['residual_target_sha'])
    direct=arms[PRIMARY][0]
    same={n:max(abs(direct[k]-arms[n][0][k]).max()for k in placement)for n in ['gd','gd16','adam']}
    assert same['gd']<1.e-8
    arms['direct_f32']=({k:(v.astype('<f4').astype(float)if k in placement else v)for k,v in direct.items()},{},'none')
    arms.update({n:(direct,{},n)for n in ('reverse','no_call','no_put','ungated')})
    arms['parent']=(base,{},'none')
    e.save('training',cost);e.save('fit_blocks',fit)
    # Teacher and the entire training design are sealed before reading any post-T panel.
    for k,v in teacher.items():data['teacher__'+k]=v
    np.savez_compressed(OUT/'weights.npz',**data)
    np.savez_compressed(OUT/'targets.npz',table=cf,all_lags=A,suffix_roots=V,**labels)
    predictions={};checks=[]
    for k in 'T'+TEST:
        x=e.read(k)
        if k!='T':assert T.time.max()+1006000<x.time.min()
        assert not hasattr(x,'pay')
        offers={n:infer(x,*args)for n,args in arms.items()}
        offers['teacher']=teach(x,teacher);offers['wait']=(np.zeros((len(x.time),2),np.int8),np.zeros((x.nt,2,2)))
        p0,q0=offers[PRIMARY];z0=e.tape(x,p0)
        for n,(tab,adv) in offers.items():
            z=e.tape(x,tab);id=k+'__'+n
            predictions[id+'__actions']=z;predictions[id+'__table']=tab;predictions[id+'__adv']=adv
            checks.append(dict(panel=k,arm=n,states=x.nt,max_Q_delta=abs(adv-q0).max(),
                 branch_changes=np.count_nonzero(tab!=p0),path_changes=np.count_nonzero(z!=z0)))
            if n=='gd':assert np.array_equal(p0,tab)and np.max(abs(q0-adv))<1.e-8
    e.save('agreement',checks)
    np.savez_compressed(OUT/'predictions.npz',**predictions)
    e.report('frozen',dict(inputs={str(v.relative_to(ROOT)):e.sha(v)for v in [DATA,PARENT]},code=e.sha(__file__),
         parent_decoder=e.sha(LOC.parent/'neuron_work/experiment.py'),protocol=e.sha(LOC/'protocol.json'),
         material={n:e.sha(OUT/n) for n in ['weights.npz','targets.npz','predictions.npz','fit_blocks.csv']},
         parameter_differences=same,arms=list(offers),editable_tensors=placement,T_available_by_lag=np.sum(np.isfinite(Y[T.ix]).all(2),0).tolist(),
         T_fully_available=int(np.isfinite(Y[T.ix]).all((1,2)).sum()),T_rows=T.nt))
def score():
    meta=json.loads((OUT/'frozen.json').read_text())
    assert all(e.sha(OUT/key)==value for key,value in meta['material'].items())
    p=np.load(OUT/'predictions.npz');results=[];stress=[];fidelity=[]
    for k in 'T'+TEST:
        x=e.read(k);y=e.pay(x)
        z={n:p[k+'__'+n+'__actions']for n in meta['arms']}
        a,b=e.stresses(x,y,z);results.extend(a);stress.extend(b)
        ref=p[k+'__teacher__table'];teacher_values=targets(x,y,ref)[0].mean(1)
        for n in meta['arms']:
            table=p[k+'__'+n+'__table'];adv=p[k+'__'+n+'__adv']
            local,root=targets(x,y,table)
            fidelity.append(dict(panel=k,arm=n,teacher_suffix_mse=np.mean((adv-teacher_values)**2),
               self_suffix_mse=np.mean((adv-local.mean(1))**2),
               self_utility_mean=root[:,:,2].mean(),self_utility_worst=root[:,:,2].mean(0).min()))
    e.save('execution',results);e.save('stress',stress);e.save('fidelity',fidelity)
if __name__=='__main__':freeze();score()
