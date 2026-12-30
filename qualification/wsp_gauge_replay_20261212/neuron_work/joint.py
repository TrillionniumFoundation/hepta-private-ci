"""Shared gate and continuation-weight synthesis. Keep ex-post and train-only arms separate."""
from experiment import *
from scipy.optimize import linprog
from scipy.sparse import csr_matrix
from fractions import Fraction as Q
MARGIN=1./128
def source():
    return {k[5:]:v for k,v in np.load(ROOT/'R14/interaction/weights.npz').items()if k.startswith('edit_')}
def train_input(k):
    x=read(k);decode(x,source());y=pay(x)[x.ix]
    # Compute payoffs only on the training panels specified by that arm.
    g,c=y.transpose(2,0,1)
    net=(g[:,:,None]*[1.,-1.]-c[:,:,None]-.5).min(1)
    net[~np.isfinite(net)]=-1.e20
    x.best=net.max(1);x.side=1-2*np.argmax(net,1)
    return x
def shift(train,mode):
    w=source()
    if mode=='parent':return w,dict(axis=-1,delta=0.)
    if mode=='oracle':
        vec=np.load(OUT/'gate_words.npz')['k1']
        out=dict(w);out['gate_0']=vec[-1:];out['gate_1']=vec[:-1,None]
        change=vec-np.r_[w['gate_1'][:,0],w['gate_0']]
        assert np.count_nonzero(change)==1
        return out,dict(axis=int(np.flatnonzero(change)[0]),delta=float(change.sum()))
    # Smallest absolute tested one-coordinate displacement giving every training date at least
    # one complete positive candidate. Include intercept and both signs. No future panels.
    candidates=[]
    for a in range(130):
        for sign in (-1,1):
            lower=0.;upper=np.inf;feasible=True;boundaries=[0.]
            for x in train:
                E=np.c_[x.e,np.ones(x.nt)];q=E@np.r_[w['gate_1'][:,0],w['gate_0']]
                good=(x.best>0)&(sign*E[:,a]>0)
                boundaries.extend([float(z)for z in ((.90+1e-8-q[good])/(sign*E[good,a])) if z>0])
            grid=np.asarray(sorted(set(boundaries)))
            use=np.ones(len(grid),bool)
            for x in train:
                E=np.c_[x.e,np.ones(x.nt)];q=E@np.r_[w['gate_1'][:,0],w['gate_0']]
                for d in np.unique(x.day):
                    take=(x.day==d)&(x.best>0)
                    use&=(q[take,None]+sign*(E[take,None,a]*grid[None,:])>=.90+1e-10).any(0)
            if use.any():candidates.append((grid[use][0],a,sign))
    size,idx,sgn=min(candidates)
    u=np.r_[w['gate_1'][:,0],w['gate_0']];u[idx]+=size*sgn
    w['gate_0']=u[-1:];w['gate_1']=u[:-1,None]
    return w,dict(axis=int(idx),delta=float(size*sgn))
def targets(x,rule):
    assert hasattr(x,'best')
    tab=np.zeros((x.nt,2),int)
    for d in np.unique(x.day):
        rows=np.flatnonzero((x.day==d)&(x.best>0)&(x.p>=.90))
        if not len(rows):continue
        if rule=='old_side':
            old_sign=np.where(x.baseline[:,1]>=0,1,-1)
            matched=rows[old_sign[rows]==x.side[rows]]
            if len(matched):rows=matched
        gain=np.minimum(4,x.best[rows])*G**x.j[rows]
        i=rows[np.argmax(gain)]
        tab[i,1]=x.side[i]
    return tab
def system(train,j,r,rule):
    A=[];B=[];labels=[]
    for x in train:
        target=targets(x,rule)
        for i in np.flatnonzero((x.j==j)&(x.p>=.9)):
            # Coefficients for additive edits to the common and odd continuation only.
            e=x.p[i]*np.r_[x.e[i],1.];o=x.f[i]
            s=target[i,r];b=x.b[i,r];z=x.baseline[i,r]
            if s==0:
                A.extend([np.r_[e,o],np.r_[e,-o]])
                B.extend([-MARGIN-b-z,-MARGIN-b+z])
            else:
                A.extend([-np.r_[e,s*o],-np.r_[np.zeros(130),s*o]])
                B.extend([b+s*z-MARGIN,s*z-MARGIN])
            labels.append((x.key,i,s))
    return np.asarray(A),np.asarray(B),labels
def lp(A,b):
    n=A.shape[1]
    if b.min()>=0:return np.zeros(n),0.,0.,0
    mat=csr_matrix(np.c_[A,-A])
    res=linprog(np.ones(2*n),A_ub=mat,b_ub=b,method='highs-ds',options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
    assert res.success,res.message
    delta=res.x[:n]-res.x[n:]
    assert np.max(A@delta-b)<1.e-7
    dual=-res.ineqlin.marginals
    return delta,float(abs(delta).sum()),float(-dual@b/max(1.,abs(dual@A).max())),res.nit
def synth(train,mode,rule):
    old=source();w,meta=shift(train,mode)
    for x in train:decode(x,w)
    expected={x.key:targets(x,rule)for x in train};stats=[]
    for j in range(4):
        for r in range(2):
            A,b,labels=system(train,j,r,rule)
            u,l1,lower,it=lp(A,b)
            for name,v in [('mean_1',u[:129]),('mean_0',u[129]),('diff_1',u[130:])]:
                key=str(j)+'_'+name
                if w[key] is old[key]:w[key]=w[key].copy()
                w[key][...,r]+=v
            stats.append(dict(slot=j,right=r+1,states=len(labels),positive=sum(a[2]!=0 for a in labels),support=np.count_nonzero(u),
                     l1=l1,dual_approx=lower,lp_steps=it,max_violation=np.max(A@u-b)))
    for x in train:
        decode(x,w)
        tab=action(x,x.baseline)
        assert np.array_equal(tab[x.ix],expected[x.key])
    shape=sum(int(np.count_nonzero(w[key]!=old[key]))for key in w)
    meta.update(changed=shape,l2=float(np.sqrt(sum(np.square(w[key]-old[key]).sum()for key in w))),
        l1=float(sum(abs(w[key]-old[key]).sum()for key in w)),training_rows=sum(len(x.ix)for x in train))
    return w,meta,stats
def work():
    trials=[('T_gate','T','train','value'),('T_old','T','parent','value'),
            ('TN_gate','TN','train','value'),('TN_old','TN','parent','value'),
            ('full_oracle','NDYWXZ','oracle','value'),('side_oracle','NDYWXZ','oracle','old_side')]
    fit=[];systems=[];cache={};weights={};rank=[];stats=[];baseline=source()
    for name,panels,mode,rule in trials:
        group=[train_input(k)for k in panels]
        begin=time.process_time()
        w,m,detail=synth(group,mode,rule)
        print(name,m,flush=True)
        fit.append(dict(arm=name,train=panels,gate=mode,rule=rule,**m,cpu=time.process_time()-begin))
        systems.extend(dict(arm=name,**s)for s in detail)
        for key,value in w.items():
            if np.any(value!=baseline[key]):weights[name+'__'+key]=value
        # Two intervention controls: freeze the new continuation or the new gate.
        for ablation in ('joint','gate_only','downstream_only'):
            current={q:(v if ablation=='joint' or (q.startswith('gate_')==(ablation=='gate_only'))else baseline[q])for q,v in w.items()}
            for k in 'TNDYWXZ':
                x=read(k);decode(x,current)
                z=tape(x,action(x,x.baseline))
                cache[name+'__'+ablation+'__'+k]=z
    np.savez_compressed(OUT/'joint_words.npz',**weights)
    np.savez_compressed(OUT/'joint_tapes.npz',**cache)
    save('joint_fit',fit);save('joint_systems',systems)
    for name,panels,mode,rule in trials:
        for k in 'TNDYWXZ':
            x=read(k);y=pay(x)
            control={a:cache[name+'__'+a+'__'+k] for a in ('joint','gate_only','downstream_only')}
            decode(x,baseline);control['parent']=tape(x,action(x,x.baseline))
            out,raw=stresses(x,y,control)
            if mode=='oracle':scope='posthoc' if k in panels else 'earlier_unseen'
            elif k in panels:scope='train'
            else:
                assert max(read(n).time.max()for n in panels)+1006000<x.time.min()
                scope='chronological'
            stats.extend(dict(trial=name,scope=scope,**m)for m in out)
    save('joint_score',stats)
    report('joint_manifest',dict(words=sha(OUT/'joint_words.npz'),actions=sha(OUT/'joint_tapes.npz'),program=sha(__file__),
        read_only=all(sha(ROOT/f)==v for f,v in FILES.items()),margin=MARGIN))
if __name__=='__main__':work()
