"""Run with python3 -I -B seq_tests.py DEPS OUTPUT_DIR. Synthetic data only."""
from pathlib import Path
import sys,json,time,math,random,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import seq_e as s

def insist(flag):
    if not flag:raise ArithmeticError('cross-check failed')

def strip(x):
    return {k:v for k,v in x.items()if k!='cost'}

def num(i,z,k):
    # Independent construction from the specified fractions, denominator 2**17.
    return (1<<17)+((z*(1<<(16-k))-(1<<(8-k)))if i==0 else
                    ((1<<(12-k))-z*(1<<(16-k))))

def legal(g,r):
    return any((wins-losses,losses)==(g,r)for wins in range(3)for losses in range(3-wins))

def probe(h):
    count=0
    for i,d,name in ((0,range(-2,3),'gain'),(1,range(3),'retain')):
        for z in d:
            for k in range(1,9):
                p=num(i,z,k)
                insist(p==h.table[i,z][k-1]==h.public(name,z if i else z+2,1<<(8-k)))
                for x in (2**60,2**60+1,2**60+131071,3*2**59-1,2**61-1):
                    insist(h.call('earn',x,p)==x*p//131072)
                    count+=1
    insist(h.public('earn',2**61-1,196480)==(2**61-1)*196480//131072)
    for x in (2**60,2**61-1):
        for shift in (0,3,4,60,61,62,63):
            insist(h.call('align',x,shift)==h.public('align',x,shift)==
                   (x>>shift if shift else 2**58))
    for x in (0,1,2**54,2**55-1,2**58):
        for t in (2**57,2**58,8*x,8*x+1):
            insist(h.call('meets',*([x]*8),t)==h.public('meets',*([x]*8),t)==int(8*x>=t))
    gate=s.Gate(1,h)
    malformed=[(True,0),(0,False),(0.0,0),(1.1,0),(0,-1),(-3,0)]
    malformed.extend((g,r)for g in range(-2,3)for r in range(3)if not legal(g,r))
    prior=gate.report()
    for g,r in malformed:
        try:gate.feed(g,r)
        except ValueError:pass
        else:raise RuntimeError('invalid observation admitted')
        insist(gate.report()==prior)
    for j in (0,-1,False,1.0):
        try:s.Gate(j)
        except ValueError:pass
        else:raise RuntimeError('invalid candidate admitted')
    return dict(product_cases=count,factors=64,align_cases=14,compare_cases=20,
                invalid_observations=len(malformed),invalid_candidates=4)

def constant_wealth(i,z,n):
    return sum(num(i,z,k)**n for k in range(1,9)), 8<<(17*n)

def exact_runs(runs,j,limit):
    # Within each constant run the eight summands move in the same direction.
    hits=[]
    for i in (0,1):
        p=[1]*8
        n=0
        hit=None
        for g,r,d in runs:
            z=(g,r)[i]
            d=min(d,limit-n)
            factors=[num(i,z,k)for k in range(1,9)]
            def total(m):
                return [x*y**m for x,y in zip(p,factors)]
            def passes(w,m):
                return sum(w)>=(320*j*(j+1))<<(17*(n+m))
            if d<=0:break
            if max(factors)<131072:
                p=total(d)
            else:
                insist(min(factors)>131072)
                end=total(d)
                if passes(end,d):
                    a,b=0,d
                    while a+1<b:
                        m=(a+b)//2
                        if passes(total(m),m):b=m
                        else:a=m
                    hit=n+b
                    break
                p=end
            n+=d
        hits.append(hit)
    return hits

def exact_stream(data,j,limit):
    p=[[1]*8 for _ in range(2)]
    hits=[None,None]
    for n,pair in enumerate(data[:limit],1):
        for i,z in enumerate(pair):
            if hits[i]:continue
            for k in range(1,9):
                p[i][k-1]*=num(i,z,k)
            if sum(p[i])>=(320*j*(j+1))<<(17*n):hits[i]=n
    return hits

def compress(g):
    out=[]
    for z in g:
        if out and z==out[-1][:2]:out[-1]=(*z,out[-1][2]+1)
        else:out.append((*z,1))
    return out

def verify_gate(h,results,times,name,data,j,full=False,short=False):
    costs={}
    timings={}
    for mode in (('full','edge','python')if full else('edge','python')):
        start=time.perf_counter_ns()
        cpu=time.process_time_ns()
        a=s.first_pass(data,j,h,mode=mode)
        timings[mode]=dict(cpu_ns=time.process_time_ns()-cpu,elapsed_ns=time.perf_counter_ns()-start)
        if costs:insist(strip(a)==truth)
        truth=strip(a)
        costs[mode]=a['cost']
        c=a['cost']
        insist(c['hia_calls']==17*c['hia_metric_steps'] and
               c['hia_instructions']==149*c['hia_metric_steps'])
    n=a['processed']
    insist(n==len(data)or n==a['prefix'])
    hits=(exact_stream(data,j,n)if short else exact_runs(compress(data),j,n))
    for i,(actual,lo,hi)in enumerate(zip(hits,a['earliest_possible'],(a['gain'],a['retain']))):
        if actual is not None:insist(lo is not None and lo<=actual)
        if hi is not None:insist(actual is not None and actual<=hi)
        if not a['ambiguous'][i]:insist(lo==hi==actual)
    times[name]=timings
    results[name]=dict(**truth,exact_hits=hits,cost=costs)
    return a

def run(deps,out):
    start=time.perf_counter_ns()
    h=s.Hia(deps)
    timing=dict(engine_elapsed_ns=time.perf_counter_ns()-start)
    init=dict(calls=h.count,instructions=h.steps)
    insist(init==dict(calls=64,instructions=640))
    probes=probe(h)
    results={}
    def verify(*args,**kw):return verify_gate(h,results,timing,*args,**kw)
    z=verify('long_negative',[(-2,2)]*65536,1,full=True)
    insist(not z['approved']and z['minimum_exponent']<-65536)
    print('long test done',timing['long_negative'],flush=True)
    for j in (1,2,3,10,100):
        a=verify('perfect_'+str(j),[(2,0)]*4096,j,full=True)
        insist(a['prefix']==a['retain'])
    z=verify('old_horizon',[(2,0)]*384,1)
    insist(z['gain']==16 and z['retain']is None)
    x,y=constant_wealth(1,0,384)
    max384=(x*10**9)//y
    z=verify('no_gain',[(0,0)]*2048,1,full=True)
    insist(z['gain']is None and z['retain']==413)
    z=verify('early_shift',[(2,0)]*500+[(-2,2)]*500,1)
    insist(z['prefix']==413)
    z=verify('late_shift',[(-2,2)]*500+[(2,0)]*500,1)
    insist(not z['approved'])
    z=verify('recover',[(0,0)]*500+[(-2,2)]*12000+[(2,0)]*25000,1)
    insist(z['prefix']==25113 and z['retain']==413)
    plain=[2**60]*8
    for i in range(12000):
        plain=[m*num(0,-2,k)//131072 for k,m in enumerate(plain,1)]
    insist(plain==[0]*8)
    n=4800
    x,y=constant_wealth(1,0,n)
    j=(math.isqrt(1+4*(x//(40*y)))-1)//2
    z=verify('round_down',[(2,0)]*(n+2),j,full=True)
    insist(z['prefix']==n+1 and z['earliest_possible'][1]==n and z['ambiguous'][1]==1)
    rng=random.Random(260117)
    for name,good,bad in [('gain_null',25,25),('loss_null',250,110),('both_ok',300,15)]:
        obs=[(1,0)if u<good else(-1,1)if u<good+bad else(0,0)
             for u in (rng.randrange(1000)for _ in range(3000))]
        verify(name,obs,1,short=True,full=True)
    # Exact early refusal proof under any legal continuation: even the best run is too short.
    # Additional independent tests for all legal outcomes at the input boundary.
    for g in range(-2,3):
        for r in range(3):
            if not legal(g,r):continue
            insist(s.first_pass([(g,r)],1,h,mode='full')['processed']==1)
    a=dict(program=h.program.sha256,engine_setup=init,probes=probes,results=results,
           low_plain_after_12000=plain,retain384_floor_nano=max384,
           windows=dict(pairs=65536,max_pairs=s.MAX_N),mix_seed=260117,
           checked_integer_vm_calls=h.count,checked_integer_vm_instructions=h.steps,
           vm_count=h.rotations)
    out=Path(out)
    out.mkdir(exist_ok=True)
    for name,d in [('seq_report',a),('seq_seconds',timing)]:
        data=(json.dumps(d,sort_keys=True,indent=2)+'\n').encode()
        (out/(name+'.json')).write_bytes(data)
        print(name,len(data),hashlib.sha256(data).hexdigest())
    print(h.count,h.steps,h.rotations)
    print({k:(r['gain'],r['retain'],r['prefix'],r['ambiguous'])for k,r in results.items()})

if __name__=='__main__':
    run(sys.argv[1],sys.argv[2])
