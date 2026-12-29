"""Standalone exact finite checks and arithmetic on the extracted aggregate scores."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations, product
from pathlib import Path
import json
import math

ROOT=Path(__file__).resolve().parent
PIN='067268c8e3704468c655caeb1b787540c44cdd1e852860d8ac3912383a8dd787'
def need(test,label):
    if not test:raise ValueError(label)
def sign(x):return (x>0)-(x<0)

def sign_sum(a,b,c,k):
    """Sign of sqrt(a)+sqrt(b)-sqrt(c)-k, using nonnegative integral radicands a,b,c and integer k."""
    need(min(a,b,c)>0,'positive smoothed radicands')
    if k<0 and c<=k*k:return 1
    # Both sides are nonnegative. Squaring reduces to d + sqrt(u) +/- sqrt(v).
    d=a+b-c-k*k;u=4*a*b;v=4*k*k*c
    if k<0:
        if d>=0:return 1
        e=d*d-u-v
        return 1 if e<0 else sign(4*u*v-e*e)
    direction=1
    if d<0:
        direction=-1
        d,u,v=-d,v,u
    e=v-u-d*d
    return direction*(1 if e<0 else sign(4*d*d*u-e*e))

def grid(data):
    o=data['observations']
    n=o['grid_denominator']
    need(n==12 and o['value_profiles']==[['0','1/2','1'],['-2','-1','0'],['-10','-3','-1']],'frozen grid')
    # Three-part weak compositions by two separators, including the edges.
    g=[(a,b-a-1,n+1-b) for a,b in combinations(range(n+2),2)]
    need(len(set(g))==len(g)==math.comb(n+2,2)==o['probability_laws'],'compositions')
    pairs=Counter(); worst=Counter(); hit=Counter(); new_hit=Counter(); sharp=Counter()
    zero=total=mean_pass=variance_pass=tighter_pass=0
    ratio_mean=F(0);ratio_var=F(0); distinct=set()
    for profile in o['value_profiles']:
        v=list(map(F,profile)); scale=math.lcm(*(x.denominator for x in v))
        vals=[int(x*scale) for x in v]
        width=max(vals)-min(vals)
        distinct.add(tuple(F(x-min(vals),width) for x in vals))
        need(width%scale==0,'integral D in the three profiles')
        D=width//scale; L=n*scale
        # Pairwise moment in integer units. Divide by n**2 * scale**2 for variance.
        moments={}
        for p in g:
            m=sum(x*y for x,y in zip(p,vals))
            z=sum(p[i]*p[j]*(vals[i]-vals[j])**2 for i,j in combinations(range(3),2))
            moments[p]=(m,z)
        for p,q in product(g,repeat=2):
            k=n-sum(min(x,y) for x,y in zip(p,q))
            a,b=moments[p];c,d=moments[q]
            dm=abs(a-c); dv=abs(b-d)
            need(dm<=width*k,'mean')
            need(dv<=width**2*k*n,'variance')
            improved=width**2*(k*(n-k) if 2*k<=n else n*n//4)
            need(dv<=improved,'TV-specific variance')
            # New one-sided Phi bound with Delta=1, beta=1/D. Reversed pairs cover the other side.
            score=sign_sum(L*L+b,L*L+width**2*k*(n-k),L*L+d,L+D*(a-c-width*k))
            need(score>=0,'sharp smoothed bound')
            sharp[k]+=int(score==0)
            total+=1;mean_pass+=1;variance_pass+=1;tighter_pass+=1
            pairs[k]+=1
            if k==0:
                need(p==q and dm==dv==0,'zero distance')
                zero+=1
            else:
                rm=F(dm,width*k);rv=F(dv,width**2*k*n)
                ratio_mean=max(ratio_mean,rm); ratio_var=max(ratio_var,rv)
                hit[rv]+=1; worst[k]=max(worst[k],F(dv,width**2*n*n))
                new_hit[k]+=int(dv==improved)
    need(str(ratio_mean)==o['largest_mean_bound_ratio'] and str(ratio_var)==o['largest_variance_bound_ratio'],'maxima')
    need(total==o['ordered_law_profile_comparisons'] and zero==o['zero_distance_comparisons'],'counts')
    m=2**54
    boundary=F((m-1)*1,m*m)
    need(F(1,m)==F(o['sharpness_epsilon']) and boundary*m==F(o['sharpness_variance_bound_ratio']),'boundary')
    need(4*boundary>F(1,m) and o['invalid_quarter_constant_rejected'],'quarter')
    expected_checks=mean_pass+variance_pass+zero+2
    runs=data['runs']
    need([r['mode'] for r in runs]==['v1','normal','optimized'] and all(r['rc']==r['stderr']==0 for r in runs),'runs')
    need([r['checks'] for r in runs]==[None,expected_checks,expected_checks],'checks')
    need([r['opt'] for r in runs]==[None,0,1] and [r['debug'] for r in runs]==[None,True,False],'optimization')
    need(all(o[k]==0 for k in ('training_steps','ndu_solver_executions','policy_optimizations')),'training')
    need(data['static_assert_require']=={'1':[5,0],'2':[0,5]},'syntax')
    table=[]
    for k in range(1,n+1):
        h=F(k,n)
        table.append(dict(tv=str(h),ordered=pairs[k],observed_max_var_over_D2=str(worst[k]),
                          conditional_upper=str(h*(1-h) if h<=F(1,2) else F(1,4)),equal_to_upper=new_hit[k],joint_equal=sharp[k]))
    need(sharp[0]==zero and all(sharp[k]>0 for k in range(1,n+1)),'sharp directional witnesses')
    return dict(joint_bound_checked=total,joint_equal_nonzero=sum(sharp.values())-zero,laws=len(g),profiles=len(o['value_profiles']),normalized_profiles=len(distinct),
       ordered_including_zero=total,zero=zero,nonzero_ordered=total-zero,nonzero_unordered=(total-zero)//2,
       nonzero_unordered_after_profile_normalization=len(distinct)*math.comb(len(g),2),
       largest_mean_ratio=str(ratio_mean),largest_variance_ratio=str(ratio_var),max_variance_ratio_count=hit[ratio_var],
       boundary_variance_ratio=str(m*boundary),expected_checks_per_v2=expected_checks,
       recorded_v2_modes=len(runs)-1,additional_tv_specific_passes=tighter_pass,by_nonzero_tv=table)

def comparison(h):
    seeds=h['seeds']
    old={(s,arm):fields for s,arm,*fields in h['prefix']}
    now={(s,arm):fields for s,arm,*fields in h['whole']}
    arms=['duration_spectrum','hybrid_fast_slow','fast_baseline','gru29']
    modes=['fast.A','gru29.A']+[f'{model}.{mode}' for model in ('default','gru32') for mode in 'ABC']
    need(seeds==[2963,2965,2967] and set(old)==set(product(seeds,arms)) and len(h['prefix'])==12,'older keys')
    need(set(now)==set(product(seeds,modes)) and len(h['whole'])==24,'later keys')
    need(h['distinct_streams']==len(seeds) and h['per_training']==204800 and h['new_blind']==0,'streams')
    need((h['target_bytes'],h['chunks'],h['windows'])==(173278,682,128),'denominators')
    need(all(u==(400 if m.endswith('.C') else 100) for (s,m),(v,u) in now.items()),'updates')
    def means(xs):return round(sum((F(str(x)) for x in xs),F())/len(xs)*10**12)/10**12
    def summary(vals):return dict(mean=means(vals),beat_bigram=sum(v<h['bigram'] for v in vals))
    prev={};later={}
    for a in arms:
        group=[old[s,a] for s in seeds]
        prev[a]=summary([v[0] for v in group])
        for i,k in [(1,'wrong128'),(2,'absent128'),(3,'wrong256'),(4,'absent256')]:
            vals=[v[i] for v in group]
            prev[a][k]=dict(mean=means(vals),positive=sum(x>0 for x in vals),negative=sum(x<0 for x in vals))
    for m in modes:later[m]=summary([now[s,m][0] for s in seeds])
    gates=[]
    for s in seeds:
        hy=old[s,'hybrid_fast_slow']
        gates.append(hy[1]>0 and hy[3]>0 and hy[0]-old[s,'fast_baseline'][0]<=.01)
    departures=[abs(old[s,a][0]-now[s,m][0]) for s in seeds for a,m in [('fast_baseline','fast.A'),('gru29','gru29.A')]]
    return dict(earlier=prev,later=later,older_hybrid_gate_pass=sum(gates),seeds_per_arm=len(seeds),
       paired_earlier_later=len(departures),paired_exact=departures.count(0),paired_max_abs=round(max(departures),14),
       targets_per_arm=h['per_training'],whole_targets=h['target_bytes'],bigram=h['bigram'],new_blind=h['new_blind'],
       all_arms_earlier_wins=sum(d['beat_bigram'] for d in prev.values()),
       strict_C_over_B={a:sum(now[s,a+'.C'][0]<now[s,a+'.B'][0] for s in seeds) for a in ('default','gru32')})

def example():
    # Both contexts have p=(0,0,1). Both actions are available under either forecast.
    old=((3,3,6),)*2; new=((1,1,10),(7,1,4)); fixed=F(5,12)
    profile=(0,F(1,2),1)
    def evaluate(bank):
        need(all(sum(v)==12 and min(v)>0 for v in bank),'law')
        truth=[F(v[2],12) for v in bank]
        expected=[sum(x*y for x,y in zip(row,profile))/12 for row in bank]
        need(all(v!=fixed for v in expected),'no ties')
        regret=sum((1-fixed if v<fixed else 0 for v in expected),F())/len(truth)
        return math.prod(truth),max(1-v for v in truth),regret
    before=evaluate(old);after=evaluate(new)
    need(all(b>a for a,b in zip(before,after)),'average score and worst state separate')
    return dict(product_likelihood_ratio=str(after[0]/before[0]),worst_tv=[str(x[1]) for x in (before,after)],
                regret=[str(x[2]) for x in (before,after)],empirical=False)

def verify():
    b=(ROOT/'projection490.json').read_bytes()
    need(sha256(b).hexdigest()==PIN,'projection')
    x=json.loads(b)
    need(len(x['bridge']['files'])==19,'sources')
    return dict(projection=PIN,commit=x['bridge']['commit'],upstream_training_steps=0,
                grid=grid(x['bridge']),comparison=comparison(x['history']),illustration=example())

if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True,indent=2))
