"""Compile edits and run the known historical batches. No access to transfer data."""
from protocol import *
from world import cohorts,channel
from collections import Counter
from teach import Cell,bits,load,saved,undo
def install(cell,words):
    before=cell._W.tobytes()
    raw,_=bits(cell)
    edits=[]
    for j,(a,b) in enumerate(zip(raw,words,strict=True)):
        for i in range(16):
            if ((a^b)>>i)&1:
                t=cell.write(i,j,1 if b>>i&1 else -1)
                assert t is not None
                edits.append(t)
    actual,margin=bits(cell)
    assert actual==words and table(actual)==table(words)
    bank=saved(cell,edits,margin)
    assert load(bank)==words
    return bank,(edits,before)
def teach(old,goal,rows,lock):
    hist=sorted(Counter(run(old,f)['node'] for f in channel(rows)).items())
    prior=table(old)
    result,meta=solve(old,weights=objective(hist,prior),lock=lock,endpoint=goal)
    fresh=table(result)
    delta=saved_profile(prior,fresh)
    assert delta['loss']==delta['slower']==0
    if not (delta['gain'] or delta['saved']):result=old
    report=dict(prefix=lock,hist=hist,plan=meta,old_log_limits=logged_bounds(hist,prior,table(result)),
                committed=(result!=old),profile=saved_profile(prior,table(result)))
    return result,report
def impossibility():
    # Full observed distribution of the parent is identical, not only the acceptance rate.
    a,b=table(base(1)),table(base(2))
    def summary(x):
        v=[a[x+16*k]['node'] for k in range(1,7)]
        n=sum(int(b[x+16*k]['pred']!=None) for k in range(1,7))
        return sorted(v),n
    h1,n=summary(15)
    h2,m=summary(13)
    assert h1==h2 and (n,m)==(3,2)
    return dict(nodes=h1,left=n,right=m,denominator=6)
def develop(path,out):
    locked()
    source=cohorts(path)
    old=base(0,'never_repeat')
    goal,contract=solve(old)
    free,unconstrained=solve(old,mode='static-free')
    policies=dict(old=old,best_compatible=goal,unconstrained=free,uniform=base(0),pilot=base(1),last=base(4))
    shadow=old
    trap=[]
    for d in (4,2,0):
        shadow,meta=solve(shadow,lock=d)
        trap.append(meta)
    policies['greedy']=shadow
    other={}
    for k in ('old','uniform','pilot','last'):
        p=policies[k]
        short,proof=solve(p,mincost=True)
        other[k]=dict(coverage_first=solve(p)[1] if k!='old' else contract,
                      shortest=proof,independent=solve(p,mode='independent')[1])
        policies[k+'_short']=short
    # Known teacher G0 terminal histogram, limited coverage and a counterfactual for unseen histories.
    hist=read(PARENT/'LOGS.json')[0]
    weaker,diag=solve(base(0),mode='archive',hist=hist)
    assert not diag['changed']['loss']
    policies['archive']=weaker
    versions=[]
    stack=[]
    cell=Cell(2048)
    reports=[]
    current=old
    bank,tx=install(cell,current)
    versions.append(bank)
    stack.append(tx)
    now=old
    ablation=[]
    for i,d in enumerate((5,4,3,2,0),1):
        # Only the respective old batch callbacks inform the cost tie-break. The endpoint is rate-independent.
        words,info=teach(load(versions[-1]),goal,source[i-1],d)
        bank,tx=install(cell,words)
        versions.append(bank)
        stack.append(tx)
        current=load(bank)
        policies['s%d'%i]=current
        reports.append(info)
        now,meta=solve(now,lock=d,endpoint=goal)
        ablation.append(dict(stage=i,profile=meta['changed'],different_paths=saved_profile(table(now),table(words))['changed']))
    policies['no_logs']=now
    for receipts,before in reversed(stack):undo(cell,receipts,before)
    profile=saved_profile(table(goal),table(current))
    assert not (profile['loss'] or profile['gain'] or profile['saved'] or profile['slower'])
    observed=[]
    for i,batch in enumerate(source):
        parent=old if i==0 else policies['s%d'%i]
        table0,table1=table(parent),table(policies['s%d'%(i+1)])
        dev=score([table1[x+16*j] for x,j in batch],[table0[x+16*j] for x,j in batch])
        for k,v in (('calls_saved',dev['saved']),('cert_gain',dev['gains'])):
            a,b=reports[i]['old_log_limits'][k]
            assert a<=v<=b
        observed.append(dev)
    report=dict(static=contract,unconstrained=unconstrained,controls=other,archive=diag,stages=reports,
                no_logs=ablation,greedy=trap,old_cohorts=observed,identical_observation=impossibility(),
                profile_final_vs_direct=profile,all_old=compare(sum(source,[]),policies))
    dump(out/'BANKS.json',versions)
    dump(out/'PROGRAMS.json',policies)
    dump(out/'DEVELOPMENT.json',report)
    z={n:digest((out/n).read_bytes()) for n in ('BANKS.json','PROGRAMS.json','DEVELOPMENT.json')}
    z['LOCK.json']=digest((ROOT/'LOCK.json').read_bytes())
    dump(out/'FROZEN.json',z)
    return report
if __name__=='__main__':develop(sys.argv[1],ROOT)
