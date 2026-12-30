"""All 256 patch subsets under a fixed, already observed grammar. Diagnostic only."""
from select_fields import *
from hia_lineage.native import Native
from bilingual.evaluate import grade

def cube(texts,initial,patches):
    names=sorted(patches)
    d=len(names)
    n=1<<d
    cache={}
    calls=0
    literal=0
    count=Counter()
    mat=np.empty((n,len(texts)),dtype='i1')
    def score(x):
        nonlocal calls,literal
        literal+=len(x)*378
        key=x.astype('u1').tobytes()
        if key not in cache:
            cache[key]=predict(x,initial)
            calls+=len(x)*378
        return cache[key]
    masks=np.arange(n)
    for i,s in enumerate(texts):
        base=encode(fold(s),initial)
        choices={}
        for j,k in enumerate(names):
            delta=encode(fold(s),{'lex':{'zh':patches[k]}})
            if np.any(delta>base):
                choices[1<<j]=delta
        count[len(choices)]+=1
        active=sum(choices)
        for option in np.unique(masks&active).tolist():
            x=base
            for bit,value in choices.items():
                if bit&option:
                    x=np.maximum(x,value)
            mat[(masks&active)==option,i]=score(x)
    return mat,dict(n=len(texts),active_patch_histogram=count,unique_matrices=len(cache),
        native_theta_calls=calls,no_memoization_after_restriction=literal,nominal_rows=n*len(texts))

def summarize(values,at):
    a=values[at]
    return dict(minimum=min(values),maximum=max(values),mean=sum(values)/len(values),
             chosen=a,below=sum(v<a for v in values),equal=sum(v==a for v in values),
             above=sum(v>a for v in values),n=len(values))

def run(inputs,grading):
    p,b,h=load(),frozen(),Native()
    names=sorted(b)
    require(len(names)==8)
    lock=json.loads((HERE/'CHILD.json').read_bytes())
    chosen=sum(1<<names.index(k) for k in lock['accepted'])
    subsets=range(256)
    rows=sorted(inputs,key=lambda r:sha256(b'hcsn-unlabeled-field-v1\0'+r[0].encode()).digest())
    ref=[predict(encode(s,p),p) for i,s,t in rows]
    dev,deval=cube([t for i,s,t in rows],p,b)
    test,teval=cube([t for i,t,k in grading['held']],p,b)
    y=[LABELS.index(k) if k in LABELS else -1 for i,t,k in grading['held']]
    mid=len(ref)//2
    records=[]
    previous=json.loads((HERE/'RESULTS.json').read_bytes())['data']['tw_test']['arms']
    for mask in subsets:
        which=[k for j,k in enumerate(names) if mask>>j&1]
        candidate=h.field(p,b,which)
        require(candidate==field(p,b,which))
        z=dev[mask].tolist()
        a=compare(ref[:mid],dev[0,:mid].tolist(),z[:mid])['delta']
        d=compare(ref[mid:],dev[0,mid:].tolist(),z[mid:])['delta']
        blocked=sum(int(g==x>=0 and g!=v) for g,x,v in zip(ref,dev[0].tolist(),z,strict=True))
        result=grade(test[mask].tolist(),y)
        if mask in (0,chosen,255):
            old=previous['script' if mask==0 else 'selected' if mask==chosen else 'all']
            require(old['digest']==result['digest'])
        # Same pair availability, with two null controls: rolled partner and no partner.
        wrong=compare(ref[-1:]+ref[:-1],dev[0].tolist(),z)['delta']
        records.append(dict(subset=mask,edits=len(which),weight=digest(candidate),
          weak=a+d,rolled=wrong,eligible=h.accept(a,d,blocked),blocked=blocked,
          correct=result['correct'],false_positive=result['false_positive'],
          macro=result['macro'],value=result['correct']-5*result['false_positive'],
          overall=result['correct']-result['false_positive'],test=result['digest']))
    only=[j for j in subsets if j.bit_count()==chosen.bit_count()]
    summary={}
    for key in ('weak','rolled','correct','false_positive','macro','value','overall'):
        v=[r[key] for r in records]
        summary[key]=dict(all=summarize(v,chosen),fixed_count=summarize([v[i] for i in only],only.index(chosen)))
    feasible=[r['subset'] for r in records if r['eligible']]
    selection={}
    for key in ('weak','rolled','correct','macro','value','overall'):
        selection[key]=min(subsets,key=lambda j:(-records[j][key],j.bit_count(),j))
    wins=sum(r['correct']>records[0]['correct'] and r['false_positive']<=records[0]['false_positive']
               and r['macro']>records[0]['macro'] for r in records)
    return dict(names=names,dev=deval,held=teval,selected=chosen,eligible=feasible,
            retrospective_winners=selection,improves_with_no_extra_false_positive=wins,
            summaries=summary,records=records,native=h.calls,authority='DENY_ALL',executed=False)

if __name__=='__main__':
    print(json.dumps(run(read(sys.argv[1],'inputs'),read(sys.argv[2],'grading')),sort_keys=True,
                     allow_nan=False,indent=1))
