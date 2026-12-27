"""Cross-version paired PMF differences and aggregate risk attribution."""
from bounds import replace_bias
from native import *
from overview import get


def evaluate(f,w,m):
    actor=w.Policy(json.loads(pack(m)))
    c=Counter()
    masses=[];chosen={}
    for i in range(128):
        k=f'{i:04d}'
        g,o,_=w.entries[k]
        a=f.e.DynamicActions('paired',actor,o['public'],o['states'],o['masks'],
                               w.legal,w.argmax,c)
        pmf,visited=f.verify.forward(g,a,c)
        for j in visited:chosen[i,j]=int(a.prediction(j)[1])
        masses.append(pmf)
    return masses,chosen


def subtract(x,y):
    out=defaultdict(F)
    for key,m in y.items():out[key]+=m
    for key,m in x.items():out[key]-=m
    return {k:v for k,v in out.items()if v}


def summary(f,ref,child):
    x,a=ref;y,b=child
    changes=Counter(f'{a[k]}>{b[k]}' for k in set(a)&set(b)if a[k]!=b[k])
    def pooled(v):
        t=defaultdict(F)
        for pmf in v:
            for label,mass in pmf.items():t[label]+=mass/len(v)
        return f.verify.metrics(dict(t))
    def diff(u,v):
        d=f.e.improvement(pooled(u),pooled(v))
        assert all(isinstance(d[k],F)for k in ('J','mean','risk_reduction','calls_reduction'))
        assert d['J']==d['mean']+d['risk_reduction']/4+d['calls_reduction']/100
        return d
    D=diff(x,y)
    worlds=[diff([u],[v])for u,v in zip(x,y,strict=True)]
    stats={k:sum(d[k]for d in worlds)/len(worlds)for k in ('J','mean','risk_reduction','calls_reduction')}
    assert all(D[k]==stats[k]for k in ('mean','calls_reduction'))
    assert D['J']-stats['J']==(D['risk_reduction']-stats['risk_reduction'])/4
    events=[subtract(u,v)for u,v in zip(x,y,strict=True)]
    return events,dict(J=float(D['J']),mean=float(D['mean']),risk=float(D['risk_reduction']),
        calls=float(D['calls_reduction']),local_J=float(stats['J']),
        local_risk=float(stats['risk_reduction']),world_changes=sum(bool(d)for d in events),
        new=len(set(b)-set(a)),out=len(set(a)-set(b)),actions=dict(changes),
        first=float(diff(x[:64],y[:64])['J']),last=float(diff(x[64:],y[64:])['J']),
        local_better=sum(d['J']>0 for d in worlds),local_worse=sum(d['J']<0 for d in worlds),
        mean_worse=sum(d['mean']<0 for d in worlds),risk_worse=sum(d['risk_reduction']<0 for d in worlds),
        calls_worse=sum(d['calls_reduction']<0 for d in worlds),
        pooled_failure=bool(D['J']<0 and min(d['J']for d in worlds)>=0))


def steps(f,m):
    z=f.H@head(m).T
    score=f.scores(z)
    mask=(names(f)<64)&f.L[:,1]
    other=np.where(f.L,score,-np.inf)
    other[:,1]=-np.inf
    gap=(np.max(other,axis=1)-score[:,1])[mask]
    assert np.min(abs(gap))>1.e-12
    return dict(raise_raw=2.**-16,lower_raw=-2.**-19,raise_scaled=2.**-26,
        lower_scaled=-2.**-29,raise_cal=float(min(gap[gap>0])*1.25),
        lower_cal=float(max(gap[gap<0])*1.25))


def main():
    f,w=open_train()
    models,_=siblings(f)
    models['sum']=combo(f)
    previous=get('versions')
    out={};anchors={}
    for k,m in models.items():
        ref=evaluate(f,w,m)
        origin=pack(m)
        assert digest(pack([f.verify.encode(x)for x in ref[0]]))==previous[k]['base']['pmf']
        rows={}
        for name,step in steps(f,m).items():
            item=replace_bias(m,head(m)[0,48]+step)
            buf=bytearray(origin)
            try:
                buf[:]=pack(item)
                data=evaluate(f,w,json.loads(buf))
                delta,result=summary(f,ref,data)
            finally:
                buf[:]=origin
                assert bytes(buf)==pack(m)==origin
            label=name.split('_')[0]
            if k=='E6'and name.endswith('raw'):anchors[label]=delta
            result.update(step=step,same_increment=delta==anchors[label],restored=True)
            rows[name]=result
            if k in ('E6','Q46','sum','B17')and name.endswith('raw'if k in ('E6','B17')else 'scaled'):
                print(k,name,result,flush=True)
        out[k]=rows
    for mode in out['E6']:
        g=[o[mode]for o in out.values()]
        print(mode,'same',sum(r['same_increment']for r in g),'change',sum(bool(r['world_changes'])for r in g),
              'positive',sum(r['J']>0 for r in g),'any_worse',sum(r['local_worse']>0 for r in g),
              'masked',sum(r['pooled_failure']for r in g))
    save('paired.json',out)


if __name__=='__main__':main()
