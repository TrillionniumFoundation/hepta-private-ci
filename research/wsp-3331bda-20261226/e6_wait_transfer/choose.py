"""Use hard native old-world results to choose among frozen gradient proposals."""
from ENV import *
from paired import evaluate,summary


def check(f,w,source,ref,step):
    candidate=moved(source,step)
    raw=pack(source)
    buf=bytearray(raw)
    try:
        buf[:]=pack(candidate)
        reread=json.loads(buf)
        assert pack(reread)==pack(candidate)
        actual=evaluate(f,w,reread)
        _,d=summary(f,ref,actual)
        lost=0
        for key,target in f.edits.items():
            i,_,j=key.split(':')
            pos=int(i),int(j)
            if ref[1].get(pos)==target:lost+=int(actual[1].get(pos)!=target)
        clear=not(lost or d['mean_worse']or d['calls_worse']or d['risk_worse'])
        combined=Counter()
        for pmf in actual[0]:
            for entry,mass in pmf.items():combined[entry]+=mass/128
        exact=f.verify.metrics(combined)['J']
        result={k:d[k]for k in ('J','mean','risk','calls','local_worse','mean_worse',
                         'risk_worse','calls_worse','world_changes','first','last','new','out')}
        result.update(lost=lost,protected=bool(clear),network=digest(pack(candidate['network'])))
    finally:
        buf[:]=raw
        assert bytes(buf)==pack(source)
    return exact,result


def select(f,w,m,tag,records):
    raw=pack(m)
    ref=evaluate(f,w,m)
    work={}
    rows=[]
    def inspect(step):
        key=float(head(moved(m,step))[0,48])
        if key not in work:work[key]=check(f,w,m,ref,step)
        return work[key]
    for order,entry in enumerate([dict(delta=0.),*records]):
        step=entry['delta']
        score,details=inspect(step)
        rows.append((score,-abs(step),-order,step,details))
    best=max(rows)
    guard=max(t for t in rows if t[-1]['protected'])
    if guard[0]<=rows[0][0]:guard=rows[0]
    work_bp=len(work)
    steps=dict(bp_pool=best[3],bp_guard=guard[3])
    # Direct thresholds are not read by the optimizer or the training gate.
    steps.update(locked_steps(tag))
    results={}
    for key,delta in steps.items():
        q,d=inspect(delta)
        results[key]=dict(delta=delta,**d)
    for arm,name in [('free','pooled'),('anchored_components','protected')]:
        record=json.loads((PRIOR/('choices_'+tag+'.json')).read_bytes())['best'][arm]
        here=results[name]
        assert here['J']==record['J']and here['local_worse']==record['flags']['J_worse']
    assert results['protected']['protected']and results['shared']['protected']
    assert results['bp_pool']['J']<=results['pooled']['J']
    assert results['bp_guard']['J']<=results['protected']['J']
    assert raw==pack(m)
    print(tag,[(k,round(1.e6*v['J'],4),v['local_worse'])for k,v in results.items()],flush=True)
    return dict(arms=results,distinct_bp=work_bp,all_native=len(work),
                 bp_selected=dict(pool=-best[2],guard=-guard[2]),restored=True)


if __name__=='__main__':
    proposed=read('proposals.json')
    f,w=open_train()
    r={k:select(f,w,m,k,proposed[k]['steps'])for k,m in sources(f).items()}
    write('selected.json',r)
