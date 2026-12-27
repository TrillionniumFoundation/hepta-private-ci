"""Exact verifier. No LP solver, schedule planner, training, or simulator law."""
from task import (F,np,CTX,MODEL,Trace,FAIL,NONE,channel,worlds,orbit,baseline,retime,
                  check,serial,tag,HERE,E6,digest,itertools,json,Counter,BASE_WORDS,
                  BASE,codec,present,sys,PINS)
from collections import defaultdict
import gzip

UNIT=10**12


def source():
    doc=json.loads((HERE/'result.json').read_bytes())
    frozen=json.loads((HERE/'frozen.json').read_bytes())
    assert digest(HERE/'frozen.json')=='9a2c51a5594cbdee5a767ecd97670e13c21beca0114d62fa4b1c26ce96240086'
    assert doc['pins']==frozen and doc['prior']==PINS and doc['e6']==E6 and not doc['smoke']
    assert all(digest(HERE/name)==h for name,h in frozen.items())
    assert doc['seed']==64903751821 and doc['n']==2048
    return doc


def templates(p,times):
    """Construct fresh columns by enumerating legal sources and complete response labels."""
    trees=[(Trace((),F(bit),F(0)),) for bit in (0,1)]
    for t in sorted(times):
        choices=[]
        for i in range(t):
            if i+p['read_delay'][i]!=t:
                continue
            state=CTX.initial(p)
            path=[]
            for k in range(t):
                a=2 if k==i else 1
                if k<t-1:
                    state=CTX.successor(p,state,a)
                    path.append((a,NONE))
                else:
                    event={'observation_tick':t,'observation':0}
                    cost=F(CTX.successor(p,state,a,event)['charges'])
                    choices.append((cost,i,tuple(path),a))
        if not choices:
            continue
        fee,i,path,a=min(choices)
        # In the zero-failure case the first (zero) failure label is canonical.
        failures=(0,1) if p['failure_probability'] else (0,)
        for f,x,y in itertools.product(failures,(0,1),(0,1)):
            if x==y and (not p['failure_probability'] or f==x):
                continue
            trees.append(tuple(Trace(path+((a,e),),F(q),fee)
                               for e,q in ((FAIL,f),(0,x),(1,y))))
    return trees


def pmf(p,tree,word):
    loss=defaultdict(F)
    calls=F(0)
    f=F(p['failure_probability'])
    for r in tree:
        prob=F(1)
        for i,(a,x) in enumerate(r.path,1):
            if x>=0:
                prob*=(1-f)*channel(p['reliability'][i-1])[word[i]][x]
            elif x==FAIL:
                prob*=f
        calls+=prob*r.n
        for y,w in ((1,r.q),(0,1-r.q)):
            loss[r.fee+(-1 if y==word[6] else 1)]+=prob*w
    assert sum(loss.values())==1
    return loss,calls


def constraints(p,old,table,dates):
    atoms=sorted({row.fee+direction for t in table+[old] for row in t for direction in (-1,1)})
    for word in itertools.product((0,1),repeat=len(dates)):
        latent=dict(zip(dates,word,strict=True))
        all_pmfs=[pmf(p,t,latent) for t in [old]+table]
        c=[n for d,n in all_pmfs]
        dn=[c[0]-value for value in c[1:]]
        yield False,dn,word,'calls'
        for j,k in enumerate(atoms):
            stop=[sum(w*(x-k) for x,w in d.items() if x>k) for d,n in all_pmfs]
            delta=[stop[0]-mass for mass in stop[1:]]
            yield False,delta,word,str(k)
            if j==0:
                yield True,[v+n/100 for v,n in zip(delta,dn,strict=True)],word,'objective'


def reconstruct(p,old,proof):
    """Compare the primal probabilities and weighted sum of cuts with exact rationals."""
    times={j for r in old for j,(_,x) in enumerate(r.path,1) if x!=NONE}
    if not times:
        assert proof is None and all(not t.fee and not t.path for t in old)
        return dict(upper=F(0),lower=F(0),det=F(0),rows=0),None
    dates=sorted(times|{6})
    columns=templates(p,dates)
    dual,choice=proof
    assert dual
    factors=dict(dual)
    assert len(factors)==len(dual)
    assert all(type(i)==int and type(x)==int and x>0 for i,x in dual)
    select=[(j,F(w)) for j,w in choice]
    assert all(0<=j<len(columns) and w>0 for j,w in select)
    assert len(dict(select))==len(select)
    assert not select or sum(w for j,w in select)==1
    qnum=[F(0)]*len(columns)
    denom=0
    rates=[F(100)]*len(columns)
    gain=F(100) if select else F(0)
    modal=max(select,key=lambda z:z[1])[0] if select else None
    violation=None
    for i,(obj,delta,word,source) in enumerate(constraints(p,old,columns,dates)):
        if i in factors:
            c=factors.pop(i)
            qnum=[x+c*y for x,y in zip(qnum,delta,strict=True)]
            denom+=c*int(obj)
        if obj:
            rates=[min(x,y) for x,y in zip(rates,delta,strict=True)]
        else:
            rates=[x if y>=0 else F(-100) for x,y in zip(rates,delta,strict=True)]
        if select:
            actual=sum(delta[j]*w for j,w in select)
            if obj:
                gain=min(gain,actual)
            else:
                assert actual>=0
                if delta[modal]<0 and violation is None:
                    violation=dict(ticks=dates,signs=word,statistic=source,
                                   deficit=str(-delta[modal]),column=modal)
    assert not factors and denom>0
    up=max([F(0)]+qnum)/denom
    det=max([F(0)]+rates)
    assert up>=gain>=0 and up>=det
    assert not select or gain>=F(1,1<<32)
    item=dict(upper=up,lower=gain,det=det,rows=i+1,modal=violation)
    return item,tuple((w,columns[j]) for j,w in select) if select else None


def split_mixture(old):
    cuts=sorted({F(0),F(1),*(x.q for x in old)})
    return tuple((b-a,tuple(Trace(r.path,F(int(2*r.q>a+b)),r.fee) for r in old))
                 for a,b in zip(cuts,cuts[1:]))


def check_readout(p,entry):
    """Read the public example from stored deltas with no call to native.py."""
    count=0
    assert len(entry['actions']['direct'])==len(entry['deltas'])
    original=codec.canonical(MODEL)
    for (w,expected),delta in zip(entry['actions']['direct'],entry['deltas'],strict=True):
        assert F(w)>0
        actor=BASE
        if delta is not None:
            x=np.asarray(delta)
            assert x.shape==(4,49) and np.isfinite(x).all()
            saved=BASE_WORDS.copy()
            saved[x!=0]+=x[x!=0]
            model=json.loads(original)
            model['network']['w2']=saved[:,:48].tolist()
            model['network']['b2']=saved[:,48].tolist()
            raw=gzip.compress(codec.canonical(model),mtime=0)
            actor=CTX.deploy['NumpyPolicy'](codec.decode(raw))
            row=np.column_stack((actor.network['w2'],actor.network['b2']))
            assert np.array_equal(saved,row)
            assert sum((F(u)-F(v))**2 for u,v in zip(row.flat,BASE_WORDS.flat,strict=True))<=F(25,64)
            count+=1
        rows=present(p,actor)
        check(p,rows)
        assert tag(serial(((F(w),rows),)))==tag([(w,expected)])
    assert original==codec.canonical(MODEL)
    return count


def audit():
    result=source()
    sampled=worlds.sample(result['seed'],result['n'],'schedule-compiler')
    out={}
    for arm,is_stress in (('iid',False),('stress',True)):
        r=result['results'][arm]
        top=r['counts']
        cases=r['certificates']
        totals=Counter()
        decisions=[]
        first={}
        for j,row in enumerate(sampled):
            p=next(orbit(row,is_stress))
            old=retime(p,baseline(p)[2])
            proof=cases.get(str(j))
            line,batch=reconstruct(p,old,proof)
            decisions.append(serial(batch if batch else split_mixture(old)))
            totals['upper']+=-((-line['upper']*UNIT)//1)
            totals['lower']+=line['lower']*UNIT//1
            totals['rows']+=line['rows']
            totals['mixture']+=int(batch is not None)
            totals['only_random']+=int(batch is not None and line['det']==0)
            if line.get('modal'):
                totals['unsafe']+=1
                if not first:
                    first=dict(index=j,**line['modal'])
            totals['max_gap']=max(totals['max_gap'],-((line['lower']-line['upper'])*UNIT//1))
        assert tag(decisions)==result['plans'][arm]['new_rule']
        assert len(cases)==top['cases'] and totals['rows']==top['constraints']
        assert totals['upper']==top['upper_units'] and totals['lower']==top['lower_units']
        assert totals['mixture']==top.get('mixed_found',0)
        assert totals['only_random']==top.get('demonstrated_rng',0)
        assert totals['unsafe']==top.get('modal_violation',0)
        assert totals['max_gap']/UNIT==r['worst_bound']['max_gap']
        for k,item in r['examples'].items():
            if k=='failed' and item['deltas'] is None:
                continue
            p=next(orbit(sampled[item['index']],is_stress))
            totals['example_networks']+=check_readout(p,item)
        print(arm,totals,file=sys.stderr,flush=True)
        out[arm]=dict(records=dict(totals),example=first)
    return dict(result=digest(HERE/'result.json'),audit=digest(HERE/'audit.py'),unit=1/UNIT,**out)


if __name__=='__main__':
    print(json.dumps(audit(),indent=2,sort_keys=True,allow_nan=False))
