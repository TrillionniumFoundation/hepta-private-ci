"""Lock every choice on held actors 48..63, then replay on the 27 test actors."""
from .editor import (np,Editor,initial,prepare,data,design,solve,SEEDS,PENS,GAINS,R,DOMAINS,
                     TUNED,METHODS,LINK,BUDGET)
from joint.inference import flip,holm
from pathlib import Path
from time import perf_counter as clock
import csv,hashlib,argparse


OUT=Path(__file__).resolve().parent
MODES=('hx','leak')
ORDERS=(False,True)
# The family is fixed before test scoring. Differences always mean first minus second.
PAIRS=(('shared','frozen'),('shared','latest'),('shared','prox'),('orth','shared'),
       ('joint','shared'),('capped','joint'),('capped','orth'),('paired_copy','orth'),
       ('augmented','shared'),('hx','leak'))


def save(path,rows):
    with path.open('w',newline='') as fp:
        f=csv.DictWriter(fp,list(rows[0]),lineterminator='\n')
        f.writeheader()
        f.writerows(rows)


def read(path):
    with path.open() as fp:
        return list(csv.DictReader(fp))


def train(data0,method,pen,gain,rev,verify=False):
    x,y,batches,query,labels,actors=data0
    base=initial(x,y,pen)
    tic=clock()
    model=Editor(method,x,y,base,pen,gain)
    setup=clock()-tic
    records=[];preds=[model.predict(query)]
    source=[]
    for j,(m,z,t) in enumerate(batches[::-1] if rev else batches):
        tic=clock()
        model.edit(m,z,t)
        sec=clock()-tic
        preds.append(model.predict(query))
        paired=model.weights()[0]
        drift=np.sqrt(np.mean(np.sum((x@(paired-base))**2,axis=1)))
        if method=='capped':
            assert drift<=BUDGET+1.e-9
        if method in ('orth','paired_copy','frozen'):
            assert np.array_equal(paired,base)
        records.append((setup,sec,model.bytes(),drift,model.dual))
        if verify and method in ('shared','woodbury','paired_copy','joint','capped'):
            split=method in ('joint','capped')
            source.append((design(m,z,split),t))
            a=np.vstack([z for z,t in source])
            b=np.vstack([t for z,t in source])
            block=np.hstack((x,np.zeros_like(x))) if split else x
            factor=1. if split else gain
            ridge=np.diag(np.repeat([pen,pen/gain],2*R)) if split else pen*np.eye(2*R)
            mat=ridge+block.T@block+factor*a.T@a
            rhs=block.T@y+factor*a.T@b
            if method=='capped':
                mat[:2*R,:2*R]+=model.dual*(x.T@x/len(x))
                rhs[:2*R]+=model.dual*(x.T@x/len(x))@base
            np.testing.assert_allclose(model.w,solve(mat,rhs),atol=2.e-9,rtol=0.)
    return np.stack(preds),np.array(records)


def fit(root,out):
    x,y,people=data(root)
    # Structural barrier. Hyperparameter selection has no access to the last 540 rows.
    x,y,people=x[:767],y[:767],people[:767]
    lock=[];grid=[]
    for mode in MODES:
        datasets=[prepare(x,y,people,s,slice(575,767),mode) for s in SEEDS]
        def initial_loss(d,pen):
            w=initial(d[0],d[1],pen)
            return np.mean(np.sum((np.hstack(d[3])@w-d[4])**2,axis=1))
        stage=[dict(mode=mode,method='base',pen=p,gain=1.,
                    loss=np.mean([initial_loss(d,p) for d in datasets])) for p in PENS]
        grid+=stage
        pen=min(stage,key=lambda r:r['loss'])['pen']
        best={'frozen':1.}
        for name in TUNED:
            rows=[]
            for g in GAINS:
                risk=[]
                for d in datasets:
                    for rev in ORDERS:
                        z,_=train(d,name,pen,g,rev)
                        risk.append(np.mean(np.sum((z[1:]-d[4])**2,axis=-1)))
                rows.append(dict(mode=mode,method=name,pen=pen,gain=g,loss=np.mean(risk)))
            best[name]=min(rows,key=lambda r:r['loss'])['gain']
            grid+=rows
        for name in METHODS:
            gain=best[LINK.get(name,name)]
            lock.append(dict(mode=mode,method=name,pen=pen,gain=gain,source=LINK.get(name,name)))
        print(mode,pen,best,flush=True)
    save(out/'development.csv',grid)
    save(out/'lock.csv',lock)


def by_actor(p,y,a):
    # p shape [seed,order,time,mask,sample,class]. Group samples first,
    # never treat seeds, masks, batch orders or overlapping clips as independent.
    acc=(p.argmax(-1)==y.argmax(-1))
    loss=np.sum((p-y)**2,axis=-1)
    drift=np.sum((p-p[:,:,:1])**2,axis=-1)
    change=(p.argmax(-1)!=p[:,:,:1].argmax(-1))
    z=np.stack([acc,loss,drift,change],axis=-1)
    return np.stack([z[...,a==m,:].mean(-2) for m in np.unique(a)],axis=-2)


def paired(actor):
    # The last HX/Leak comparison uses the same constrained architecture.
    rows=[]
    ids=np.random.default_rng(621377).integers(0,27,(25000,27))
    for left,right in PAIRS:
        if left=='hx':
            a,b=actor['hx','capped'],actor['leak','capped']
            left,right='hx/capped','leak/capped'
        else:
            a,b=actor['hx',left],actor['hx',right]
        for j,domain in enumerate(DOMAINS):
            for k,metric in enumerate(('accuracy_pp','loss_reduction')):
                diff=(a[-1,j,:,k]-b[-1,j,:,k])*(100 if k==0 else -1)
                lo,hi=np.quantile(np.mean(diff[ids],axis=1),[.025,.975])
                rows.append(dict(first=left,second=right,mask=domain,metric=metric,mean=diff.mean(),
                        lo=lo,hi=hi,p=flip(diff),wins=int(sum(diff>1.e-10)),
                        ties=int(sum(abs(diff)<=1.e-10)),losses=int(sum(diff< -1.e-10))))
    for row,q in zip(rows,holm(np.array([r['p'] for r in rows]))):
        row['p_holm']=q
    return rows


def release(root,out):
    rows=read(out/'lock.csv')
    assert len(rows)==len(MODES)*len(METHODS)
    x,y,a=data(root)
    assert len(x)==1307 and len(np.unique(a[767:]))==27
    summary=[];paths=[];cost=[];actors={};integrity=[]
    for mode in MODES:
        start=clock()
        datasets=[prepare(x,y,a,s,slice(767,None),mode) for s in SEEDS]
        prep=(clock()-start)/len(SEEDS)
        reference=None
        for lock in [r for r in rows if r['mode']==mode]:
            name=lock['method']
            pen,gain=float(lock['pen']),float(lock['gain'])
            result=[train(d,name,pen,gain,rev,verify=True) for d in datasets for rev in ORDERS]
            preds=np.stack([p for p,m in result]).reshape(len(SEEDS),2,9,3,540,4)
            rec=np.stack([m for p,m in result])
            if reference is None:
                reference=preds[:,:,0].copy()
            np.testing.assert_allclose(preds[:,:,0],reference,atol=1.e-12)
            if name=='shared':
                common=preds
            if name=='woodbury':
                np.testing.assert_allclose(common,preds,atol=1.e-10,rtol=0.)
            if name=='paired_copy':
                np.testing.assert_allclose(common[:,:,:,1:],preds[:,:,:,1:],atol=1.e-10,rtol=0.)
            disagreement=(preds[:,0,-1].argmax(-1)!=preds[:,1,-1].argmax(-1))
            maxgap=np.max(abs(preds[:,0,-1]-preds[:,1,-1]))
            if name not in ('latest','prox'):
                assert maxgap<1.e-9
            grouped=by_actor(preds,y[767:],a[767:]).mean((0,1))
            actors[mode,name]=grouped
            for j,domain in enumerate(DOMAINS):
                initial=grouped[0,j].mean(0)
                final=grouped[-1,j].mean(0)
                forgetting=(np.max(grouped[:,j,:,0].mean(1))-final[0])*100
                summary.append(dict(mode=mode,method=name,mask=domain,accuracy=final[0],loss=final[1],
                  gain_pp=100*(final[0]-initial[0]),loss_reduction=initial[1]-final[1],
                  changed=final[3],rms=np.sqrt(final[2]),peak_to_end_pp=forgetting,
                  order_disagreement=disagreement[:,j].mean()))
                for t in range(9):
                    acc,risk,drift,changed=grouped[t,j].mean(0)
                    paths.append(dict(mode=mode,method=name,mask=domain,step=t,accuracy=acc,
                                      loss=risk,rms=np.sqrt(drift),changed=changed))
            cost.append(dict(mode=mode,method=name,feature_eval_s=prep,setup_ms=np.median(rec[:,0,0])*1.e3,
                             update_ms=np.median(rec[:,:,1])*1.e3,all8_ms=np.median(rec[:,:,1].sum(1))*1.e3,
                             persistent_bytes=int(rec[0,0,2]),old_rms_max=rec[:,:,3].max(),
                             active=sum(rec[:,:,4].reshape(-1)>0),order_max=maxgap))
            integrity.append(dict(mode=mode,method=name,runs=len(result),
                hash=hashlib.sha256(preds.astype('<f8').tobytes()).hexdigest()))
            print(mode,name,np.round(grouped[-1,:,:,0].mean(-1),5),round(maxgap,6),flush=True)
    save(out/'summary.csv',summary)
    save(out/'curves.csv',paths)
    save(out/'cost.csv',cost)
    save(out/'integrity.csv',integrity)
    save(out/'paired.csv',paired(actors))
    # Save only aggregate per-actor metrics for the primary group tests.
    for mode in MODES:
        values=[]
        for m in METHODS:
            for j,domain in enumerate(DOMAINS):
                for i,v in enumerate(actors[mode,m][-1,j]):
                    values.append(dict(method=m,mask=domain,group=i,accuracy=v[0],loss=v[1]))
        save(out/(mode+'_actor.csv'),values)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--out',type=Path,default=OUT)
    parser.add_argument('--release',action='store_true')
    args=parser.parse_args()
    args.out.mkdir(exist_ok=True,parents=True)
    if args.release:
        release(args.root,args.out)
    else:
        fit(args.root,args.out)
