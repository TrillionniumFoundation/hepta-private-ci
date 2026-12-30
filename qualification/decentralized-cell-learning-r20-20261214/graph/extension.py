"""Post-hoc abstention and separately calibrated parallel dispatch controls."""
import hashlib, json, sys
import circuit as c
from circuit import X,y,np,d,SEEDS,HERE,N


def labels(z,rule):
    best=z[:,1:].argmax(1)+1
    non=z[np.arange(len(z)),best]
    abstain=(non<=2*z[:,0]) if rule=='double' else (non-z[:,0]<=rule)
    return np.where(abstain,0,best)


def value(pred,truth):
    return (pred==truth).astype(int)-((pred!=0)&(truth==0)).astype(int)


def calibrate_wait(z,rows):
    diff=z[:,1:].max(1)-z[:,0]
    sel=np.flatnonzero(diff>0)
    ids=sel[np.argsort(diff[sel],kind='stable')]
    delta=value(0,y[rows[ids]])-value(z[ids].argmax(1),y[rows[ids]])
    cum=np.cumsum(delta)
    end=np.flatnonzero(np.r_[np.diff(diff[ids])!=0,True])
    thresholds=np.r_[0.,diff[ids][end]]
    gains=np.r_[0,cum[end]]
    t=float(thresholds[gains.argmax()])
    assert value(labels(z,t),y[rows]).sum()==value(z.argmax(1),y[rows]).sum()+gains.max()
    return t


def forecast(first,second,rows):
    cell,_=c.state(X[rows],first)
    a=first.argmax(1)
    avg=((first+second)/2).argmax(1)
    baseline=value(a,y[rows])
    gain=value(avg,y[rows])-baseline
    stop=value(0,y[rows])-baseline
    count=np.bincount(cell,minlength=20)
    def shrink(delta,prior):
        return (np.bincount(cell,weights=delta,minlength=20)+64*prior)/(count+64)
    return shrink(gain,gain.mean()),shrink(stop,stop[a!=0].mean())


def policies(model,x,first,table,mode):
    gain,wait=table
    cell,gap=c.state(x,first)
    u=gain[cell]
    v=np.where(first.argmax(1)==0,0,wait[cell])
    choose_wait=np.zeros(len(x),bool)
    if mode in ('wait','joint','joint05','joint20'):
        choose_wait=v>0
        u=u-np.maximum(v,0)
    if mode=='wait':
        ids=np.array([],int)
    else:
        ids=np.lexsort((np.arange(len(x)),gap,-u))[:len(x)//3]
        if mode!='parallel':
            fee={'joint05':.05,'joint20':.20}.get(mode,0.)
            ids=ids[u[ids]>fee]
    pred=np.where(choose_wait,0,first.argmax(1))
    if len(ids):pred[ids]=c.predict(model,x[ids],'avg',first[ids]).argmax(1)
    mask=np.zeros(len(x),bool)
    mask[ids]=True
    return pred,mask


def prep(rows,held):
    h=c.fit(rows,controls=True)
    x=X[held]
    a,b=c.predict(h,x,'a'),c.predict(h,x,'b')
    n=len(held)
    common=159*(n+n//3)
    keep=np.arange(n)<common-211*n
    return h,dict(a=a,b=b,matched=c.predict(h,x,'matched',keep_last=keep),
                  wsp=c.predict(h,x,'wsp'),avg=(a+b)/2)


def stats(pred,pay):
    hit=pred==y
    err=(pred!=0)&(y==0)
    return np.stack((hit,hit&(y!=0),err,pay),axis=2).astype(float)


def measure(z):
    hit,active,err,call=z.sum(0)
    return [c.rounded(q) for q in (hit,active,err,hit-err,call)]


def run():
    previous=json.loads((HERE/'results.json').read_text())
    with np.load(HERE/'decisions.npz') as p:
        answers=p['chosen'].astype(int)
        paid=np.unpackbits(p['calls'],axis=2,count=N).astype(int)
    records={name:(answers[i],paid[i]) for i,name in enumerate(previous['label_order'])}
    new=[case+'_'+suffix for case in ('a','matched','wsp','avg') for suffix in ('double','bias')]
    routes=['wait','parallel','parallel_positive','joint','joint05','joint20']
    for key in new+routes:
        records[key]=tuple(np.full((len(SEEDS),N),-1) for _ in range(2))
    logs=[]
    for f,blocks,te in d.splits(True):
        tr=np.sort(np.concatenate(blocks))
        model,heads=prep(tr,te)
        for i,s in enumerate(SEEDS):
            for key in heads:
                assert np.array_equal(heads[key].argmax(1),records[key][0][i,te])
            rng=np.random.default_rng(65537*f+s)
            owners=np.unique(d.owner[tr])
            rng.shuffle(owners)
            oof={k:np.full((len(tr),27),np.nan) for k in heads}
            for subset in np.array_split(owners,3):
                ids=np.flatnonzero(np.isin(d.owner[tr],subset))
                held=tr[ids]
                fit=c.separate(tr,held)
                _,tmp=prep(fit,held)
                for key in heads:oof[key][ids]=tmp[key]
            assert all(np.isfinite(v).all() for v in oof.values())
            row=dict(fold=f,seed=s)
            for key in ('a','matched','wsp','avg'):
                tau=calibrate_wait(oof[key],tr)
                row[key]=tau
                for suffix,rule in [('double','double'),('bias',tau)]:
                    pred,pay=records[key+'_'+suffix]
                    pred[i,te]=labels(heads[key],rule)
                    pay[i,te]=int(key=='avg')
            table=forecast(oof['a'],oof['b'],tr)
            for k in routes:
                pred,pay=records[k]
                pred[i,te],pay[i,te]=policies(model,X[te],heads['a'],table,k)
            logs.append(row)
        print(f,flush=True,file=sys.stderr)
    assert all(x.min()>=0 and h.min()>=0 for x,h in records.values())
    scores={k:stats(*p) for k,p in records.items()}
    metrics={}
    for k,z in scores.items():
        v=z.mean(0)
        metrics[k]=dict(mean=measure(v),by_seed=[measure(q) for q in z],
                        by_source=[measure(v[d.source==j]) for j in range(4)])
        if k in previous['metrics']:
            w=previous['metrics'][k]['mean']
            assert metrics[k]['mean']==w[:4]+[w[5]]
    effects={}
    a=records['a'][0]
    for k in ['gate','gate_avg','serial','avg']+routes:
        b=records[k][0]
        inc=value(b,y)-value(a,y)
        case={}
        for label,mask in [('stop',(a!=0)&(b==0)),('start',(a==0)&(b!=0)),
                           ('change',(a!=b)&(a!=0)&(b!=0))]:
            case[label]=[int(mask.sum()),int(inc[mask].sum())]
        assert sum(z[0] for z in case.values())==(a!=b).sum()
        assert sum(z[1] for z in case.values())==inc.sum()
        effects[k]=case
    pairs={k:c.intervals(scores,k,['a','matched','wsp','avg','gate','gate_avg','wait','parallel',
            'joint','a_bias','a_double','matched_bias','matched_double','wsp_bias','wsp_double',
            'avg_bias','avg_double']) for k in ('gate','gate_avg','parallel','joint')}
    result=dict(metrics=metrics,transitions_across_seeds=effects,comparisons=pairs,
                extension_sha256=hashlib.sha256((HERE/'extension.md').read_bytes()).hexdigest(),
                primary_decisions_sha256=previous['decisions_sha256'])
    return {'extension.json':(json.dumps(result,sort_keys=True,indent=2)+'\n').encode(),
            'bias.csv':c.csv_bytes(logs)}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name,raw in run().items():
        p=HERE/name
        if '--write' in sys.argv:p.write_bytes(raw)
        else:assert p.read_bytes()==raw
    print('verified abstention and independently calibrated parallel arms')
