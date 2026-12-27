"""Post hoc audit. Replay failure witnesses and bound admissible constant overhead."""
from front import (F,sys,record,tag,read,hypotheses,auditor,np,M,Ordered,verify_positive,
                   verify_negative,integer)
from transfer import fresh,source,design,EPS
from residual import rows
from clean import Clean

def verify_mixed_failure(s,x,goal):
    passed,ev=Ordered(s).fixed(s.costs(x),goal,M)
    assert not passed
    r,d=rows(s,ev)
    value=F(max(r@integer(x)),d*M)
    assert value<=F(ev['upper'])<goal
    return value

def check(code,info,internal,review,second):
    s=internal['s']
    g=internal['goal']
    j=internal['j']
    pub=internal['H']
    held=Clean(s,second,j)
    assert review['strict'] and F(review['lower'])>EPS
    c=info['constant']
    fixed=[0]*s.n
    for i,v in c['weights']:
        fixed[i]=v
    foregone=verify_mixed_failure(s,fixed,g)
    prev,ev=Ordered(s).fixed(s.A[:,:,:,j],g)
    assert not prev
    high=verify_negative(s,j,ev,g)
    x=internal['choices']['public']
    ok,ev=Ordered(s).fixed(s.costs(x),g,M)
    assert ok
    guarantee=verify_positive(s,s.costs(x),M,ev,g)
    S=max(h.prices(x)[1] for h in (pub,held))
    assert S==max(F(info['public']['cost']),F(review['public']['S']))
    assert S<EPS and min(h.metrics(x)[0] for h in (pub,held))<0
    # d difference and retaining S under pointwise extra cost. Keep r per episode.
    raw=(guarantee-high)*F(4,5)
    strong=(EPS-S)/6
    cap=min(raw,strong)
    assert cap>0
    return dict(missed=float(g-foregone),strict_progress=str(guarantee-high),
                shared=str(S),robust_max=str(raw),uniform_limit=str(strong),
                sufficient_below=str(cap),full_surplus=str((guarantee-g)*F(4,5)))

if __name__=='__main__':
    plans=read('transport_plans.json')
    review=read('transport_results.json')
    assert tag(plans)==review['plans'] and tag(fresh())==plans['panel']
    bank,receipt=source(True)
    assert tag(receipt)==tag(plans['models'])
    second=auditor()
    data={}
    for code,p in fresh():
        raw=plans['decisions'][code]
        if raw['status']!='open':
            continue
        row,work=design(code,p,bank)
        assert tag(row)==tag({key:v for key,v in raw.items() if key not in ('original','original_ok')})
        d=check(code,row,work,review['details'][code],second)
        data[code]=d
        print(code,d['missed'],float(F(d['strict_progress'])),float(F(d['sufficient_below'])),
              float(F(d['full_surplus'])),flush=True)
    print(record('transport_audit.json',data,sys.argv[1]))
