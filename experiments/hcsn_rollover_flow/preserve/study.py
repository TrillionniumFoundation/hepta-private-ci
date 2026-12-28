"""Leave all update-study hyperparameters fixed. Report every budget, with no ranking rule."""
from .ball import (np,Profile,METHODS,RADII,certify,gap_scores,guarantee,pair_fit,
                   solve,trust,R,Fraction)
from update.study import (read,save,Path,hashlib,clock,SEEDS,ORDERS,DOMAINS,
                          data,prepare,Editor,flip,holm,argparse)
from update.study import OUT as BASE


OUT=Path(__file__).resolve().parent
LOCK='fccec3aa7e5ffc564688ff3fbb776a2afea851d32fc3e0ebb0617b46d3dd43bc'
CONTRASTS=(('pair_0.03','rms'),('pair_0.03','copy_joint'),('pair_0.03','frobenius'),
           ('scale','copy_joint'),('fixed','copy_joint'),('copy_joint','copy_shared'))


def settings():
    path=BASE/'lock.csv'
    assert hashlib.sha256(path.read_bytes()).hexdigest()==LOCK
    chosen={r['method']:(float(r['pen']),float(r['gain'])) for r in read(path) if r['mode']=='hx'}
    assert chosen['capped']==chosen['joint']
    return chosen


def project(root,seed,rev,save_step):
    cfg=settings()
    pen,gain=cfg['joint']
    x,y,a=data(root)
    z,t,stream,views,labels,group=prepare(x,y,a,seed,slice(767,None),'hx')
    query=np.hstack(views)
    model=Profile(z,t,pen,gain)
    old=model.old
    gap,power=gap_scores(query,old)
    backup=Editor('paired_copy',z,t,old,*cfg['paired_copy'])
    baseline=query@old
    initial_decision=baseline.argmax(1)
    n0=len(z)
    output={}
    for step,(m,u,v) in enumerate(stream[::-1] if rev else stream,1):
        backup.edit(m,u,v)
        tic=clock()
        model.add(m,u,v)
        A,B,factors=model.eliminate()
        H=B-A@old
        prep=clock()-tic
        joint=solve(A,B)
        for method in METHODS:
            start=clock()
            scale=1.
            gap_est=0.
            evaluations=0
            eps=None
            if method=='joint':
                w=joint
            elif method=='rms':
                w,_=trust(A,B,model.s/n0,old)
            elif method=='scale':
                scale=max(1.e-6,np.sum(old*B)/np.sum(old*(A@old)))
                w=scale*old
            elif method=='frobenius':
                eps=.03
                w,_=trust(A,B,4*np.eye(2*R),old,radius=eps*(1.-1.e-10))
            elif method.startswith('pair_'):
                eps=float(method.split('_')[1])
                w,gap_est,evaluations=pair_fit(A,H,old,eps)
            else:
                w=old
            if method=='frozen':
                mono=old
            elif method=='copy_joint':
                mono=joint+model.recover(joint,factors)
            elif method=='copy_shared':
                mono=backup.w
            else:
                mono=w+model.recover(w,factors)
            elapsed=clock()-start
            tic=clock()
            bound2=certify(w,old,eps,method=='frobenius')
            if method=='scale':
                # Deploy the scalar separately. Its positive sign preserves all
                # decisions, even at ties. Do not round the scaled weight columns.
                bound2=certify(old,np.zeros_like(old))*((Fraction(float(scale))-1)**2)
                safe=np.ones(len(gap),bool)
                full=scale*baseline
            else:
                safe=guarantee(gap,power,bound2)
                if w is old:
                    safe[:]=True
                full=query@w
            verify=clock()-tic
            changed=full.argmax(1)!=initial_decision
            assert not (changed & safe).any()
            if method=='copy_joint':
                np.testing.assert_array_equal(mono,joint+model.recover(joint,factors))
            if method in ('fixed','copy_joint','copy_shared','scale'):
                assert not changed.any()
            if method in ('frozen','fixed','copy_joint','copy_shared'):
                np.testing.assert_array_equal(full,baseline)
            pred=np.stack((full,views[0]@mono[:R],views[1]@mono[R:]))
            extra=model.cost_increase(w,mono,joint,A,factors)
            assert extra>=-1.e-11
            source=np.sqrt(np.mean(np.sum((z@(w-old))**2,axis=1)))
            if method=='rms':
                assert source<=.030000001
            if save_step is not None:
                save_step.append(dict(seed=seed,reverse=int(rev),step=step,method=method,
                     n=model.n,coverage=np.mean(safe),changed=np.mean(changed),alpha=scale,
                     source_rms=source,max_pair=np.sqrt(float(bound2)),extra=extra,
                     gap=gap_est,calls=evaluations,prep_ms=1000*prep,
                     solve_ms=1000*elapsed,check_ms=1000*verify))
            if step==8:
                output[method]=(pred.copy(),extra,bound2)
    return output,labels,group


def stats(records):
    rows=[]
    for method in METHODS:
        r=[k for k in records if k['method']==method]
        final=[k for k in r if k['step']==8]
        def avg(key):
            return np.mean([v[key] for v in final])
        def med(key):
            return np.median([v[key] for v in r])
        report=method in ('rms','scale','frobenius') or method.startswith('pair_')
        rows.append(dict(method=method,runs=len(final),guaranteed=avg('coverage'),
                         changed=avg('changed'),max_pair=max(v['max_pair'] for v in final),
                         source_rms_max=max(v['source_rms'] for v in r),
                         excess=avg('extra'),dual_gap_max=max(v['gap'] for v in r),
                         calls=med('calls'),profile_ms=med('prep_ms'),
                         solve_ms=med('solve_ms') if report else '',check_ms=med('check_ms'),
                         min_scale=min(v['alpha'] for v in r),max_scale=max(v['alpha'] for v in r)))
    return rows


def paired(actors):
    rows=[]
    ids=np.random.default_rng(621377).integers(0,27,(25000,27))
    for x,y in CONTRASTS:
        for j,mask in enumerate(DOMAINS):
            for k,name in enumerate(('accuracy_pp','loss_reduction')):
                diff=(actors[x][j,:,k]-actors[y][j,:,k])*(100 if k==0 else -1)
                lo,hi=np.quantile(np.mean(diff[ids],axis=1),[.025,.975])
                rows.append(dict(first=x,second=y,mask=mask,metric=name,mean=diff.mean(),
                        lo=lo,hi=hi,p=flip(diff),wins=int(sum(diff>1.e-10)),
                        ties=int(sum(abs(diff)<=1.e-10)),losses=int(sum(diff< -1.e-10))))
    for row,q in zip(rows,holm(np.array([r['p'] for r in rows]))):
        row['p_holm']=q
    return rows


def run(root,out):
    steps=[];cases=[]
    for seed in SEEDS:
        for rev in ORDERS:
            result,y,group=project(root,seed,rev,steps)
            cases.append(result)
        print(seed,'verified',len(steps),flush=True)
    score={};actors={};summary=[];by_person=[]
    raw=read(BASE/'summary.csv')
    for name in METHODS:
        score[name]=np.stack([r[name][0] for r in cases])
        p=score[name]
        assert p.shape==(10,3,540,4)
        baseline=score['frozen']
        hit=(p.argmax(-1)==y.argmax(-1))
        loss=np.sum((p-y)**2,axis=-1)
        drift=np.sum((p-baseline)**2,axis=-1)
        changed=p.argmax(-1)!=baseline.argmax(-1)
        z=np.stack((hit,loss,drift,changed),-1).mean(0)
        actors[name]=np.stack([z[:,group==i].mean(1) for i in np.unique(group)],1)
        for j,mask in enumerate(DOMAINS):
            acc,risk,d2,change=actors[name][j].mean(0)
            order_gap=np.max(abs(p[::2,j]-p[1::2,j]))
            summary.append(dict(method=name,mask=mask,accuracy=acc,loss=risk,
                         drift_rms=np.sqrt(d2),changed=change,order_max=order_gap))
            for i,(a,b,_,_) in enumerate(actors[name][j]):
                by_person.append(dict(method=name,mask=mask,group=i,accuracy=a,loss=b))
            if name in ('frozen','joint','rms','copy_shared'):
                compare={'rms':'capped','copy_shared':'paired_copy'}.get(name,name)
                ref=next(row for row in raw if row['mode']=='hx' and row['method']==compare and row['mask']==mask)
                np.testing.assert_allclose([acc,risk],[float(ref['accuracy']),float(ref['loss'])],atol=1.e-10)
    np.testing.assert_array_equal(score['copy_joint'][:,1:],score['joint'][:,1:])
    save(out/'summary.csv',summary)
    save(out/'actors.csv',by_person)
    save(out/'protection.csv',stats(steps))
    save(out/'paired.csv',paired(actors))
    # Aggregate each prefix over the ten runs, avoiding per-clip data.
    path=[]
    for name in METHODS:
        for step in range(1,9):
            rows=[r for r in steps if r['method']==name and r['step']==step]
            path.append(dict(method=name,step=step,
              **{k:np.mean([r[k] for r in rows]) for k in ('coverage','changed','source_rms','extra','alpha')},
              pair_max=max(r['max_pair'] for r in rows),dual_gap_max=max(r['gap'] for r in rows)))
    save(out/'curves.csv',path)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--out',type=Path,default=OUT)
    args=p.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    run(args.root,args.out)
