"""Exact-rational research reference for per-context logit trust gates.

No tensors, model calls, optimizer, weight edits or observed holdout inputs.
Probability arguments are declared exact rational masses, not silently rounded
softmax probabilities. Real-valued deployment needs a separate numeric contract.
"""
from fractions import Fraction as F
from math import isqrt

SCHEMA='hepta.per-context-logit-trust.reference.v1'


def need(ok,why):
    if not ok:raise ValueError(why)


def rational(value):
    need(type(value) in (int,str,F),'DECLARED_EXACT_RATIONAL_REQUIRED')
    return F(value)


def vectors(probabilities,shifts):
    p=tuple(map(rational,probabilities));d=tuple(map(rational,shifts))
    need(p and len(p)==len(d),'MATCHING_NONEMPTY_VECTOR_SHAPES')
    need(all(x>=0 for x in p) and sum(p)==1,'EXACT_PROBABILITY_SIMPLEX')
    return p,d


def aggregate_partition(probabilities,groups):
    p=tuple(map(rational,probabilities))
    need(p and all(x>=0 for x in p) and sum(p)==1,'EXACT_PROBABILITY_SIMPLEX')
    groups=tuple(tuple(g) for g in groups)
    need(groups and all(type(i) is int and 0<=i<len(p) for g in groups for i in g),'TOKEN_INDEX')
    flat=[i for g in groups for i in g]
    need(sorted(flat)==list(range(len(p))),'DISJOINT_COMPLETE_VOCABULARY_PARTITION_REQUIRED')
    return tuple(sum((p[i] for i in g),F(0)) for g in groups)


def expand_partition(groups,group_shifts,n_tokens):
    need(type(n_tokens) is int and n_tokens>0,'TOKEN_COUNT')
    groups=tuple(tuple(g) for g in groups);d=tuple(map(rational,group_shifts))
    need(len(groups)==len(d),'GROUP_SHAPE')
    aggregate_partition([F(1,n_tokens)]*n_tokens,groups)
    result=[F(0)]*n_tokens
    for g,value in zip(groups,d):
        for i in g:result[i]=value
    return tuple(result)


def exp_nonpositive_interval(x,bits=80):
    """Exact rational enclosure of exp(x), x<=0, using a positive Taylor tail."""
    x=rational(x);need(x<=0 and type(bits) is int and bits>=8,'EXP_INTERVAL_DOMAIN')
    t=-x
    if t==0:return F(1),F(1)
    # e>2, hence exp(-t) <= 2^(-(bits+4)) for t >= bits+4.
    if t>=bits+4:return F(0),F(1,1<<(bits+4))
    target=F(1,1<<bits);s=term=F(1);n=0
    while True:
        if F(n+2)>t:
            following=term*t/(n+1)
            tail=following/(1-t/F(n+2))
            lower,upper=1/(s+tail),1/s
            if upper-lower<=target:return lower,upper
        n+=1;term=term*t/n;s+=term


def _log_unit_interval(x,bits):
    """For 1<=x<=2: log(x)=2 sum t^(2j+1)/(2j+1), 0<=t<=1/3."""
    need(F(1)<=x<=2,'LOG_UNIT_DOMAIN')
    if x==1:return F(0),F(0)
    t=(x-1)/(x+1);t2=t*t;power=t;partial=F(0);j=0;target=F(1,1<<bits)
    while True:
        partial+=2*power/(2*j+1)
        next_power=power*t2
        tail=2*next_power/((2*j+3)*(1-t2))
        if tail<=target:return partial,partial+tail
        power=next_power;j+=1


def log_rational_interval(x,bits=80):
    """Exact enclosure of log(positive rational), including binary reduction."""
    x=rational(x);need(x>0 and type(bits) is int and bits>=8,'LOG_INTERVAL_DOMAIN')
    k=x.numerator.bit_length()-x.denominator.bit_length()
    reduced=x/F(1<<k) if k>=0 else x*(1<<(-k))
    while reduced<1:reduced*=2;k-=1
    while reduced>=2:reduced/=2;k+=1
    extra=abs(k).bit_length()+2
    a,b=_log_unit_interval(reduced,bits+extra)
    if k==0:return a,b
    c,d=_log_unit_interval(F(2),bits+extra)
    return (a+k*c,b+k*d) if k>0 else (a+k*d,b+k*c)


def kl_interval(probabilities,shifts,eta=F(1),bits=80):
    """Certified real KL(p||p_eta) interval for declared rational p,delta,eta."""
    p,d=vectors(probabilities,shifts);eta=rational(eta);need(0<=eta<=1,'ETA_DOMAIN')
    active=[i for i,x in enumerate(p) if x]
    gauge=max(d[i] for i in active)
    shifted=tuple(x-gauge for x in d)
    if eta==0 or all(shifted[i]==0 for i in active):return F(0),F(0)
    zl=zu=F(0)
    for i in active:
        lower,upper=exp_nonpositive_interval(eta*shifted[i],bits)
        zl+=p[i]*lower;zu+=p[i]*upper
    need(0<zl<=zu<=1,'NORMALIZER_INTERVAL')
    ll,_=log_rational_interval(zl,bits)
    _,lu=log_rational_interval(zu,bits)
    mean=sum((p[i]*shifted[i] for i in active),F(0))
    lower,upper=ll-eta*mean,lu-eta*mean
    need(lower<=upper and upper>=0,'KL_ENCLOSURE')
    return max(F(0),lower),upper


def range_gate(shifts,kl_budget,bits=20):
    """Largest dyadic eta no greater than the distribution-free range cap."""
    d=tuple(map(rational,shifts));budget=rational(kl_budget)
    need(d and budget>=0 and type(bits) is int and bits>=0,'RANGE_GATE_DOMAIN')
    span=max(d)-min(d)
    if span==0 or span*span<=8*budget:eta=F(1)
    else:
        q=8*budget*(1<<(2*bits))/(span*span)
        eta=F(isqrt(q.numerator//q.denominator),1<<bits)
    bound=eta*eta*span*span/8
    need(0<=eta<=1 and bound<=budget,'EXACT_RANGE_CERTIFICATE')
    return {'eta':eta,'input_range':span,'applied_range':eta*span,
            'KL_upper_bound':bound,'budget':budget,'dyadic_bits':bits,
            'uses_parent_probabilities':False,'sufficient_not_necessary':True}


def radial_kl_gate(probabilities,shifts,kl_budget,steps=20,precision_bits=(80,160,320)):
    """Safe rational lower approximation to the maximal feasible radial eta.

    Only certified-safe midpoints advance lower; only certified-unsafe points
    reduce upper. An unresolved interval stops with an explicit wider bracket.
    This is scalar constraint arithmetic, not a training optimizer or BP.
    """
    p,d=vectors(probabilities,shifts);budget=rational(kl_budget)
    need(budget>=0 and type(steps) is int and 0<=steps<=64,'RADIAL_GATE_DOMAIN')
    need(precision_bits and all(type(b) is int and b>=8 for b in precision_bits),'PRECISION_POLICY')
    active=[d[i] for i,x in enumerate(p) if x]
    if max(active)==min(active):
        return {'eta':F(1),'root_bracket':(F(1),F(1)),'KL_certificate':(F(0),F(0)),
                'status':'gauge_only_on_support','queries':0,'all_feasible':True}
    if budget==0:
        return {'eta':F(0),'root_bracket':(F(0),F(0)),'KL_certificate':(F(0),F(0)),
                'status':'zero_budget_nonconstant_shift','queries':0,'all_feasible':False}
    queries=0
    def decide(eta):
        nonlocal queries
        for bits in precision_bits:
            interval=kl_interval(p,d,eta,bits);queries+=1
            if interval[1]<=budget:return 'safe',interval
            if interval[0]>budget:return 'unsafe',interval
        return 'unresolved',interval
    state,interval=decide(F(1))
    if state=='safe':
        return {'eta':F(1),'root_bracket':(F(1),F(1)),'KL_certificate':interval,
                'status':'full_edit_certified','queries':queries,'all_feasible':True}
    lower=F(0);upper=F(1);certificate=(F(0),F(0));status='dyadic_bracket_completed'
    for _ in range(steps):
        middle=(lower+upper)/2;state,interval=decide(middle)
        if state=='safe':lower=middle;certificate=interval
        elif state=='unsafe':upper=middle
        else:status='interval_precision_unresolved_return_safe_lower';break
    need(certificate[1]<=budget and 0<=lower<=upper<=1,'CERTIFIED_SAFE_RADIAL_LOWER')
    return {'eta':lower,'root_bracket':(lower,upper),'KL_certificate':certificate,
            'status':status,'queries':queries,'all_feasible':False}


def ordered_argmax(logits):
    values=tuple(map(rational,logits));need(values,'NONEMPTY_LOGITS')
    return max(range(len(values)),key=lambda i:(values[i],-i))


def argmax_gate(logits,shifts,eta_cap=F(1),bits=20):
    """Preserve the original lowest-index argmax, including strict tie edges."""
    logits=tuple(map(rational,logits));d=tuple(map(rational,shifts));cap=rational(eta_cap)
    need(logits and len(logits)==len(d) and 0<=cap<=1 and type(bits) is int and bits>=0,'ARGMAX_GATE_DOMAIN')
    winner=ordered_argmax(logits);constraints=[];bound=cap
    for j in range(len(logits)):
        if j==winner:continue
        gain=d[j]-d[winner]
        if gain<=0:continue
        margin=logits[winner]-logits[j];limit=margin/gain
        constraints.append({'competitor':j,'margin':margin,'relative_shift':gain,
                            'eta_supremum':limit,'equality_allowed':j>winner})
        bound=min(bound,limit)
    scale=1<<bits;scaled=bound*scale
    eta=F(scaled.numerator//scaled.denominator,scale)
    if any(not row['equality_allowed'] and eta==row['eta_supremum'] for row in constraints):eta-=F(1,scale)
    need(0<=eta<=cap and ordered_argmax([z+eta*x for z,x in zip(logits,d)])==winner,'EXACT_ORDERED_ARGMAX_CERTIFICATE')
    return {'eta':eta,'original_winner':winner,'constraints':constraints,'dyadic_bits':bits,
            'tie_policy':'lowest_ordered_token_index','probability_distribution_unchanged_claim':False}
