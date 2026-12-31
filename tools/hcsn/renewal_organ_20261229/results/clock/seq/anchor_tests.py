"""Fresh synthetic checks. Run python3 -I -B anchor_tests.py DEPS OUTPUT_DIR."""
from pathlib import Path
import sys,json,hashlib,time,random,itertools,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seq_anchor import Audit,Book,MIX,limits,factors,DEN,STAKES
from seq_e import Hia,first_pass,step,Q

def check(x):
    if not x:raise ArithmeticError('test failed')

def data(kind,k,u):
    if not k:
        return tuple(3*int(u<t)for t in (20,24,40,56))
    prior=3 if not kind.startswith('sparse')or u==0 else 0
    answer=3 if kind.endswith('good')or(kind=='sparse_bad'and not prior)else 0
    return prior,prior,prior,answer

def draw(kind,policy,relative,h,mode,seed=312157,N=65536):
    coin=random.Random(seed)
    gen=[random.Random(seed+1),random.Random(seed+2)]
    collapse=policy=='pooled'
    gate=Audit(1,[1]if collapse else [4095,1],relative,h,mode)
    rare=0
    records=0
    for n in range(N):
        route=gate.recommend()if policy=='targeted'else MIX
        group=int(coin.randrange(4096)==0)if route==MIX else route
        k=0 if collapse else group
        rare+=group
        # The actual generator can withhold C until need() is known. Here masks are cheap.
        p,a,s,c=data(kind,group,gen[group].randrange(64))
        records+=int(group and s!=0)
        use=gate.need(route,k,(p,a,s))
        if gate.advance(route,k,(p,a,s),c if use else None):break
    return dict(**gate.report(),rare=rare,rare_old_nonempty=records)

def lineage(h):
    # A owns 0..31. Each fresh child deletes 4 of A and adds 16 independent new successes.
    def mask(t,u):return 3*int(4*t<=u<32+16*t)
    out=[]
    for j in range(1,9):
        rng=random.Random(812000+j)
        rows=[rng.randrange(256) for _ in range(65536)]
        def old(t):
            for u in rows:
                p=mask(t,u)
                c=mask(j,u)
                yield c.bit_count()-p.bit_count(),(p&~c).bit_count()
        a=first_pass(old(j-1),j,h,'edge')
        b=first_pass(old(0),j,h,'edge')
        guard=Audit(j,[1],False,h,'edge')
        for u in rows[:4096]:
            if guard.advance(MIX,0,(mask(j-1,u),mask(0,u),3*int(u<192)),mask(j,u)):break
        check(a['approved'] and not guard.passed and guard.gains[2].hit is None)
        out.append(dict(j=j,total_hits=32+12*j,parent_gain=12,parent_loss=4,
                   mother_loss=4*j,strong_gain=32+12*j-192,
                   adjacent=a['prefix'],mother=b['prefix'],joint=guard.passed))
    return out

def exact_null(horizon=1024):
    # One critical group, K=2 throughout, Y=r/2 is Bernoulli(1/32).
    # All wealths only depend on #failures. Exiting paths are removed exactly once.
    # 32-based integer path masses avoid floating calculations in all comparisons.
    alive=[1];exited=0;cut=-1;out=[]
    for n in range(1,horizon+1):
        nxt=[0]*(n+1)
        for f,c in enumerate(alive):
            nxt[f]+=31*c
            nxt[f+1]+=c
        exited*=32
        # With another success the critical failure count cannot fall.
        def hit(f):
            return sum((1024+p)**(n-f)*(1024-31*p)**f for p in (33,33,33,33,32,16,8,2))>=(320<<(10*n))
        while cut<n and hit(cut+1):cut+=1
        for i in range(cut+1):
            exited+=nxt[i]
            nxt[i]=0
        alive=nxt
        denom=32**n
        check(exited+sum(alive)==denom and exited*40<=denom)
        if n in (116,117,128,130,131,132,160,256,512,horizon):
            out.append(dict(n=n,max_failure=cut,false_approval_floor_nano=(exited*10**9)//denom,
                mass_sha256=hashlib.sha256(str(exited).encode()).hexdigest()))
    return out

def exact_tail(h):
    # Fixed identical clean prefix. Enumerate all six (opportunities, losses) outcomes.
    H,b,t=limits(1)
    loss=factors(h)
    observed=0
    result={}
    def advance(pair,old,ex,n):
        k,r=pair
        state,total,flag=step(old,loss[pair],b,t,h)
        # Independent exact construction with denominator 2048.
        factors=[2048+v*(k-32*r)for v in (33,33,33,33,32,16,8,2)]
        ex=tuple(a*x for a,x in zip(ex,factors))
        check(flag==(sum(ex)>=(8*H)<<(11*n)))
        check(all(Q<=m<2*Q for m,e in state))
        return state,ex,flag
    pre=((Q,0),)*8
    prod=(1,)*8
    for n in range(1,128):
        pre,prod,hit=advance((2,0),pre,prod,n)
        check(not hit)
    for suffix in itertools.product(sorted(loss),repeat=5):
        old=pre;ex=prod
        when=None
        for n,pair in enumerate(suffix,128):
            old,ex,flag=advance(pair,old,ex,n)
            observed+=1
            if flag:
                when=n
                break
        key=str(when)
        result[key]=result.get(key,0)+1
    check(sum(result.values())==6**5 and len(result)>=2)
    return dict(prefix=127,steps=observed,outcomes=result)

def replay(h):
    args=('v0','mother','competitor',[4095,1])
    def rejected(call):
        try:call()
        except ValueError:return True
        return False
    a=Book(*args,engine=h,mode='full')
    log=[]
    def emit(*event):
        result=a.apply(*event)
        log.append(event)
        return result
    emit('open','v1')
    emit('reserve',0,MIX)
    check(rejected(lambda:a.reserve(1,MIX))and rejected(lambda:a.observe(1,0,1,1,1,3)))
    emit('observe',0,0,1,1,1,3)
    check(rejected(lambda:a.reserve(0,MIX))and rejected(lambda:a.observe(0,0,1,1,1,3)))
    emit('reserve',1,1)
    check(rejected(lambda:a.observe(1,0,1,1,1,3))and rejected(lambda:a.observe(1,1,1,1,1,None)))
    emit('decline')
    emit('open','v2')
    check(a.j==2 and rejected(lambda:a.reserve(1,1))and a.versions[0]=='v0')
    for i in range(2,2000):
        route=a.gate.recommend()
        emit('reserve',i,route)
        if emit('observe',i,0 if route==MIX else route,1,1,1,3):break
    check(a.versions[0]=='v2' and not a.live)
    # Durable prefix replay with a pending reservation. No fresh draw when replaying.
    b=Book(*args,engine=h,mode='full')
    for ev in log[:7]:b.apply(*ev)
    check(b.pending==(2,MIX)and rejected(lambda:b.reserve(888888,MIX)))
    for ev in log[7:]:b.apply(*ev)
    check((a.j,a.seen,a.versions,a.gate.report())==(b.j,b.seen,b.versions,b.gate.report()))
    # Fabricating a fresh identity for a replay is outside the contract.
    forged=Book('v0','A','S',[1])
    forged.open('child')
    for i in range(1000):
        forged.reserve(i,MIX)
        if forged.observe(i,0,1,1,1,3):break
    check(forged.gate.passed)
    return dict(blocked_attempts=8,opened=a.j,spent=len(a.seen),passed_pair=a.gate.n,
             crash_and_resume=True,renamed_replay_at=forged.gate.n)

def bounds():
    D=10**9
    old_min=next(i for i in range(1000)if 40*31**i<=32**i)
    hot=Audit(1,[1],True)
    # Isolate retention by maintaining a gain-null, always-clean baseline.
    for i in range(1000):
        hot.advance(MIX,0,(3,3,3),3)
        if hot.keep[0][0].hit:break
    old=first_pass([(0,0)]*1024,1)
    # Global chance of seeing no rare failure in 65,536 total pairs under the tight null.
    num=131071**65536;den=1<<1114112
    upper=(D*(41*den-40*num)+40*den-1)//(40*den)
    return dict(ideal_empty_loss=old_min,new_no_losses=hot.keep[0][0].hit,
                old_no_losses=old['retain'],natural_power_cap_ceil_nano=upper)

def run(deps,out):
    h=Hia(deps)
    start=time.process_time_ns()
    result=dict(program=h.program.sha256,lineage=lineage(h),bounds=bounds(),
                exact=exact_null(),replay=replay(h),tail=exact_tail(h))
    print('discrete checks',result['bounds'],result['tail'],flush=True)
    cases={}
    for kind in ('dense_good','dense_bad','sparse_good','sparse_bad'):
        for policy,relative in (('pooled',True),('natural',True),
                                ('targeted',False),('targeted',True)):
            name='_'.join((kind,policy,'relative'if relative else'raw'))
            actual=draw(kind,policy,relative,h,'full')
            control=draw(kind,policy,relative,None,'python')
            for k,v in control.items():
                if k not in ('vm_updates','mode'):check(v==actual[k])
            check(actual['vm_updates']==actual['unique_updates'])
            cases[name]=actual
    check(not cases['dense_good_natural_relative']['passed'])
    for k in ('dense_bad','sparse_bad'):
        check(cases[k+'_pooled_relative']['passed'] and not cases[k+'_targeted_relative']['passed'])
    check(cases['sparse_bad_targeted_raw']['passed'])
    check(cases['sparse_good_targeted_relative']['passed'])
    # Independent worst propagation of the minimum stake factor through 65,536 pairs.
    g=Audit(1,[1],True,h,'edge')
    for i in range(65536):g.advance(MIX,0,(3,3,3),0)
    exps=[e for m,e in g.keep[0][0].state]
    check(min(exps)==-655360 and not g.passed)
    result.update(cases=cases,worst_exponent=exps,stress=g.report(),vm_calls=h.count,
                  vm_steps=h.steps,machines=h.rotations)
    cost=dict(cpu_ns=time.process_time_ns()-start)
    out=Path(out);out.mkdir(exist_ok=True)
    for name,record in (('anchor_report',result),('anchor_cpu',cost)):
        raw=(json.dumps(record,sort_keys=True,indent=2)+'\n').encode()
        (out/(name+'.json')).write_bytes(raw)
        print(name,len(raw),hashlib.sha256(raw).hexdigest())
    print('calls, steps, ns',h.count,h.steps,cost)
    print({k:(z['n'],z['mix'],z['candidate_pairs'],z['rare'],z['passed'],z['unique_updates'])
           for k,z in cases.items()})
    print(result['lineage'],result['replay'])

if __name__=='__main__':
    run(sys.argv[1],sys.argv[2])
