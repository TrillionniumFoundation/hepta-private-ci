"""Predeclared empirical F32 residual gates; never an exact SVD nullspace claim."""
import math
import struct
from fractions import Fraction

EPS32 = 2.0**-23
PROTECTED_ULP_SCALE = 8.0
CAPTURE_COMPATIBILITY_ULP_SCALE = 32.0


def values(raw,count):
    if len(raw)!=count*4:raise ValueError('F32_LENGTH')
    x=struct.unpack('<'+'f'*count,raw)
    if not all(math.isfinite(v) for v in x):raise ValueError('NONFINITE_LOGIT')
    return x


def logit_drift(baseline,candidate,count,scale=PROTECTED_ULP_SCALE):
    b=values(baseline,count);c=values(candidate,count)
    tolerance=[scale*EPS32*max(1.,abs(x)) for x in b]
    changes=[abs(x-y) for x,y in zip(b,c)]
    return {'within_declared_residual':all(d<=t for d,t in zip(changes,tolerance)),
            'exact_F32_word_equality':baseline==candidate,
            'changed_F32_words':sum(baseline[i:i+4]!=candidate[i:i+4] for i in range(0,len(baseline),4)),
            'max_absolute_drift':max(changes,default=0.),
            'max_declared_tolerance':max(tolerance,default=0.),
            'tolerance_policy':'scale * 2^-23 * max(1, abs(baseline_F32_logit)); empirical gate, not proven machine-roundoff bound',
            'scale':scale}


def price_argmax_stability(baseline,candidate):
    b=values(baseline,7);c=values(candidate,7)
    winner=max(range(7),key=lambda k:b[k]);new=max(range(7),key=lambda k:c[k])
    bf=tuple(Fraction.from_float(x) for x in b);cf=tuple(Fraction.from_float(x) for x in c)
    eps=max(abs(x-y) for x,y in zip(bf,cf))
    margin=min(bf[winner]-bf[k] for k in range(7) if k!=winner)
    return {'argmax_equal':winner==new,'baseline_winner_margin':float(margin),
            'actual_point_drift_margin_bound':float(2*eps),
            'finite_point_stability_certified':baseline==candidate or margin>2*eps,
            'comparison_uses_exact_Fraction':True,
            'scope':'Exact arithmetic on represented F32 output values; no claim about other weights or future rows.'}


def protected_row_guard(noop_price,candidate_price,noop_act,candidate_act,noop_decision,candidate_decision):
    p=logit_drift(noop_price,candidate_price,7)
    a=logit_drift(noop_act,candidate_act,2)
    stable=price_argmax_stability(noop_price,candidate_price)
    same=noop_decision['recommendations']==candidate_decision['recommendations']
    return {'price':p,'ACT':a,'price_decision':stable,
            'original_v2_research_recommendation_equal':same,
            'same_noop_PRICE_answer':stable['argmax_equal'],
            'fixed_answer_label_transfer_condition_met':stable['argmax_equal'] and stable['finite_point_stability_certified'],
            'edited_answer_correctness_or_trading_cost_computed':False,
            'historical_parent_correctness_labels_used':False,
            'protected_pass':p['within_declared_residual'] and a['within_declared_residual']
                and stable['argmax_equal'] and stable['finite_point_stability_certified'] and same,
            'not_bitwise_protection_unless_both_word_flags_true':True}
