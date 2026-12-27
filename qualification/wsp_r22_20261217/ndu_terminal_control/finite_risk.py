"""Exact finite-law algebra for terminal risk constraints; no model calls."""
from fractions import Fraction as F


def distribution(value):
    if not isinstance(value, dict) or not 0<len(value)<=4096:
        raise ValueError('bounded exact distribution required')
    if any(type(x) is not F or type(p) is not F or p<=0 for x,p in value.items()):
        raise ValueError('positive rational atoms required')
    if sum(value.values(),F()) != 1:
        raise ValueError('normalized law required')
    return value


def lower_cvar(law, alpha=F(1,20)):
    distribution(law)
    if type(alpha) is not F or not 0<alpha<=1:
        raise ValueError('rational alpha in (0,1] required')
    left,total,tau=alpha,F(),None
    for x,p in sorted(law.items()):
        take=min(left,p);total+=x*take;left-=take
        if left==0:
            tau=x;break
    value=total/alpha
    if value != anchor(law,tau,alpha):
        raise ArithmeticError('finite-law CVaR primal/dual mismatch')
    return value,tau


def anchor(law,tau,alpha=F(1,20)):
    distribution(law)
    if type(tau) is not F or type(alpha) is not F or not 0<alpha<=1:
        raise ValueError('rational threshold/alpha required')
    return tau-sum((max(tau-x,F())*p for x,p in law.items()),F())/alpha


def mix(a,b,weight):
    distribution(a);distribution(b)
    if type(weight) is not F or not 0<=weight<=1:
        raise ValueError('rational mixture probability required')
    out={x:(1-weight)*a.get(x,F())+weight*b.get(x,F()) for x in set(a)|set(b)}
    return distribution({x:p for x,p in out.items() if p})


def loss_probability(law):
    return sum((p for x,p in distribution(law).items() if x<0),F())


def es0(law):
    return sum((-x*p for x,p in distribution(law).items() if x<0),F())


def anchor_delta_coefficients(baseline_root,components,alpha=F(1,20)):
    """Coefficient c_s of switching one fixed-occupancy terminal decision.

    Each component is (occupancy, before_conditional_law, after_conditional_law).
    All data must come from a separately bound unchanged-prefix execution.
    Returns c with sum_s c_s*z_s <= 0 sufficient for CVaR nondecrease.
    It does not verify observability, shared-policy realizability or neural words.
    """
    baseline,tau=lower_cvar(baseline_root,alpha)
    if type(components) is not list or len(components)>4096:
        raise ValueError('bounded component list required')
    coefficients=[]
    for occupancy,before,after in components:
        if type(occupancy) is not F or not 0<=occupancy<=1:
            raise ValueError('original rational occupancy required')
        distribution(before);distribution(after)
        old=sum((max(tau-x,F())*p for x,p in before.items()),F())
        new=sum((max(tau-x,F())*p for x,p in after.items()),F())
        coefficients.append(occupancy*(new-old))
    return {'baseline_cvar':baseline,'threshold':tau,'shortfall_coefficients':coefficients}


def qualify():
    """Constructed exact distributions, not an empirical capability benchmark."""
    laws=[{F(0):F(1)}, {F(-1):F(1,40),F(1):F(39,40)},
          {F(1,4):F(1)}, {F(-2):F(1,20),F(2):F(19,20)},
          {F(-1,2):F(1,2),F(3,2):F(1,2)}]
    checks=0
    def need(ok):
        nonlocal checks
        if not ok:raise AssertionError('risk qualification')
        checks+=1
    for a in laws:
        ca,tau=lower_cvar(a)
        need(anchor(a,tau)==ca)
        for b in laws:
            cb,_=lower_cvar(b)
            for w in (F(0),F(1,20),F(1,2),F(19,20),F(1)):
                m=mix(a,b,w);cm,_=lower_cvar(m)
                need(cm <= (1-w)*ca+w*cb)
                bound=anchor(m,tau)
                need(bound<=cm)
                need(bound==(1-w)*ca+w*anchor(b,tau))
                if bound>=ca:need(cm>=ca)
                need(loss_probability(m)==(1-w)*loss_probability(a)+w*loss_probability(b))
                need(es0(m)==(1-w)*es0(a)+w*es0(b))
                c=anchor_delta_coefficients(a,[(F(1),a,b)])
                need(bound==ca-w*c['shortfall_coefficients'][0]/F(1,20))
    old,new=laws[1],laws[2]
    ca,tau=lower_cvar(old);cb,_=lower_cvar(new)
    need(cb>ca and anchor(new,tau)<ca)
    return {'checks':checks,'passed':True,'constructive_conservatism':{
      'old':[[str(x),str(p)] for x,p in sorted(old.items())],
      'new':[[str(x),str(p)] for x,p in sorted(new.items())],
      'old_cvar':str(ca),'new_cvar':str(cb),'old_threshold':str(tau),
      'new_at_old_threshold':str(anchor(new,tau))},
      'neural_quality_evaluated':False}
