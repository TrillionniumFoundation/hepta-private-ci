"""Independent suffix reconstruction and solver readback. Timings are local CPU measurements."""
from train import *
import math,itertools
def rows(label):return list(csv.DictReader((OUT/(label+'.csv')).open()))
def remap(x,pay,table):
    # Enumerate paths rather than vectorizing the Bellman recursion.
    def follow(k,r,lag,first):
        trace=[];last=4*(k//4)+4
        for t in range(k,last):
            if r==0:break
            action=first if t==k else int(table[t,r-1])
            r-=abs(action)
            g,c=pay[t,lag]
            trace.append(0. if not action else action*g-c-.10)
        v=0.
        for u in trace[::-1]:v=max(-4.,min(4.,u+G*v))if np.isfinite(u)else -4.
        return v
    a=np.zeros((x.nt,3,2,2))
    for j,k in enumerate(x.ix):
        for l,r in itertools.product(range(3),[1,2]):
            keep=follow(k,r,l,0)
            for i,s in enumerate([1,-1]):a[j,l,r-1,i]=follow(k,r,l,s)-keep
    return a
def readback(x,q,features):
    # Independent reconstruction of the linear and nonlinear mechanisms.
    e.decode(x,features);feat=x.e;f=x.o
    def h(label):return feat@features[label+'_1']+features[label+'_0']
    p=h('gate').clip(.001,.999)
    adv=np.empty((x.nt,2,2));tab=np.zeros((len(x.time),2),np.int8)
    for j in range(4):
        use=x.j==j;prefix=str(j)+'_'
        b=p*(h('even')-x.cost[:,None]-.1+h(prefix+'mean'))+(1-p)*h(prefix+'hole').clip(-8.,0.)
        z=p*(f@(features['odd_1']+features[prefix+'diff_1']))
        if q:
            b+=np.tanh((p*np.c_[feat,np.ones(x.nt)])@q[prefix+'mean_A'])@q[prefix+'mean_B']
            z+=np.tanh((p*f)@q[prefix+'diff_A'])@q[prefix+'diff_B']
        adv[use]=np.stack([b+z,b-z],axis=2)[use]
    opts=np.where(p[:,None,:]>=.9,adv,-np.inf)
    tab[x.ix]=np.where(np.max(opts,2)>0,1-2*np.argmax(opts,2),0)
    return adv,tab
def direct_check(T,outcome,store):
    base=old();e.decode(T,base);err=0.;weights=0
    for j in range(4):
        use=T.j==j;u=outcome[use]
        for k,M,V in [('mean',T.p[:,None]*np.c_[T.e,np.ones(T.nt)],u.mean(2)-T.b[use]),
                      ('diff',T.f,.5*(u[:,:,0]-u[:,:,1])-T.baseline[use])]:
            X=M[use];n,d=X.shape
            aug=np.vstack([X,np.eye(d)*np.sqrt(.5*n)])
            W=np.linalg.lstsq(aug,np.vstack([V,np.zeros((d,2))]),rcond=None)[0]
            key=f'{j}_{k}_1'
            got=store['direct__'+key]-base[key]
            if k=='mean':
                tag=f'{j}_mean_0'
                got=np.vstack([got,store['direct__'+tag]-base[tag]])
            weights+=W.size
            err=max(err,np.max(abs(got-W)))
    assert err<1e-10 and weights==1520
    return err
def benchmark(T,Y):
    # Shared target-generation work is timed separately without the independent contamination checks.
    def assemble():
        tab=np.zeros((len(T.time),2),np.int8)
        for day in np.unique(T.day):
            keep=T.h!=day;t,z=cut(T,Y,keep);v,_=cut(T,Y,~keep)
            table,_=teach(v,fit_teacher(t,z))
            tab[(~keep).repeat(4)]=table
        return targets(T,Y,tab)[0].mean(1)
    out=[];e.decode(T,old())
    methods=['direct','gd','adam','gd16']
    for cycle in range(10):
        times={};start=time.process_time();a=time.perf_counter()
        v=assemble();wall=time.perf_counter()-a;cpu=time.process_time()-start
        assert digest(v)==rows('training')[0]['target_sha']
        order=np.random.default_rng(1729+cycle).permutation(methods)
        for n in order:
            start=time.process_time();a=time.perf_counter()
            w,_,_,_=student(T,v,n)
            z=time.perf_counter()-a;c=time.process_time()-start
            if cycle:out.append(dict(trial=cycle,arm=n,fitting_cpu=c,fitting_wall=z,labels_cpu=cpu,labels_wall=wall,
                                combined_cpu=c+cpu,combined_wall=z+wall))
    e.save('benchmark',out)
    summary=[]
    for n in methods:
        sel=[r for r in out if r['arm']==n]
        summary.append(dict(arm=n,**{col:np.median([r[col]for r in sel])for col in list(sel[0])[2:]}))
    e.save('medians',summary)
def evaluate():
    meta=json.loads((OUT/'frozen.json').read_text());assert meta['code']==e.sha(LOC/'train.py')
    assert all(e.sha(OUT/f)==h for f,h in meta['material'].items())
    predictions=dict(np.load(OUT/'predictions.npz'));weights=dict(np.load(OUT/'weights.npz'))
    target=dict(np.load(OUT/'targets.npz'));T=e.read('T');Y=e.pay(T)
    explicit=remap(T,Y,target['table'])
    err=np.max(abs(explicit-target['all_lags']));assert err<1e-10
    werr=direct_check(T,explicit.mean(1),weights)
    props=dict(training_target_error=err,independent_svd_error=werr,
               action_lag_right_targets=explicit.size,unchanged_parent_tensors=len(old())-len(meta['editable_tensors']))
    maximal=0.;income=0.;cells=0;confirm=0;profiles=[]
    score=rows('stress');sides=[]
    for k in 'T'+TEST:
        x=e.read(k);y=e.pay(x);ds=np.unique(x.h)
        delete=np.stack([~np.isin(x.h,u)for u in itertools.combinations(ds,2)])
        base=old()
        for name in ['direct','gd','gd16','adam','direct_f32','net0','net1','net2','parent','nominal','fee50','myopic','insample','optimistic']:
            tag='direct' if name=='direct_f32'else name
            edited={key[len(tag)+2:]:v for key,v in weights.items()if key.startswith(tag+'__')}
            net=name.startswith('net');use=dict(base)
            if not net:
                if name!='parent':assert set(edited)==set(meta['editable_tensors'])
                if name=='direct_f32':edited={key:v.astype('f4').astype(float)for key,v in edited.items()}
                use.update(edited)
            adv,table=readback(x,edited if net else {},use)
            ref=k+'__'+name+'__'
            maximal=max(maximal,np.max(abs(adv-predictions[ref+'adv'])))
            assert np.array_equal(table,predictions[ref+'table'])
            confirm+=x.nt
        e.decode(x,base)
        planned=predictions[k+'__direct__actions']
        for label in ('parent','call_only','put_only','same','reverse'):
            out=planned.copy();r=np.full(x.hr,2)
            hi=np.full((len(out),2),0.)
            hi[x.ix]=x.baseline
            for j in range(4):
                ix=np.arange(j,len(out),4);side=out[ix]
                old_direction=np.where(hi[ix,r-1]>=0,1,-1)
                control={'parent':old_direction,'call_only':1,'put_only':-1,'same':side,'reverse':-side}[label]
                out[ix]=np.where(side!=0,control,0);r-=abs(side)
            assert np.array_equal(abs(planned),abs(out))
            item=e.stresses(x,y,{'parent':planned,label if label!='parent'else 'old':out})[0][1]
            sides.append(dict(panel_id=k,direction=label,**item))
        for n in meta['arms']:
            prefix=k+'__'+n+'__';tab=predictions[prefix+'table']
            q=predictions[prefix+'adv'];trace=[]
            for h in range(x.hr):
                r=2
                for j in range(h*4,h*4+4):
                    u=int(tab[j,r-1]) if r else 0;r-=abs(u)
                    trace.append(u)
            act=np.array(trace);assert np.array_equal(act,predictions[prefix+'actions'])
            for rec in [s for s in score if s['panel']==k and s['arm']==n]:
                l=[1,250,1000].index(int(rec['delay']));fee=float(rec['fee'])
                g,c=y[:,l].T;cash=np.where(act==0,0.,act*g-c-fee)
                assert int(rec['holes'])==np.sum(~np.isfinite(cash))
                # First aggregate by omission and recompute low/high values on the same tape.
                known=np.nansum(cash.reshape(-1,4),1)
                lo=hi=np.zeros(x.hr)
                for j in [3,2,1,0]:
                    lo=np.fmax(-4.,np.minimum(4.,cash[j::4]+lo*15/16))
                    hi=np.fmin(4.,np.maximum(-4.,cash[j::4]+hi*15/16))
                wc=(delete@known/delete.sum(1)).min();wu=(delete@lo/delete.sum(1)).min()
                income=max(income,max(abs(float(rec[n])-v)for n,v in [('known_cash',known.sum()),('lower',lo.mean()),
                     ('upper',hi.mean()),('known_cash_floor',wc),('utility_floor',wu)]))
                assert bool(int(rec['passed']))==(wc>0 and wu>0 and int(rec['holes'])==0)
                cells+=1
    assert maximal<1e-10 and income<1e-10 and cells==1680
    e.save('same_schedule',sides)
    props.update(readout_rows=confirm,max_Q_difference=maximal,score_rows=cells,max_stress_difference=income)
    # Buffer-local rollback after the full paired failure. This is not a deployment test.
    state=old();parent={k:v.copy()for k,v in state.items()}
    def fp(w):return hashlib.sha256(b''.join(w[k].tobytes()for k in sorted(w))).hexdigest()
    before=fp(state)
    for key in meta['editable_tensors']:state[key][:]=weights['direct__'+key]
    mid=fp(state);assert mid!=before
    passed=all(r['passed']=='1'for r in score if r['arm']=='direct'and r['panel']!='T')
    if not passed:
        for k in state:state[k][:]=parent[k]
    after=fp(state)
    assert after==before and not passed
    props.update(accepted=passed,before=before,candidate=mid,after=after,isolated_buffer=True)
    pin();e.report('verification',props);print(props,flush=True)
    benchmark(T,Y)
if __name__=='__main__':evaluate()
