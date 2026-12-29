"""Offline count checks and rational intervals for seven saved scalar outputs."""
from collections import Counter
from decimal import Decimal
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path

S=1<<480

def ck(ok,why):
    if not ok:
        raise ValueError(why)

def up(n,d):
    return -(-n//d)

def times(term, ratio):
    """A nonnegative interval in S-units multiplied by a rational."""
    n,d=ratio.numerator,ratio.denominator
    return term[0]*n//d,up(term[1]*n,d)

def cosh(x):
    ck(0<=x<=20,'small input range')
    square=x*x
    low=high=S
    term=(S,S)
    for k in range(1,137):
        term=times(term,square/((2*k)*(2*k-1)))
        low+=term[0]
        high+=term[1]
    r=square/(273*274)
    high+=times(term,r/(1-r))[1]
    return low,high

def log_base(z):
    ck(1<=z<=2,'reduced logarithm')
    s=(z-1)/(z+1)
    term=times((S,S),s)
    square=s*s
    low=high=0
    for k in range(1,326,2):
        low+=term[0]//k
        high+=up(term[1],k)
        term=times(term,square)
    high+=times(term,1/(327*(1-square)))[1]
    return 2*low,2*high

LN2=log_base(F(2))

def log_point(q,idx):
    shift=q.bit_length()-S.bit_length()
    ck(shift>=0,'cosh >= 1')
    return F(log_base(F(q,S<<shift))[idx]+shift*LN2[idx],S)

def logcosh(x):
    a=abs(x)
    if a>20:
        return a-1,a
    lo,hi=cosh(a)
    return log_point(lo,0),log_point(hi,1)

def equation(xs):
    m,v,r,t,rho,c,beta=map(F,xs)
    ck(t>0 and rho>=c>=0 and beta>=0 and v>=0,'scope')
    A,B=1+t*rho,t*c
    n=1+v/t
    k=math.isqrt(n.numerator*S*S//n.denominator)
    ck(k*k<=n*S*S<(k+1)**2,'sqrt bounds')
    # Original, unrationalized RHS. Monotone in the nonnegative square root.
    lo=m+t*r-beta*t*F(k+1-S,S)
    hi=m+t*r-beta*t*F(k-S,S)
    def residual(x):
        a,b=logcosh(x) if B else (0,0)
        return A*x+B*a-hi,A*x+B*b-lo
    return residual

def decimal_cell(s):
    """Half a unit in the final printed decimal place, each way."""
    dec=Decimal(s)
    h=F(10)**dec.as_tuple().exponent/2
    return F(dec)-h,F(dec)+h

def floating_cell(x):
    return tuple((F(x)+F(math.nextafter(x,t)))/2 for t in [-math.inf,math.inf])

def dist(x,l,h):
    ck(x<l or x>h,'nonzero error')
    return sorted([abs(x-l),abs(x-h)])

def between(l,h,bounds):
    return bounds[0]<l<=h<bounds[1]

def shown(q):
    return format(float(q),'.12g')

def audit_scalar(cases,prior):
    summary=[]
    for xs,y,root,digits,reported,archived in cases:
        fn=equation(xs)
        l,h=decimal_cell(root)
        ck(fn(l)[1]<0<fn(h)[0],'root enclosure')
        m,n=floating_cell(y)
        ck(between(l,h,(m,n)),'nearest float')
        ulp=F(math.ulp(y))
        u,v=dist(F(y),l,h)
        ck(between(u/ulp,v/ulp,decimal_cell(digits)),'ULP error')
        ra,rb=fn(F(y))
        ck(ra*rb>0,'residual sign')
        low,high=sorted((abs(ra),abs(rb)))
        ck(between(low,high,(F(math.nextafter(reported,0)),F(reported))),'residual ceiling')
        row={'mean':xs[0],'output':y,'error_ulp_display':shown(v/ulp),
             'nearest':True,'recorded_residual_upward':True}
        if archived is not None:
            older,previous_root,previous_ulps=archived
            ck(between(l,h,decimal_cell(previous_root)),'same prior root')
            p,q=dist(F(older),l,h)
            # Both versions normalized by the ULP at the correctly rounded result.
            # Old printout has 65 significant digits, beyond what an 80-digit
            # root always resolves after cancellation. Require interval overlap.
            a,b=decimal_cell(previous_ulps)
            ck(max(p/ulp,a)<=min(q/ulp,b) and p>v,'same-input improvement')
            ck(not between(l,h,floating_cell(older)),'prior non-nearest')
            row.update(old_output=older,old_error_ulp_display=shown(q/ulp))
        if xs[1]==2**-53:
            var=F(xs[1])
            ck(F(y)==var**2/8 and m==F(y)-var**3/16,'dyadic midpoint')
            z=1+var/2-m
            ck(z*z-1-var==var**4*(F(5,64)-var/64+var**2/256)>0,'strict side')
            ck(F(17,10**18)<(l-m)/ulp<=(h-m)/ulp<F(18,10**18),'tiny positive margin')
            row['distance_from_lower_midpoint_ulp_display']=shown((l-m)/ulp)
        summary.append(row)
    repeated=[(xs[0],y,r) for xs,y,_,_,r,_ in cases if abs(xs[0])==1.5e308]
    ck(repeated==list(map(tuple,prior)) and len(repeated)==2,'earlier extremes')
    ck(len(cases)==len({tuple(c[0]) for c in cases})==7,'distinct saved outputs')
    ck(sum('old_output' in r for r in summary)==2,'two cross-version tests')
    return summary

def counts(d):
    # Row = excluded, family, new_blob_equivalence_class, previous version seen
    # (null means added), snapshot depth, changed since, bytes, lines.
    s=d['scope']
    rows=s['rows']
    out=[r for r in rows if not r[0]]
    exc=[r for r in rows if r[0]]
    snap=[r for r in rows if r[4]]
    deep=[r for r in rows if r[4]==2]
    rust=[r for r in rows if r[1] in ('impl','test')]
    ck(all(not r[0] for r in snap) and all(r[4]==2 for r in rust),'subsets')
    ck([len(snap),len(rust),sum(r[7] for r in rust),sum(r[6] for r in rust)]==s['claim']==[111,32,9765,343851],'Rust totals')
    ck(len(out)==304 and len(exc)==152 and len(deep)==37,'counts')
    ck(s['format']==[0,6660,6660,True,0,False] and s['new_runs']==[0,False],'format only')
    ck(all(r[1]!=r[2] for r in s['typed']) and sum(r[1] is None for r in s['typed'])==2,'typed update')
    ck({r[0] for r in s['drift'].values()}=={i for i,r in enumerate(rows) if r[5]},'drift')
    def tally(g):
        return {'paths':len(g),'unique_blobs':len({r[2] for r in g}),'by_family':dict(Counter(r[1] for r in g)),
                'different_in_later_archives':sum(r[5] for r in g)}
    changed=[r for r in rows if r[3] is not None]
    ck(len(s['pin_blobs'])==2 and s['publication_members']==4,'audit material')
    return {'audit_ref':s['ref'],'delta':tally(rows),'outside':tally(out),'excluded':tally(exc),
            'modified':len(changed),'old_revision_matched_here':sum(r[3] for r in changed),
            'added':len(rows)-len(changed),'snapshot':tally(snap),'outside_not_in_snapshot':len(out)-len(snap),
            'deep_list':tally(deep),'rust':tally(rust),'rust_lines_bytes':s['claim'][2:],
            'snapshot_paths_with_later_differences':sorted(p for p,r in s['drift'].items() if rows[r[0]][4]),
            'format_only_no_rust_execution':True,'typed_sources_same_as_snapshot':sum(r[1]==r[2] for r in s['typed'])}

def audit(d):
    delta=d['delta']
    sizes={k:sum(r['stages']) for k,r in d['deliveries'].items()}
    ck(sizes==dict(MOMENT_RISK_V2=19,ASSESSMENT_SUMMARY_V2=13,CI_INPUT_V2=23,MOMENT_RISK_V3=18),'delivery paths')
    ck(sum(n for k,n in sizes.items() if k.endswith('V2'))==d['prior_union']==55,'old set')
    ci=d['ci']
    delivery=d['deliveries']
    ck(d['extra_packaging_record']==1 and d['prior_union']==1+ci['earlier_review_paths'],'prior coverage difference')
    ck(d['earlier_ci_freeze']==delivery['MOMENT_RISK_V2']['final']!=delivery['CI_INPUT_V2']['base'],'component-level freeze')
    ck(d['citations']==dict(count=14,deep_matches=13,not_listed=['research_joint_portfolio.rs']),'citations')
    candidate=d['p446']
    ck(candidate['local_counts']==[[14,16],[16,16]] and candidate['candidate']!=candidate['test_blob_from_delivery'],'different proposed input test')
    ck(not any(candidate[k] for k in ('hosted_cause_confirmed','hosted_candidate_verified','numeric_executed')),'limited local evidence')
    ck(delivery['CI_INPUT_V2']['final']==ci['later_local_only'][0]==delivery['MOMENT_RISK_V3']['base'],'V3 base')
    ck(delivery['ASSESSMENT_SUMMARY_V2']['final']==delivery['CI_INPUT_V2']['base'],'CI base')
    ck(len(set(ci['workflow_sha256']))==3 and ci['previous_run'][1]!=ci['later_local_only'][0],'separate CI')
    ck(len(delta)==34 and not any(r[3] for r in delta),'no numerical trigger among new files')
    r=d['run']
    ck(r['entry_counts']==[18,16] and r['frozen']==[4,2,19] and r['prior']==[12,128],'frozen')
    ck(r['exit']==[0,False,True,True] and r['reruns']==[False,False] and r['methods']==9 and r['ulp_threshold']==8,'scope')
    ck(d['prior_actor']==[113,4,31,0] and d['encoder']==[13,36,0,0],'historical reviews')
    samples=audit_scalar(d['cases'],d['prior_overlap'])
    return dict(head=d['head'],delta={'paths':len(delta),'unique_blobs':len({r[2] for r in delta}),
        'all_path_bytes':sum(r[1] for r in delta),'categories':dict(Counter(r[0] for r in delta)),
        'matching_numerical_push_paths':sum(r[3] for r in delta)},audit=counts(d),
        delivery_path_counts=sizes,earlier_ci=ci,prior_v2_paths_verified=d['prior_union'],
        audit_links=d['citations'],p446_local_only=candidate,
        old_actor_triggered_passed_total=[sum(d['prior_actor'][:2])]*2+[sum(d['prior_actor'][:3])],
        v3={'unit_methods_archived':r['methods'],'saved_outputs':len(samples),
            'nearest_certified':sum(x['nearest'] for x in samples),'v2_compatibility_cases_reexecuted':0,
            'two_previous_extremes_unchanged':True,'observations':samples})

if __name__=='__main__':
    data=Path(__file__).with_name('inputs452.json').read_bytes()
    ck(sha256(data).hexdigest()=='3b7cb5454ff326feea8c68056f719ef7808030ab601b64bcd7faceab2a44d1c1','input')
    print(json.dumps(audit(json.loads(data)),indent=2,sort_keys=True))
