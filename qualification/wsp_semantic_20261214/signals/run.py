"""Offline prospective-order state comparisons on the pinned historical archive."""
import io,json,hashlib,os,sys,time,itertools,base64,zlib
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from state import state,select

SOURCE='0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25'
G=15/16
FAMILIES=['constant','clock_liquidity','path_full','equivariant','eq_bias','no_first','no_reset','no_belief']
LAM=[.01,.1,1.,10.]
def sha(b):return hashlib.sha256(b).hexdigest()

def prepare(groups,train,family):
    e,o=select(groups,family)
    def norm(a,zero=False):
        center=np.zeros(a.shape[1])if zero else a[train].mean(0)
        scale=np.sqrt(np.mean((a[train]-center)**2,axis=0)).clip(.01)
        return ((a-center)/scale).clip(-4,4),center,scale
    equiv=family not in ('constant','clock_liquidity','path_full')
    if equiv:
        E,ec,es=norm(e);O,oc,oo=norm(o,True)
        return [(E,True),(O,family=='eq_bias')],dict(e=ec.tolist(),es=es.tolist(),o=oc.tolist(),os=oo.tolist())
    a=np.column_stack([e,o]);X,c,s=norm(a)
    return [(X,True)],dict(c=c.tolist(),s=s.tolist())

def target(pay,method):
    v=np.stack([pay[:,:,0]-pay[:,:,1],-pay[:,:,0]-pay[:,:,1]],axis=2)
    if method=='robust':
        z=np.min((v-.5).clip(-4,4),axis=1)
        z[~np.isfinite(z).all(1)]=-4
    else:
        z=(v[:,1]-.1).clip(-4,4);z[~np.isfinite(z).all(1)]=-4
    assert np.isfinite(z).all()
    return z

def ridge(x,y,indices,lam,intercept,gradient=False):
    A=x[indices];Y=y[indices]
    xm=A.mean(0)if intercept else np.zeros(A.shape[1])
    ym=Y.mean(0)if intercept else np.zeros(Y.shape[1])
    A=A-xm;Y=Y-ym;n=len(A);reg=lam*n
    h=A.T@A+reg*np.eye(A.shape[1]);b=A.T@Y
    begin=time.perf_counter()
    if A.shape[1]==0:w=np.zeros_like(b);res=0.;steps=0
    elif not gradient:
        w=np.linalg.solve(h,b);steps=1
        res=np.linalg.norm(h@w-b)
    else:
        eig=np.linalg.eigvalsh(h);L=eig[-1];mu=eig[0]
        beta=(np.sqrt(L)-np.sqrt(mu))/(np.sqrt(L)+np.sqrt(mu))
        w=np.zeros_like(b);a=w.copy()
        for steps in range(1,20001):
            z=a-(h@a-b)/L
            a=z+beta*(z-w);w=z
            res=np.linalg.norm(h@w-b)
            if res<1.e-11*(1+np.linalg.norm(b)):break
        assert res<1.e-9*(1+np.linalg.norm(b))
    bias=ym-xm@w
    weights=np.vstack([w,bias]).astype('<f4')
    return weights,dict(seconds=time.perf_counter()-begin,steps=steps,residual=float(res),
                        sha=sha(weights.tobytes()),parameters=weights.size)

def fit(design,Y,indices,lam,gradient=False):
    targets=[Y]if len(design)==1 else [Y.mean(1)[:,None],((Y[:,0]-Y[:,1])/2)[:,None]]
    w=[];info=[]
    for (x,bias),y in zip(design,targets,strict=True):
        r,d=ridge(x,y,indices,lam,bias,gradient);w.append(r);info.append(d)
    return w,info

def predict(design,w):
    z=[x@r[:-1]+r[-1]for (x,_),r in zip(design,w,strict=True)]
    if len(z)==1:return z[0]
    return np.column_stack([z[0][:,0]+z[1][:,0],z[0][:,0]-z[1][:,0]])

def choose_action(q,ids,mask):
    out=np.zeros(len(q),'i1');used=set()
    for i in np.where(mask)[0]:
        hour=int(ids[i]//4)
        if hour not in used and q[i].max()>0:
            out[i]=(1,-1)[q[i].argmax()];used.add(hour)
    return out

def policy(actions,pay,ids,days,mask):
    dd=np.unique(days[mask]);n=len(dd)
    dayindex=np.searchsorted(dd,days[mask]);key=ids[mask];act=actions[mask]
    out=[]
    for j,lag in enumerate((1,250,1000)):
        gross,cost=pay[mask,j].T
        miss=(act!=0)&~np.isfinite(gross)
        for fee in (0.,.1,.25,.5):
            known=(act!=0)&~miss
            cash=np.where(known,act*gross-cost-fee,0.)
            gain=cash.clip(-4,4)*G**(key%4)
            low=gain-4*miss*G**(key%4);high=gain+4*miss*G**(key%4)
            v=np.column_stack([cash,low,high,miss])
            by=np.zeros((n,4));np.add.at(by,dayindex,v)
            worst=by[:,:2].sum(0)-np.sort(np.maximum(by[:,:2],0),axis=0)[-2:].sum(0)
            out.append(dict(lag=lag,fee=fee,call=int((act==1).sum()),put=int((act==-1).sum()),
                            missing=int(miss.sum()),cash=float(cash.sum()),lo=float(low.sum()),hi=float(high.sum()),
                            worst_cash=float(worst[0]),worst_lo=float(worst[1]),passed=bool(not miss.any()and min(worst)>1.e-10)))
    return out

def summarize(q,Y,mask,days):
    dd=np.unique(days[mask]);v=(q-Y)**2
    loss=np.array([v[mask&(days==d)].mean()for d in dd])
    sign=(q[:,0]>q[:,1]).astype(int)*2-1
    return dict(days=len(dd),rows=int(mask.sum()),mse_day=float(loss.mean()),mse_row=float(v[mask].mean()),
                positive_fraction=float((q[mask].max(1)>0).mean()),max_abs=float(abs(q[mask]).max()))

def main():
    cfg=json.load(sys.stdin);directory=Path(cfg['workspace']);outdir=Path(cfg['output'])
    raw=(directory/'private.npz').read_bytes();assert __debug__ and sha(raw)==SOURCE
    a=np.load(io.BytesIO(raw),allow_pickle=False)
    p=a['part'];ids=a['ix'];day=a['day'];pay=a['pay'];n=len(p)
    assert n==935 and np.all(np.diff(ids)>0)
    B=p=='B';C=p=='C';F=p=='F';later=F&(day>max(day[C]))
    parts={'B':B,'C':C,'F':F,'later':later}
    groups=state(a['raw'],a['anchor'],ids%4)
    reflected=state(a['raw'],a['anchor'],ids%4,True)
    symmetry=max(np.max(abs(v-(1 if z=='even'else-1)*reflected[k][1]))for k,(z,v)in groups.items())
    assert symmetry<2.e-11
    # Deliberately pass one observation at a time to prove feature locality.
    for i in (0,223,224,452,453,934):
        g=state(a['raw'][i:i+1],a['anchor'][i:i+1],ids[i:i+1]%4)
        assert all(np.allclose(g[k][1][0],v[1][i],rtol=1.e-12,atol=1.e-12)for k,v in groups.items())
    records=[];fits={};scores={};labels={m:target(pay,m)for m in ('robust','nominal')}
    transforms={};designs={};Bidx=np.where(B)[0]
    for family in FAMILIES:
        design,trans=prepare(groups,B,family);designs[family]=design;transforms[family]=trans
        for method,Y in labels.items():
            for lam in LAM:
                key=f'{family}/{method}/{lam}'
                w,info=fit(design,Y,Bidx,lam);q=predict(design,w)
                rec=dict(name=key,family=family,target=method,lam=lam,fit=info)
                # Evaluate C first. Results on F cannot change any plan below.
                rec['C']=summarize(q,Y,C,day)
                rec['C']['policy']=policy(choose_action(q,ids,C),pay,ids,day,C)
                records.append(rec);fits[key]=w;scores[key]=q
    assert len(records)==len(FAMILIES)*len(LAM)*len(labels)
    selected={}
    for method,Y in labels.items():
        pool=[r for r in records if r['target']==method]
        selected[method+'_mse']=min(pool,key=lambda r:r['C']['mse_day'])['name']
        def risk(rec):
            st=rec['C']['policy'];val=min(min(r['worst_cash'],r['worst_lo'])for r in st)
            return val if all(r['missing']==0 for r in st)else -1.e6
        best=max(pool,key=risk)
        selected[method+'_utility']=best['name']if risk(best)>1.e-10 else 'wait'
    plans=json.dumps(selected,sort_keys=True)
    # Prediction changes must be driven by the past input, not a future quote or label.
    for rec in records:
        q=scores[rec['name']];Y=labels[rec['target']]
        for part,m in parts.items():
            if part=='C':continue
            rec[part]=summarize(q,Y,m,day)
            rec[part]['policy']=policy(choose_action(q,ids,m),pay,ids,day,m)
    tests=[]
    for key in set(selected.values())-{'wait'}:
        fam,met,lam=key.split('/');design=designs[fam];old=scores[key]
        w,info=fit(design,labels[met],Bidx,float(lam),True)
        alt=predict(design,w)
        tests.append(dict(name=key,gradient=info,max_score_error=float(abs(alt-old).max()),
                          identical_f32=all(np.array_equal(x,y)for x,y in zip(w,fits[key])),
                          same_actions=all(np.array_equal(choose_action(old,ids,m),choose_action(alt,ids,m))for m in parts.values())))
        assert max(tests[-1]['max_score_error'],0)<2.e-5 and tests[-1]['same_actions']
    online=[]
    for choice,key in selected.items():
        if key=='wait':continue
        fam,met,lam=key.split('/');q=np.zeros((n,2));count=[]
        for d in np.unique(day[F]):
            train=day<d
            assert np.all(a['anchor'][train]+311000<a['anchor'][F&(day==d)].min())
            w,meta=fit(designs[fam],labels[met],np.where(train)[0],float(lam))
            pred=predict(designs[fam],w);q[F&(day==d)]=pred[F&(day==d)]
            count.append([str(d),int(train.sum()),sha(b''.join(t.tobytes()for t in w))])
        out=dict(choice=choice,name=key,days=count)
        for part,m in [('F',F),('later',later)]:
            out[part]=summarize(q,labels[met],m,day)
            out[part]['policy']=policy(choose_action(q,ids,m),pay,ids,day,m)
        online.append(out)
    assert plans==json.dumps(selected,sort_keys=True)
    result=dict(source=SOURCE,groups={k:[z,v.shape[1]]for k,(z,v)in groups.items()},
                input_reflection_error=float(symmetry),feature_locality_checks=6,
                transform=transforms,selected=selected,records=records,online=online,gradient=tests)
    outdir.mkdir(exist_ok=True,parents=True,mode=0o700)
    encoded=json.dumps(result,separators=(',',':'),allow_nan=False).encode()
    with (outdir/'results.json').open('xb')as f:f.write(encoded)
    private={}
    for family,design in designs.items():
        for j,(x,_)in enumerate(design):private[family+str(j)]=x
    for key,w in fits.items():
        for j,ww in enumerate(w):private[key+'__'+str(j)]=ww
    private['ids']=ids;private['days']=day
    np.savez(outdir/'fitted.npz',**private)
    print('RESULT',sha(encoded),base64.b64encode(zlib.compress(encoded,9)).decode())

if __name__=='__main__':main()
