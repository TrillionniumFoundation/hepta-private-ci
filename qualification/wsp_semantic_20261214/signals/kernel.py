"""Exact finite-horizon stopping under nonnegative empirical transition laws."""
import io,json,hashlib,os,sys,base64,zlib,time
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import numpy as np
from encoding import encodings
from run import SOURCE,target,policy,summarize,choose_action,G,sha

METHODS=['uniform','nearest4','nearest16','gaussian0.5','gaussian1','gaussian2']

def kernel(x,y,present,known,method,exclude_self=False):
    d=np.maximum(0,(np.square(x).sum(1)[:,None]+np.square(y).sum(1)[None]-2*x@y.T)/max(1,x.shape[1]))
    allowed=present[:,None]==known[None]
    empty=~allowed.any(1)
    allowed[empty]=True
    if exclude_self:
        exact=np.all(x[:,None,:]==y[None,:,:],axis=2)
        keep=allowed&~exact
        allowed=np.where(keep.any(1)[:,None],keep,allowed)
    d=np.where(allowed,d,np.inf)
    if method=='uniform':w=allowed.astype(float)
    elif method.startswith('nearest'):
        k=int(method[7:]);order=np.argsort(d,axis=1,kind='stable')
        w=np.zeros_like(d);np.put_along_axis(w,order[:,:min(k,len(y))],1.,axis=1);w*=allowed
    else:
        h=float(method[8:]);dd=d-d.min(1,keepdims=True)
        w=np.exp(-dd/(2*h*h))*allowed
    w/=w.sum(1,keepdims=True)
    assert np.max(abs(w.sum(1)-1))<1.e-12 and np.min(w)>=0
    return w

def fit(x,present,Y,train,method,exclude_self=False):
    nodes=x[train];alive=present[train];reward=Y[train];n=len(nodes)
    value=np.zeros((n,4));Q=[];W=[];weights=[];rowerr=0.
    for j in range(4):
        w=kernel(nodes[:,j],nodes[:,j],alive[:,j],alive[:,j],method,
                 exclude_self)
        weights.append(w);rowerr=max(rowerr,float(abs(w.sum(1)-1).max()))
    for j in range(3,-1,-1):
        q=weights[j]@reward[:,j]
        wait=G*(weights[j]@value[:,j+1])if j<3 else np.zeros(n)
        value[:,j]=np.maximum(wait,np.where(alive[:,j],q.max(1),-np.inf))
    trade=np.zeros((len(x),4,2));wait=np.zeros((len(x),4))
    for j in range(4):
        w=kernel(x[:,j],nodes[:,j],present[:,j],alive[:,j],method,exclude_self)
        trade[:,j]=w@reward[:,j]
        if j<3:wait[:,j]=G*(w@value[:,j+1])
    assert value.min()>=0 and max(abs(trade).max(),value.max())<=4+1.e-12
    # The first returned object is a directly compiled utility-advantage head.
    return trade-wait[:,:,None],trade,dict(row_sum_error=rowerr,minimum_value=float(value.min()),
         maximum_value=float(value.max()),B_model_value=float(value[:,0].mean()),
         weights_sha=sha(b''.join(w.astype('<f8').tobytes()for w in weights)))

def main():
    cfg=json.load(sys.stdin);root=Path(cfg['workspace']);raw=(root/'private.npz').read_bytes()
    assert __debug__ and sha(raw)==SOURCE
    a=np.load(io.BytesIO(raw),allow_pickle=False);ids=a['ix'];day=a['day'];parts=a['part'];n=len(ids)
    md=(Path(cfg['cache'])/'merged/merged.json').read_bytes()
    assert sha(md)=='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'
    doc=json.loads(md);hp=np.array([d['part']for d in doc['days']]);hd=np.array([d['day']for d in doc['days']])
    assert len(hp)==312 and np.array_equal(hp[ids//4],parts)and np.array_equal(hd[ids//4],day)
    train=hp=='B';B=parts=='B';C=parts=='C';F=parts=='F';later=F&(day>max(day[C]))
    masks={'B':B,'C':C,'F':F,'later':later}
    present=np.zeros((len(hp),4),bool);present.ravel()[ids]=True
    data,normal=encodings(a['raw'],a['anchor'],ids%4,B)
    targets={key:target(a['pay'],key)for key in ['robust','nominal']}
    fulltargets={}
    for key,z in targets.items():
        y=np.full((len(hp)*4,2),-4.);y[ids]=z;fulltargets[key]=y.reshape(-1,4,2)
    records=[];heads={};representations={};rfit={}
    for name,x in data.items():
        full=np.zeros((len(hp)*4,x.shape[1]));full[ids]=x;full=full.reshape(len(hp),4,-1)
        representations[name]=full
        for method in METHODS:
            for cost,y in fulltargets.items():
                for exclude_self in (False,True):
                    key=f'{name}/{method}/{cost}/{int(exclude_self)}'
                    start=time.perf_counter();v,q,info=fit(full,present,y,train,method,exclude_self)
                    info['seconds']=time.perf_counter()-start
                    score=v.reshape(-1,2)[ids];pred=q.reshape(-1,2)[ids]
                    rec=dict(name=key,representation=name,kernel=method,target=cost,exclude_self=exclude_self,fit=info)
                    rec['C']=summarize(pred,targets[cost],C,day)
                    rec['C']['policy']=policy(choose_action(score,ids,C),a['pay'],ids,day,C)
                    rec['C']['policy_sha']=sha(choose_action(score,ids,C).tobytes())
                    records.append(rec);heads[key]=(score,pred)
    selected={}
    for cost in targets:
        pool=[r for r in records if r['target']==cost]
        def utility(rec):
            grid=rec['C']['policy']
            return grid[5]['lo']if cost=='nominal'else min(grid[i]['lo']for i in (3,7,11))
        best=max(pool,key=utility)
        selected[cost+'_utility']=best['name']if utility(best)>0 else'wait'
        selected[cost+'_mse']=min(pool,key=lambda x:x['C']['mse_day'])['name']
    plan=json.dumps(selected,sort_keys=True)
    for rec in records:
        score,pred=heads[rec['name']]
        for part,mask in masks.items():
            if part=='C':continue
            rec[part]=summarize(pred,targets[rec['target']],mask,day)
            rec[part]['policy']=policy(choose_action(score,ids,mask),a['pay'],ids,day,mask)
            rec[part]['policy_sha']=sha(choose_action(score,ids,mask).tobytes())
    controls=[];prefix_tests=0
    for key in set(selected.values())-{'wait'}:
        name,method,cost,exclude_self=key.split('/');x=representations[name];y=fulltargets[cost]
        v,q=heads[key];baseline=choose_action(v,ids,F)
        for quarter in range(4):
            invalid=(ids%4)>quarter
            changed=v.copy();changed[invalid]=1000
            act=choose_action(changed,ids,F)
            assert np.array_equal(act[F&~invalid],baseline[F&~invalid]);prefix_tests+=1
        # Both controls retain the exact kernel, state and later observations.
        for label in ('myopic','swap_payment','shuffle_hours'):
            if label=='myopic':vs=q
            else:
                yy=y.copy()
                if label=='swap_payment':yy=yy[:,:,::-1]
                else:
                    rng=np.random.default_rng(181214);ind=np.where(train)[0]
                    yy[ind]=y[rng.permutation(ind)]
                vv,_,_=fit(x,present,yy,train,method,bool(int(exclude_self)))
                vs=vv.reshape(-1,2)[ids]
            row=dict(parent=key,name=label)
            for part in ('C','F','later'):row[part]=policy(choose_action(vs,ids,masks[part]),a['pay'],ids,day,masks[part])
            controls.append(row)
    assert plan==json.dumps(selected,sort_keys=True)
    output=Path(cfg['output']);output.mkdir(mode=0o700,parents=True,exist_ok=True)
    # Raw encodings remain on the authorized source host for the native implementation.
    np.savez(output/'representations.npz',ix=ids,**data)
    frozen={}
    for key in set(selected.values())-{'wait'}:
        frozen[key]=heads[key][0]
    np.savez(output/'selected_heads.npz',ix=ids,**frozen)
    result=dict(source=SOURCE,hours={k:int((hp==k).sum())for k in 'BCF'},
        representations={k:v.shape[1]for k,v in data.items()},selected=selected,
        records=records,controls=controls,prefix_tests=prefix_tests,
        representation_sha=sha((output/'representations.npz').read_bytes()))
    raw=json.dumps(result,separators=(',',':'),allow_nan=False).encode()
    with (output/'results.json').open('xb')as f:f.write(raw)
    print('RESULT',sha(raw),base64.b64encode(zlib.compress(raw,9)).decode())

if __name__=='__main__':main()
