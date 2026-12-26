"""Direct coordinate-limited edit and exact distributed midpoint for a fixed hidden circuit."""
from scan_model import *

ELEVELS=(16,32,48,64,80,96,112,128)
HLEVELS=(0,4,8,16,32,64,96,128)
BUDGETS=(64,96,128,160,192,224,257)

def donor(p,name,row,n):
    base=p[name][row]
    diff=p[name][row-3:row].astype('f8').mean(0)-base
    ids=np.argsort(-np.abs(diff),kind='stable')[:n]
    out=base.copy()
    out[ids]=(base[ids]+diff[ids]).astype('f4')
    return out

def edited(p,k,h,b):
    z=dict(p)
    for key in (EMB,HEAD,BIAS):z[key]=p[key].copy()
    z[EMB][7]=donor(p,EMB,7,k)
    z[HEAD][3]=donor(p,HEAD,3,h)
    z[BIAS][3]=np.float32(b)
    assert support(p,z)<=k+h+1
    return z

def data(evidence,check,select,test):
    # No labels from V_check, V_select or the final test are used here.
    allowed=set(map(bytes,check['x']))
    x=evidence['x_old'].tolist()+evidence['x_prim'].tolist()
    y=evidence['pred_old'].tolist()+evidence['y_prim'].tolist()
    shard=[i%4 for i in range(64)]+[-1]
    examples=[]
    for i,row in enumerate(evidence['x_old']):
        for token in (4,5,6):
            if token not in row:continue
            a=np.where(row==token,7,row)
            if a.tobytes() not in allowed:continue
            old_target=evidence['pred_old'][i]
            b=np.where(old_target==token-4,3,old_target)
            examples.append((i,token))
            x.append(a.tolist())
            y.append(b.tolist())
            shard.append(i%4)
    x=np.array(x,dtype='i8')
    y=np.array(y,dtype='i8')
    y[x!=3]=-1
    assert len(x)==97 and len(set(map(bytes,x)))==97
    assert not (set(map(bytes,x))&(set(map(bytes,select['x']))|set(map(bytes,test['x']))))
    return x,y,np.array(shard),examples

def hidden_states(x,p):
    return np.vstack([h for h in batches(x,p)])[x==3].reshape(len(x),48,128)

def evidence_cache(p,x,y,shards):
    # old states have no jump token. Their hidden states are shared across all candidates.
    old=~(x==7).any(1)
    oldH=hidden_states(x[old],p) if old.any() else None
    cache={}
    for k in ELEVELS:
        z=edited(p,k,0,p[BIAS][3])
        H=np.empty((len(x),48,128))
        if oldH is not None:H[old]=oldH
        H[~old]=hidden_states(x[~old],z)
        val=logits(H,p)
        val[:,:,3]=-np.inf
        competitor=val.max(2)
        label=val.argmax(2)
        targets=y[x==3].reshape(len(x),48)
        for h in HLEVELS:
            head=donor(p,HEAD,3,h).astype('f8')
            # At this stage the jump bias is not added. Candidate replaces it by one scalar.
            jump=(H.reshape(-1,128)@head).reshape(len(x),48)
            cache[k,h]=dict(jump=jump,competitor=competitor,other=label,target=targets,shards=shards)
    return cache

def bounds(row,ids):
    gap=row['competitor'][ids].astype('f8')-row['jump'][ids]
    pos=row['target'][ids]==3
    return (float(gap[pos].max(initial=-np.inf)),float(gap[~pos].min(initial=np.inf)))

def diagnostics(row,ids,b):
    j=(row['jump'][ids]+b).astype('f4')
    other=row['other'][ids]
    alt=row['competitor'][ids]
    choose=(j>alt)|((j==alt)&(other>3))
    pred=np.where(choose,3,other)
    miss=pred!=row['target'][ids]
    return tuple(map(int,(miss.sum(),miss.any(1).sum(),len(miss))))

def candidates(cache,active=(0,1,2,3),basic=False):
    if not active:return []
    out=[]
    for (k,h),row in cache.items():
        groups=row['shards']
        keep=(np.arange(len(groups))<65) if basic else np.ones(len(groups),bool)
        nodes=[np.flatnonzero((groups==j)&keep) for j in (-1,*active)]
        reports=[bounds(row,ids) for ids in nodes]
        lo=max(l for l,_ in reports)
        hi=min(r for _,r in reports)
        assert np.isfinite([lo,hi]).all()
        union=np.sort(np.concatenate(nodes))
        assert (lo,hi)==bounds(row,union)
        b=float(np.float32((lo+hi)*.5))
        totals=tuple(map(sum,zip(*(diagnostics(row,ids,b) for ids in nodes))))
        assert totals==diagnostics(row,union,b)
        miss,wrong,count=totals
        out.append(dict(k=k,h=h,bias=b,lower=lo,upper=hi,gap=hi-lo,wrong_slots=miss,
                        exact=count-wrong,n=count,support=k+h+1))
    return out

def best(grid,cap):
    return max((r for r in grid if r['support']<=cap),
               key=lambda r:(-r['wrong_slots'],r['exact'],r['gap'],-r['support'],-r['k'],-r['h']))

def apply(p,r):
    m=edited(p,r['k'],r['h'],r['bias'])
    assert support(p,m)==r['support']
    return m

def ledger(p,cache):
    trace=[]
    # Public primitive is an immutable anchor. Zero contributing cohorts returns the parent.
    for active in ((0,1,2,3),(0,2,3),(0,2),(2,),(),(2,),(0,2),(0,2,3),(0,1,2,3)):
        grid=candidates(cache,active)
        states={}
        for cap in BUDGETS:
            r=best(grid,cap) if grid else None
            states[str(cap)]=dict(model=canonical(apply(p,r) if r else p),edit=r)
        trace.append(dict(active=list(active),states=states))
    assert trace==list(reversed(trace))
    assert all(v['model']==PARENT for v in trace[4]['states'].values())
    return trace

def fit(p,evidence,check,select,test):
    start=time.process_time()
    x,y,g,items=data(evidence,check,select,test)
    cache=evidence_cache(p,x,y,g)
    full=candidates(cache)
    basic=candidates(cache,basic=True)
    picks={str(n):best(full,n) for n in BUDGETS}
    anchor={str(n):best(basic,n) for n in BUDGETS}
    elapsed=time.process_time()-start
    trace=ledger(p,cache)
    assert all(trace[0]['states'][k]['edit']==v for k,v in picks.items())
    summary=dict(x_sha=canonical(dict(x=x,y=y,group=g)),analogies=items,
                 rows=[int((g==i).sum()) for i in range(4)],queries=64+33*len(ELEVELS),
                 grid=full,basic_grid=basic,picks=picks,basic_picks=anchor,
                 trace=trace,fit_seconds=round(elapsed,6))
    return summary

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=options()
    p,c,e,check,select,test=load(args.archive,args.index)
    result=fit(p,e,check,select,test)
    if args.verify:
        old=json.loads((ROOT/'sparse.json').read_text())
        for obj in (result,old):obj.pop('fit_seconds')
        assert json.loads(json.dumps(result))==old
        print('verified sparse candidates and reversals')
    else:print(json.dumps(result,separators=(',',':'),sort_keys=True))
