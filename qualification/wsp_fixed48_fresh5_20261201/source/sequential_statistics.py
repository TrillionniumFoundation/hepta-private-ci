"""Four predeclared time-uniform gates on raw FIXED48-minus-KEEP words.

Reuses only the old exact integer power/product/pin helpers. No old eight-test
decision or fixed-n binomial test is called. Descriptive arms are not selected.
"""
from collections import Counter
from fractions import Fraction
import hashlib
import math
import struct
import fixed_statistics as F

DOMAINS=("IID","OOD")
BOUNDS={"IID":Fraction(1263,500),"OOD":Fraction(3051,1000)}
MU=Fraction.from_float(1e-8)
BAD=Fraction.from_float(-0.05)
TAIL=Fraction(1,100)
THRESHOLD=80
FIRST=128
MAXIMUM=1024

def pair(q):return dict(numerator=str(q.numerator),denominator=str(q.denominator))

def mean_numbers(counts,bound,work,budget):
    count=sum(counts.values())
    if not 1<=count<=MAXIMUM:raise ValueError('predeclared maximum1024')
    scale=math.lcm(bound.denominator,MU.denominator,*(v.denominator for v in counts))
    b,m=int(bound*scale),int(MU*scale);den_factor=8*(b+m)
    components=[]
    for rho_den in (1,2,4,8):
        terms=[]
        for value,multiplicity in counts.items():
            if not -bound<=value<=bound or type(multiplicity) is not int or multiplicity<1:
                raise ValueError('bounded exact original observations')
            factor=den_factor+(8//rho_den)*(int(value*scale)-m)
            terms.append(F.power(factor,multiplicity,work,budget))
        components.append(F.product(terms,work,budget))
    numerator=sum(w*v for w,v in zip((4,2,1,1),components))
    denominator=8*F.power(den_factor,count,work,budget)
    return numerator,denominator,components

def tail_numbers(n,bad,work,budget):
    if type(n) is not int or type(bad) is not int or not 1<=n<=MAXIMUM or not 0<=bad<=n:
        raise ValueError('bounded tail counts')
    a,q=TAIL.numerator,TAIL.denominator;den_factor=4*(q-a)
    components=[]
    for rnum in (0,1,2,3):
        components.append(F.product([
            F.power(rnum*(q-a),bad,work,budget),
            F.power(4*q-rnum*a,n-bad,work,budget)],work,budget))
    return sum(w*v for w,v in zip((4,2,1,1),components)),8*F.power(den_factor,n,work,budget),components

def certificate(numbers):
    numerator,denominator,components=numbers
    if max(numerator.bit_length(),denominator.bit_length()+7)>F.MAX_BITS:
        raise OverflowError('bounded exact threshold comparison')
    return numerator>THRESHOLD*denominator,dict(numerator=F.integer_pin(numerator),
        denominator=F.integer_pin(denominator),components=[F.integer_pin(v) for v in components],
        strict_rejection_threshold=THRESHOLD,per_test_alpha=pair(Fraction(1,THRESHOLD)))

def observations(values,domain,work,budget):
    if domain not in DOMAINS or type(values) not in (list,tuple) or not 1<=len(values)<=MAXIMUM:
        raise ValueError('declared finite prefix')
    counts=Counter();raw=bytearray();total=Fraction();bad=0;minimum=None
    for value in values:
        budget()
        if type(value) is not float or not math.isfinite(value):raise ValueError('finite original paired word')
        q=Fraction.from_float(value)
        if not -BOUNDS[domain]<=q<=BOUNDS[domain]:raise ValueError('uniform source bound; no clipping')
        counts[q]+=1;raw.extend(struct.pack('<d',value));total+=q;bad+=q<BAD
        if minimum is None or q<minimum[0]:minimum=(q,struct.pack('<d',value).hex())
    work['paired_words_authenticated']=work.get('paired_words_authenticated',0)+len(values)
    return dict(n=len(values),bad=bad,total=total,counts=counts,raw=bytes(raw),minimum=minimum)

def balanced(values):
    if type(values) is not dict or set(values)!=set(DOMAINS):
        raise ValueError('both predeclared domains required')
    n=len(values['IID'])
    if len(values['OOD'])!=n or not FIRST<=n<=MAXIMUM or n%32:
        raise ValueError('complete balanced128 minimum then32+32 cycle boundary')
    return n

def continuation(values,work=None,budget=lambda:None):
    work={} if work is None else work;n=balanced(values)
    obs={d:observations(values[d],d,work,budget) for d in DOMAINS}
    bad={d:obs[d]['bad'] for d in DOMAINS}
    return dict(schema='hepta-fixed48-fresh5-cycle-decision-v1',per_domain_n=n,
        first_balanced_stage_complete=True,bad_tail_count=bad,
        empirical_qualification_failed=any(bad.values()),
        allow_next_complete_cycle=n<MAXIMUM and not any(bad.values()),
        maximum_reached=n==MAXIMUM,threshold=pair(BAD),
        meaning='An empirical study criterion, not proof that population tail exceeds1%.',
        source_and_operational_admission_required=True)

def evaluate(values,work=None,budget=lambda:None,*,progress=None):
    work={} if work is None else work
    progress={} if progress is None else progress
    results={};progress.update(stage='CONTINUATION',results=results)
    decision=continuation(values,work,budget);progress['decision']=decision
    for domain in DOMAINS:
        progress.update(stage='OBSERVATIONS',current_domain=domain)
        obs=observations(values[domain],domain,work,budget)
        results[domain]=dict(n=obs['n'],mean_exact=pair(obs['total']/obs['n']),
            mean_display=float(obs['total']/obs['n']),
            paired_words_sha256=hashlib.sha256(obs['raw']).hexdigest(),
            worst_difference_f64_le_hex=obs['minimum'][1],bad_tail_count=obs['bad'],
            positive=sum(k>0 and v or 0 for k,v in obs['counts'].items()),
            negative=sum(k<0 and v or 0 for k,v in obs['counts'].items()),
            zero=obs['counts'][Fraction()],uniform_bound=pair(BOUNDS[domain]))
        progress['stage']='MEAN_CERTIFICATE'
        mean_ok,mean=certificate(mean_numbers(obs['counts'],BOUNDS[domain],work,budget))
        results[domain].update(mean_gate=mean_ok,mean_certificate=mean)
        progress['stage']='TAIL_CERTIFICATE'
        tail_ok,tail=certificate(tail_numbers(obs['n'],obs['bad'],work,budget))
        results[domain].update(tail_gate=tail_ok,tail_certificate=tail)
    arithmetic=all(x['mean_gate'] and x['tail_gate'] for x in results.values())
    empirical=not decision['empirical_qualification_failed']
    positive=decision['maximum_reached'] and arithmetic and empirical
    status=('REJECTED_EMPIRICAL_TAIL_QUALIFICATION' if not empirical else
            'CONFIRMED_UNDER_DECLARED_SAMPLING_ASSUMPTIONS' if positive else
            'NOT_CONFIRMED_AT_MAXIMUM' if decision['maximum_reached'] else
            'FIRST_STAGE_OR_INTERIM_DESCRIPTION_ONLY')
    progress['stage']='FINAL_BUDGET'
    budget()
    progress['stage']='COMPLETE'
    return dict(schema='hepta-fixed48-fresh5-four-time-uniform-gates-v1',status=status,
        decision=decision,results=results,all_four_statistical_gates=arithmetic,
        empirical_qualification_pass=empirical,positive_confirmation=positive,
        primary_contrast='FIXED48-KEEP',primary_tests=4,
        mean_null_conditional_upper=pair(MU),tail_null_conditional_lower=pair(TAIL),
        bad_event_strict_threshold=pair(BAD),per_test_alpha='1/80',family_error_bound='1/20',
        mean_rhos=['1','1/2','1/4','1/8'],tail_alternative_ratios=['0','1/4','1/2','3/4'],
        mixture_weights=['1/2','1/4','1/8','1/8'],
        time_uniform=True,error_bound_unconditional=True,
        conditional_on_collision_free_error_claim=False,
        no_positive_early_stop=True,sampling_independence_assumed_not_certified=True,
        original8192_study_unchanged=True,old_gd_descriptive_only=True,
        B0_outside_R0=True,production_adoption=False,work=dict(work))
