"""Secondary descriptive analysis: evaluate the equal-mixture target and paired resampling."""
from value import *
from schedule_scoring import shortfall
B=1999
def run():
    assert digest(HERE/'values.json')=='24970e1ce6a9b0cbab4569300f850bfa157a0364af901416361f76177d195c77'
    ref=json.loads((HERE/'values.json').read_bytes())
    panels=prepared()
    n=len(panels['plain'][0])
    counts=np.random.default_rng(407173549).multinomial(n,[1/n]*n,size=B)
    report=dict(input=digest(HERE/'values.json'),seed=407173549,B=B,summary={})
    def interval(a):
        return np.quantile(a,[.025,.5,.975]).tolist()
    for name,law in both_laws():
        streams={}
        for domain,(batch,plans) in panels.items():
            streams[domain]=[world(p,law,r)[0] for p,r in zip(batch,plans,strict=True)]
        whole={}
        ro={}
        for arm in ARMS:
            allrows=[r[arm] for domain in ('plain','stress') for r in streams[domain]]
            table=combined(allrows)
            losses=sorted(set().union(*(set(x[1]) for x in allrows)),reverse=True)
            pmf=np.array([[c[v]/UNIT for v in losses] for x,c in allrows])
            def pair(x):
                return (x[:n]+x[n:])/(2*n)
            pooled=counts@pair(pmf)
            assert np.max(np.abs(pooled.sum(1)-1))<1.e-10
            R=shortfall(np.array(losses),pooled)
            values=np.array([v for v,c in allrows])
            D=counts@pair(values)
            js=D[:,0]-.25*R-.01*D[:,2]
            ro[arm]=js
            avg=sum(ref['domains'][k][name][arm]['total']['J'] for k in panels)/2
            whole[arm]=dict(mixture=table,average_group_J=avg,boot=interval(js))
            assert table['J']<=avg+1.e-10
        for arm in ARMS:
            whole[arm]['paired_boot']={baseline:interval(ro[arm]-ro[baseline]) for baseline in ('base','stop','mandatory')}
        report['summary'][name]=whole
        for arm in ('aligned','base','mandatory'):
            print(name,arm,whole[arm]['mixture'],whole[arm]['paired_boot']['stop'],flush=True)
    save('mixture.json',report)
if __name__=='__main__':run()
