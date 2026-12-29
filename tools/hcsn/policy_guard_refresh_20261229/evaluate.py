"""Reproduce frozen guard decisions and test certified policy-specific anchors.
No model execution or Rust compilation. Use only the pinned public inputs.
"""
import hashlib
import itertools
import json
import math
import sys
import types
from fractions import Fraction as F
from pathlib import Path

BASE = Path('research/hcsn_policy_guard_refresh_20261229')
GUARD = 'experiments/multimodal_output_portfolio/baseline_policy_guard_20261229/'
TABLE = 'research/ndu_portfolio_continuation_20261229/rust_moment_ndu/actual_stationary_enclosure_v1/gates_v1/qualification_v1/'
SOURCES = 'ba4a99cf2baed89b7483bf827700369fc21876201e03a18cf48e82baf867449e'
CASES = '75ad73a4e916f75c72162554186bf586027a87f8e795b5ca2cee4bbc817c21b8'
S = 10**45
OUT = 10**18


def checked(p, digest):
    b = Path(p).read_bytes()
    if hashlib.sha256(b).hexdigest() != digest:
        raise ValueError(str(p))
    return b


lock = json.loads(checked(BASE/'SOURCE_LOCK.json', SOURCES))


def read(p):
    return checked(p, lock['mirror_rehashed'][p])


def import_pinned():
    root = '_fixed_guard_api'
    pkg = types.ModuleType(root)
    pkg.__path__ = []
    sys.modules[root] = pkg
    for name in ('guard', 'qualify_guard'):
        path = GUARD+name+'.py'
        module = types.ModuleType(root+'.'+name)
        module.__package__ = root
        module.__file__ = path
        sys.modules[module.__name__] = module
        setattr(pkg, name, module)
        exec(compile(read(path), path, 'exec'), module.__dict__)
    return pkg.guard.conservative_improvement, pkg.qualify_guard


def reproduce_160(original):
    stored = json.loads(read(GUARD+'actual/exact/results/QUALIFICATION.json'))
    rows = stored['cases']
    assert stored['all_passed'] and len(rows)==160
    tests = {name:original.check_model(model, baseline, anchor, width)
             for name,model,baseline,anchor,width in original.grid_cases()}
    for i in range(144,160):
        name = rows[i]['name']
        tests[name] = (original.named_case if i<150 else original.invalid_case)(name)
    assert len(tests)==160
    for row in rows:
        assert row['passed'] and row['details']==tests[row['name']]
    return len(tests)


def q(x):
    return F.from_float(float(x))


def down(x):
    return (x*OUT)//1


def up(x):
    return -down(-x)


def ceildiv(a,b):
    return -(-a//b)


def log_cosh(x):
    # Integer lower/upper arithmetic on scaled nonnegative terms.
    assert abs(x)<=2
    if not x:
        return F(0),F(0)
    t=x*x
    n,d=t.numerator,t.denominator
    a=b=c=h=S
    for k in range(1,25):
        den=d*(2*k-1)*2*k
        a=a*n//den
        b=ceildiv(b*n,den)
        c+=a
        h+=b
    # From k=25 on, subsequent term ratios <=4/(51*52)<1/2.
    h+=2*ceildiv(b*n,d*49*50)
    z=(c-S)*S//(c+S)
    w=ceildiv((h-S)*S,h+S)
    assert 0<=z<=w and 5*w<=3*S
    low=high=0
    a,b=z,w
    for j in range(64):
        low+=2*a//(2*j+1)
        high+=ceildiv(2*b,2*j+1)
        a=a*z*z//(S*S)
        b=ceildiv(b*w*w,S*S)
    # The next power is 129, and 1/(1-w^2) <= 2 in unscaled units.
    high+=ceildiv(4*b,129)
    return F(low,S),F(high,S)


def lhs(x,p):
    d,r,l=p[:3]
    base=(1+d*r)*x
    if not l:
        return base,base
    lo,hi=log_cosh(x)
    return base+d*l*lo,base+d*l*hi


def rhs(m,s,a,values):
    d,r,l,b,k,R=m['p']
    w=m['counts'][s][a]
    n=sum(w)
    assert len(w)==len(values)==4 and all(type(x) is int and x>=0 for x in w)
    assert all(-k<=v<=0 for v in values) and 0<n<=10**9
    rate=q(m['rewards'][s][a])
    assert -R<=rate<=0
    z=sum(x*y for x,y in zip(w,values))/n
    variance=sum(x*(y-z)**2 for x,y in zip(w,values))/n
    root=1+variance/d
    a=math.isqrt(root.numerator*S*S//root.denominator)
    lo=F(a,S)
    hi=lo if lo*lo==root else F(a+1,S)
    assert lo*lo<=root<=hi*hi
    return z+d*rate-b*d*(hi-1),z+d*rate-b*d*(lo-1)


def prepare(model):
    p=tuple(map(q,model['parameters']))
    d,r,l,b,k,R=p
    assert d>0 and r>l>=0 and 0<=b*k<=1 and 0<k<=2 and R>=0
    assert (r-l)*k>R+b*k*k/(8*d)
    return dict(model,p=p,c=1/(1+d*(r-l)))


def verify_row(m,f,guard):
    assert len(f)==74 and int(f[16])<=100000 and int(f[73])<=1000000
    c,D,P,g,E,L=map(q,f[10:16])
    assert m['c']<=c<1
    cap=m['p'][4]
    v=list(map(q,f[2:6]))
    pi=tuple(map(int,f[6:10]))
    table=[]
    for s,k in enumerate(pi):
        row=[]
        for a in range(2):
            i=2*s+a
            lo,hi=map(q,f[41+2*i:43+2*i])
            assert -cap<=lo<=hi<=0
            z=rhs(m,s,a,v)
            if z==(0,0):
                assert lo<=0<=hi
            else:
                assert lhs(lo,m['p'])[1]<=z[0] and lhs(hi,m['p'])[0]>=z[1],(m['id'],s,a)
            point,rad=q(f[57+i]),q(f[65+i])
            assert rad>=0
            if z==(0,0):
                assert abs(point)<=rad
            else:
                assert lhs(max(-cap,point-rad),m['p'])[1]<=z[0]
                assert lhs(min(F(0),point+rad),m['p'])[0]>=z[1]
            row.append((lo,hi))
        table.append(row)
        bell=tuple(max(t) for t in zip(*row))
        selected=row[k]
        assert tuple(map(q,f[17+2*s:19+2*s]))==bell
        assert tuple(map(q,f[25+2*s:27+2*s]))==selected
        assert max(abs(v[s]-x) for x in bell)<=D
        assert max(abs(v[s]-x) for x in selected)<=P
        assert bell[1]-selected[0]<=g
        lower,upper=map(q,f[33+2*s:35+2*s])
        assert -cap<=lower<=max(-cap,v[s]-E) and min(F(0),v[s]+E)<=upper<=0
    assert min(cap,D/(1-c))<=E
    assert min(cap,(2*c*D+g)/(1-c),c*(D+P)/(1-c)+g)<=L
    decision=guard(v,table,pi,c,cap,[[0,0]]*4)
    assert decision.policy==pi
    assert decision.baseline_value_error_upper<cap
    check_bounds(decision,v,table,c)
    return dict(model_id=m['id'],case=int(f[1]),anchor=list(map(str,v)),decision=decision.to_mapping())


def check_bounds(decision,v,intervals,c):
    E=decision.baseline_value_error_upper
    # Zero model error on this known finite operator, uncapped branch only.
    assert (1-c)*E==decision.baseline_residual_upper
    for s,b in enumerate(decision.baseline):
        a=1-b
        l=intervals[s][a][0]
        first=l-v[s]-(1+c)*E
        second=l-intervals[s][b][1]-2*c*E
        assert first<=second==decision.lower_advantages[s][a]


def proposal(m,s,a,values):
    # Binary64 proposes candidate anchors only. Never used directly as a bound.
    d,r,l,b,k,R=m['parameters']
    weights=m['counts'][s][a]
    n=sum(weights)
    mean=math.fsum(x*y for x,y in zip(weights,values))/n
    var=math.fsum(x*(y-mean)**2 for x,y in zip(weights,values))/n
    z=mean+d*m['rewards'][s][a]-b*var/(1+math.sqrt(1+var/d))
    y=z/(1+d*r)
    if l:
        for _ in range(5):
            y-=((1+d*r)*y+d*l*math.log(math.cosh(y))-z)/(1+d*r+d*l*math.tanh(y))
    assert math.isfinite(y)
    return min(0.,max(-k,y))


def reanchor(m,pi):
    # Start at zero and iterate only the supplied baseline. No policy oracle.
    v=[0.0]*4
    for step in range(1,513):
        w=[proposal(m,s,a,v) for s,a in enumerate(pi)]
        if max(abs(x-y) for x,y in zip(v,w))<=1e-14:
            return tuple(F(round(x*10**12),10**12) for x in w),step
        v=w
    raise ArithmeticError('proposal sweep budget')


def enclose(m,s,a,v):
    z=rhs(m,s,a,v)
    y=q(proposal(m,s,a,list(map(float,v))))
    low,high=lhs(y,m['p'])
    err=m['c']*max(abs(low-z[1]),abs(high-z[0]))
    return max(-m['p'][4],y-err),min(F(0),y+err)


def evaluate_fresh(m,pi,guard):
    v,steps=reanchor(m,pi)
    table=[[enclose(m,s,a,v) for a in (0,1)] for s in range(4)]
    c=m['c']
    cap=m['p'][4]
    out=guard(v,table,pi,c,cap,[[0,0]]*4)
    check_bounds(out,v,table,c)
    E=out.baseline_value_error_upper
    # If no alternative has a strictly negative upper bound, report unresolved.
    upper=max(table[s][1-k][1]-v[s]+(1+c)*E for s,k in enumerate(pi))
    done=out.policy==pi
    if done:
        assert upper<0,'unresolved, no positive lower bound is insufficient'
    else:
        assert all(out.selected_gain_lowers[s]>0 for s in range(4) if out.policy[s]!=pi[s])
    return dict(v=v,steps=steps,table=table,result=out,E=E,upper=upper)


def code(policy):
    return ''.join(map(str,policy))


def all_policies(m,guard):
    policies=list(itertools.product([0,1],repeat=4))
    # Evaluate each table independently. Comparisons start only after every
    # certified decision for this model is fixed.
    frozen={p:evaluate_fresh(m,p,guard) for p in policies}
    terminal=[p for p,q0 in frozen.items() if q0['result'].policy==p]
    assert len(terminal)==1
    target=terminal[0]
    progress={}
    direct=changes=0
    for p,w in frozen.items():
        out=w['result']
        successor=frozen[out.policy]
        changed=[s for s in range(4) if p[s]!=out.policy[s]]
        changes+=len(changed)
        for s in range(4):
            change=successor['v'][s]-w['v'][s]
            radius=w['E']+successor['E']
            # A separately evaluated interval must not contradict the
            # improvement guarantee, including in unchanged states.
            assert change+radius>=out.selected_gain_lowers[s]
            if s in changed:
                assert change-radius>0
                direct+=1
        path=[p]
        while path[-1]!=target:
            nxt=frozen[path[-1]]['result'].policy
            assert nxt not in path and len(path)<16
            path.append(nxt)
        progress[code(p)]=dict(next=code(out.policy),rounds=len(path)-1,
            anchor_error_upper=up(w['E']),changes=len(changed),
            replacement_gain_lower=down(min((out.selected_gain_lowers[s] for s in changed),default=F(0))))
    return frozen,dict(model=m['id'],terminal=code(target),
        terminal_alternative_upper=up(frozen[target]['upper']),
        proposal_sweeps=sum(q0['steps'] for q0 in frozen.values()),
        independent_changed_positive=direct,changes=changes,baselines=progress)


def check_previous(models,frozen,records,guard):
    old_rows=[]
    new=[]
    raw=read(TABLE+'RUST_OUTPUT.tsv').decode().splitlines()
    old=read(TABLE+'PRIOR_RUST_OUTPUT.tsv').decode().splitlines()
    assert len(raw)==54 and len(old)==18
    for i,x in enumerate(raw):
        f=x.split('\t')
        mid,case=divmod(i,3)
        assert tuple(map(int,f[:2]))==(mid,case)
        m=models[mid]
        old_rows.append(verify_row(m,f,guard))
        prev=old[mid].split('\t')
        prev_actions=tuple(map(int,prev[15:19]))
        prev_values=tuple(map(q,prev[7:11]))
        assert code(prev_actions)==records[mid]['terminal']
        baseline=tuple(map(int,f[6:10]))
        assert baseline==tuple(1-a if case==1 else a for a in prev_actions)
        assert tuple(map(q,f[2:6]))==(prev_values if case!=2 else (0,0,0,0))
        if case!=1:
            assert frozen[mid][baseline]['result'].policy==baseline
            continue
        start=frozen[mid][baseline]
        first=start['result']
        last=frozen[mid][prev_actions]
        improvements=[last['v'][s]-start['v'][s]-start['E']-last['E'] for s in range(4)]
        assert min(improvements)>0 and first.policy!=baseline
        sensitivity={}
        for error in [F(0),F(1,10**8),F(1,10**6),F(1,10**4),F(1,1000),F(1,100)]:
            test=guard(start['v'],start['table'],baseline,m['c'],m['p'][4],[[error,error]]*4)
            sensitivity[str(error)]=sum(x!=y for x,y in zip(test.policy,baseline))
        new.append(dict(model=mid,flipped=code(baseline),first=code(first.policy),
            first_selected_lowers=[down(x) for x in first.selected_gain_lowers],
            old_E_upper=up(F(old_rows[-1]['decision']['baseline_value_error_upper'])),
            fresh_E_upper=up(start['E']),final_gain_lower=list(map(down,improvements)),
            hypothetical_model_error_replacements=sensitivity))
    assert old_rows==json.loads(read(GUARD+'actual/replay/results/DECISIONS.json'))
    exact_bytes=(json.dumps(old_rows,indent=2,allow_nan=False)+'\n').encode()
    assert exact_bytes==read(GUARD+'actual/replay/results/DECISIONS.json')
    return new,hashlib.sha256(exact_bytes).hexdigest()


def solve(guard):
    models=[prepare(m) for m in json.loads(read(TABLE+'INPUTS.json'))]
    assert [m['id'] for m in models]==list(range(18))
    frozen,records=zip(*(all_policies(m,guard) for m in models))
    new,digest=check_previous(models,frozen,records,guard)
    stats=[u for r in records for u in r['baselines'].values()]
    rev=[r['baselines'][v['flipped']] for r,v in zip(records,new)]
    def hist(z):
        counts={}
        for q0 in z:
            n=str(q0['rounds'])
            counts[n]=counts.get(n,0)+1
        return counts
    metrics=dict(original_decisions_sha256=digest,replayed=54,old_replaced=0,
        stage5_action_intervals=54*8,initial_policies=len(stats),
        proposal_sweeps=sum(r['proposal_sweeps'] for r in records),
        certified_bound_max=max(s['anchor_error_upper'] for s in stats),
        fresh_changes=sum(s['changes'] for s in stats),
        changed_intervals_independently_positive=sum(r['independent_changed_positive'] for r in records),
        nontrivial_policy_improvements=sum(s['rounds']>0 for s in stats),
        terminal_policies=sum(s['rounds']==0 for s in stats),all_rounds=hist(stats),
        reversed_rounds=hist(rev),reversed_first_changes=sum(s['changes'] for s in rev),
        reversed_min_terminal_gain_lower=min(min(r['final_gain_lower']) for r in new),
        reversed_max_terminal_gain_lower=max(max(r['final_gain_lower']) for r in new),
        reversed_min_first_replaced_lower=min(g for r in new for g in r['first_selected_lowers'] if g>0),
        reversed_hypothetical={e:sum(r['hypothetical_model_error_replacements'][e] for r in new)
                             for e in new[0]['hypothetical_model_error_replacements']})
    return dict(scale=OUT,metrics=metrics,reversed_cases=new),dict(scale=OUT,models=records)


def event_tests(guard):
    # Prior reports contain root utilities from solving finite absorbing leaves.
    # Since those leaves cannot be influenced again, eliminate them exactly.
    archive=json.loads(checked(BASE/'PRIOR_CASES.json',CASES))
    K=int(archive['scale'])
    def read_pair(entry,base,choice):
        return [tuple(F(int(x),K) for x in entry[k]) for k in (base,choice)]
    def decide(t,e=(F(0),F(0)),cost=F(0),threshold=F(0)):
        adjusted=[t[0],tuple(x-cost for x in t[1])]
        out=guard([adjusted[0][0]],[adjusted],[0],0,4,[e],threshold)
        assert out.lower_advantages[0][1]==adjusted[1][0]-adjusted[0][1]-sum(e)
        return dict(changed=bool(out.policy[0]),utility_gap_lower=down(out.lower_advantages[0][1]))
    def retain(t,old_regressions):
        # A strict, separate admission mask for the two-action example.
        # This checks declared OLD endpoint losses, not all future outputs.
        allowed=not old_regressions
        row=list(t) if allowed else [t[0]]
        out=guard([row[0][0]],[row],[0],0,4,[[0]*len(row)])
        return dict(decision=decide(t),old_regressions=old_regressions,
                    protected_choice=bool(out.policy[0]))
    docs={}
    for lag,item in archive['docs'].items():
        t=read_pair(item['root'],'D','U')
        result=retain(t,item['old_regressions'])
        assert result['decision']['changed'] and not result['protected_choice']
        result['with_cost_1_512']=decide(t,cost=F(1,512))
        result['both_errors_1_1024']=decide(t,e=(F(1,1024),F(1,1024)))
        docs[lag]=result
    widths={}
    for width,item in archive['scale_comparison'].items():
        t=read_pair(item['root'],'previous','patch')
        tested=retain(t,item['old_regressions'])
        weak=decide(read_pair(item['root'],'equal','patch'))
        assert weak['changed'] and not tested['decision']['changed']
        widths[width]=dict(versus_equal=weak,versus_previous=tested)
    # Old/new request weights 1:3, then 3:1. The roles of the two actions
    # exchange, with unchanged variance and opposite gain of exactly 1/1024.
    t=read_pair(archive['edit'],'keep','edit')
    true_delta=F(1,1024)
    assert t[1][0]-t[0][1]<=true_delta<=t[1][1]-t[0][0]
    retained=retain(t,1)
    reversed_truth=decide(t[::-1])
    corrected=decide(t,e=(true_delta,true_delta))
    charged=decide(t,cost=F(3,2048))
    assert retained['decision']['changed'] and not retained['protected_choice']
    assert not any(x['changed'] for x in (reversed_truth,corrected,charged))
    return dict(scale=OUT,documents=docs,widths=widths,drive=dict(
        declared=retained,changed_law_true=reversed_truth,changed_law_valid_errors=corrected,
        charged=charged,old_squared_error='1/256',uncharged_gain='1/1024',
        actual_gain_if_stale_law='-1/1024',actual_gain_after_cost='-1/2048'))


def calculate():
    guard,original=import_pinned()
    n=reproduce_160(original)
    summary,traces=solve(guard)
    report=dict(source_index=SOURCES,prior_cases=CASES,replayed_exact=n,**summary)
    return {'SUMMARY.json':report,'POLICIES.json':traces,'RETENTION.json':event_tests(guard)}


def encode(name,obj):
    return (json.dumps(obj,sort_keys=True,allow_nan=False,
                       **({'separators':(',',':')} if name=='POLICIES.json' else {'indent':2}))+'\n').encode()


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('requires assertions')
    if len(sys.argv)==2 and sys.argv[1]=='--sources':
        for name in lock['mirror_rehashed']:
            read(name)
        print(len(lock['mirror_rehashed']))
    else:
        if len(sys.argv)!=2:
            raise ValueError('supply an unused output directory')
        target=Path(sys.argv[1])
        target.mkdir()
        for name,obj in calculate().items():
            with (target/name).open('xb') as file:
                file.write(encode(name,obj))
