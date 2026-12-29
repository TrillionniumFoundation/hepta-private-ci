"""P445. Offline recalculation with directed integer bounds. No project dependencies."""
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import base64,json,math,struct,sys,zlib

PATH=Path(__file__).resolve().parent
M=1<<176
S=1<<112
RHO=F(0.4)
CURV=F(0.15)

def ck(ok,why):
    if not ok:raise ValueError(why)

def unpack(blob):
    return zlib.decompress(base64.b64decode(blob,validate=True))

def values(blob,count):
    return struct.unpack('>'+str(count)+'d',unpack(blob))

def up(a,b):
    return -((-a)//b)

def rise(f):
    x=float(f)
    return math.nextafter(x,math.inf) if F(x)<f else x

def log_small(a,b):
    """ln(a/b) by positive 2*atanh((a-b)/(a+b)), scaled integer endpoints."""
    ck(b<=a<=2*b,"unit range")
    n,d=a-b,a+b
    lo=hi=0
    l,h=M*n//d,up(M*n,d)
    nn,dd=n*n,d*d
    for k in range(1,68,2):
        lo+=l//k
        hi+=up(h,k)
        l=l*nn//dd
        h=up(h*nn,dd)
    # h bounds the next power z**69; later denominators are at least 69.
    return 2*lo,2*(hi+up(h*dd,69*(dd-nn)))

LOG2=log_small(2,1)

def log_part(c,j):
    p=c.bit_length()-M.bit_length()
    return p*LOG2[j]+log_small(c,M<<p)[j]

@lru_cache(maxsize=1200)
def logcosh(x):
    x=abs(x)
    if x>100:
        # e^x/2 <= cosh(x) <= e^x.
        return x-F(LOG2[1],M),x
    ck(x<=5,"ordinary case domain")
    a,b=x.as_integer_ratio()
    l=h=lo=hi=M
    for i in range(1,49):
        l=l*a//(i*b)
        h=up(h*a,i*b)
        lo+=l
        hi+=h
    hi+=up(h*a*50,49*(50*b-a))  # term 49 then ratios at most x/50
    cl=(lo*lo+M*M)//(2*lo)
    ch=up(hi*hi+M*M,2*hi)
    return F(log_part(cl,0),M),F(log_part(ch,1),M)

def H(x,t):
    l,h=logcosh(x)
    lin=x*(1+t*RHO)
    return lin+t*CURV*l,lin+t*CURV*h

def rhs(m,v,t,b,r):
    """Inputs represent lower dyadic endpoints for raw binary64 exact moments."""
    ck(t>0 and v>=0 and b>=0,"moment support")
    def penalty(j,upper):
        vf=F(j,S)
        sq=(1+vf/t)*M*M
        k=math.isqrt(sq.numerator//sq.denominator)
        return b*vf*M/(M+k+(0 if upper else 1))
    return F(m,S)+t*r-penalty(v+1,True),F(m+1,S)+t*r-penalty(v,False)

def status(x,t,bounds):
    lo,hi=bounds
    ck(lo<=hi,"rhs")
    left,right=H(F(x),t)
    err=max(abs(left-hi),abs(right-lo))/(1+t*(RHO-CURV))
    midlo=(F(math.nextafter(x,-math.inf))+F(x))/2
    midhi=(F(math.nextafter(x,math.inf))+F(x))/2
    r=H(midlo,t)
    s=H(midhi,t)
    nearest=(r[1]<lo and hi<s[0])
    excluded=(r[0]>hi or lo>s[1])
    ck(not(nearest and excluded),'rounding cells')
    return err,err/F(math.ulp(x)),('nearest' if nearest else 'outside' if excluded else 'unresolved')

def closer(a,b,t,bounds):
    if a==b:return "tie"
    low,high=H((F(a)+F(b))/2,t)
    if high<bounds[0]:return "v2" if b>a else "v1"
    if low>bounds[1]:return "v2" if b<a else "v1"
    return "unresolved"

def moment(m):
    raw=unpack(m['packed'])
    ck(len(raw)==128*96,"row width")
    records=[]
    diff=[]
    metric={name:[]for name in ['legacy','v2','brent']}
    for i in range(128):
        j=i*96
        mean,var=[int.from_bytes(raw[k:k+16],'big',signed=True)for k in (j,j+16)]
        t,b,r,a,x,y,p,eps=struct.unpack_from('>8d',raw,j+32)
        ck(t==m['steps'][i%3] and all(math.isfinite(k)for k in (t,b,r,a,x,y,p,eps)),"inputs")
        ck(p>=0 and eps>=0,"positive diagnostics")
        t=F(t)
        interval=rhs(mean,var,t,F(b),F(r))
        for key,u in [('legacy',a),('v2',x),('brent',y)]:
            metric[key].append(status(u,t,interval))
        records.append(closer(a,x,t,interval))
        diff.append([abs(a-x),abs(y-x),p,eps])
    maxima=dict(zip(('legacy_difference','brent_difference','perturbed_difference','v2_residual'),map(max,zip(*diff))))
    ck(maxima==m['maxima'] and m['limit']==[1e-12,1e-12] and max(maxima.values())<1e-12,'reported limits')
    def stats(values):
        return dict(max_bound_absolute=rise(max(t[0] for t in values)),
                    max_bound_in_result_ulps=rise(max(t[1]for t in values)),
                    **{k:sum(t[2]==k for t in values)for k in ['nearest','outside','unresolved']})
    edges=[]
    ck([a for a,_,_ in m['boundary']]==[1.5e308,-1.5e308,sys.float_info.max,-sys.float_info.max,0.],"boundary set")
    for a,x,eps in m['boundary']:
        if a==0:
            ck(x==0==eps,"zero RHS")
            continue
        ck(math.isfinite(x) and math.isfinite(eps) and eps>=0,"finite")
        error,ulps,kind=status(x,F(1,2),(F(a),F(a)))
        edges.append(dict(mean=a,value=x,rounding=kind,root_error_at_most_ulps=rise(ulps),
                          relative_to_recorded_value_at_most=rise(error/abs(F(x)))))
    return dict(unit=m['unit'],rows=len(records),maxima=maxima,v1_nonfinite=m['v1_nonfinite'],
                edge_nonzero=edges,zero_exact=True,
                closer_to_exact_event_root={k:records.count(k)for k in ['v1','v2','tie','unresolved']},
                event_equation={name:stats(v)for name,v in metric.items()},training=m['training'])

def actor(a):
    x=values(a['values'],296)
    n,m=x[:148],x[148:]
    trig=a['trigger']
    target=a['target']
    ck(trig==.005 and target==1e-5 and len(a['records'])==4,'gap gates')
    triggering=[u>trig for u in n]
    ck(min(x)>=0 and all(math.isfinite(v) for v in x),'gap domain')
    counts=[sum(triggering[k*37:k*37+36]) for k in range(4)]
    primary=[k==0 for k in counts]
    for k,(record,passed,opt,flag,fail,held,known)in enumerate(a['records']):
        mask=sum(1<<i for i in range(37) if triggering[37*k+i])
        good=sum(1<<i for i in range(37) if triggering[37*k+i] and m[37*k+i]<=target)
        ck(mask==record and passed==good and flag==primary[k] and counts[k]==held
           and int(triggering[37*k+36])==known and (mask^good)%(1<<36)==0==fail,'stored verdict')
    def totals(ix):
        picked=[i for i in ix if triggering[i]]
        success=sum(m[j]<=target for j in picked)
        optim=sum((a['records'][j//37][2]>>(j%37))&1 for j in picked)
        return [len(ix),len(picked),success,len(picked)-success,len(picked)-optim]
    both=range(148)
    computed=[totals([j for j in both if j%37!=36]),totals(both[36::37]),totals(both)]
    ck(computed==a["totals"] and bool(sum(triggering)) and a['summary_pass']==(computed[-1][3]==0),'groups')
    ck(a["raw_pass"]==all(primary) and all(m[i]==n[i] for i in both if not triggering[i]),'untriggered')
    repeats=[sum(triggering[i::37]) for i in range(36)]
    eligible=[j for j in both if triggering[j]]
    unchanged=[j for j in both if not triggering[j]]
    return dict(tests=a['unit'],new_evaluations=a['executions'],totals=computed,heldout_by_seed=counts,
                repeated_heldout_contexts_by_trigger_count=[repeats.count(i) for i in range(5)],
                overall_post_at_target=sum(v<=target for v in m),overall_post_above_target=sum(v>target for v in m),
                unchanged_within_trigger=len(unchanged),unchanged_minimum=min(n[j]for j in unchanged),
                stable_trigger_interval=[max(n[j] for j in unchanged),min(n[j]for j in eligible)],
                max_refined_triggered=max(m[j]for j in eligible),
                largest_remaining_ratio=rise(max(F(m[j])/F(n[j])for j in eligible)),
                maximum_original=max(n),seeds_pass_raw=sum(primary),combined=a['summary_pass'])

def ci(c):
    ck(c['scope']=='renewal_risk_only' and not c['ci_execution'] and c['groups']==[26,27,39],'local flags')
    ck(len(set(c['before_after_registry']))==len(set(c['identities']))==1,'consistent identifiers')
    ck(c['previous_set']==c['masks']['research/'] and c['previous_set']^c['masks']['stochastic_renewal_']==(1<<39)-1,'coverage delta')
    ck(c['required_paths_v3'][0]==c["previous_set"] and c['required_paths_v4'][0]==(1<<39)-1,'materialization')
    a,b=[values(v,1550) for v in c['errors']]
    t=values(c['tolerances'],1550)
    ck(all(0<=max(u,v)<=w and min(u,v)>=0 for u,v,w in zip(a,b,t)),'error thresholds')
    counts={k:[bin(x).count('1')for x in c[k]]for k in ('source_paths_v3','source_paths_v4','required_paths_v3','required_paths_v4','extra_hits')}
    return dict(tests=c['tests'],coverage_checkout_then_push=counts,selection=c['scope'],
                registered=len(t),changed_errors_vs_p436=sum(u!=v for u,v in zip(a,b)),
                zero_limits=t.count(0),maximum_ratio=max(x/y for x,y in zip(b,t)if y),
                same_as_previous_local=sha256(unpack(c['errors'][1])).hexdigest()==c['old_local_errors_sha'],
                extra_triggered_inputs=bin(c['required_paths_v4'][1]).count('1'))

def main():
    raw=(PATH/'inputs445.json').read_bytes()
    ck(sha256(raw).hexdigest()=="a7bb4530663c05d8b8a4bce36bed1b8eab345403e1929b299864e50a9929ed79",'projection')
    z=json.loads(raw)
    return dict(head=z['head'],indexed_objects=z['touched_indexed_objects'],total_delta=z['index_entries'],
                manifest_rows=z['manifest_rows'],ci=ci(z['ci']),actor=actor(z['actor']),moment=moment(z['moment']))

if __name__=='__main__':print(json.dumps(main(),allow_nan=False,sort_keys=True,indent=2))
