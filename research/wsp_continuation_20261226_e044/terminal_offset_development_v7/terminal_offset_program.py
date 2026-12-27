"""Unexecuted structural diagnostic: original Belief, common terminal offset.

No fitted parameter or checkpoint edit. Physical charges and original Actor
scores must be bound by a future evaluator; eta is an independently frozen
rational constant. Final actual PMF/J is not certified by this decoder.
"""
from fractions import Fraction as F
import math
import struct

def bits(value):return struct.pack('<d',value)

def utility(reward,eta):
    reward,eta=F(reward),F(eta)
    return reward-5*max(-reward-eta,F(0))

def terms(physical_charges,eta):
    if type(physical_charges) is not float or not math.isfinite(physical_charges):
        raise ValueError('charges must be the finite physical-state Python float')
    if not isinstance(eta,F):raise ValueError('eta must be a frozen exact rational')
    c=F(physical_charges)
    low=utility(-1-c,eta);stop=utility(-c,eta);high=utility(1-c,eta)
    scale=(high-low)/2
    offset=((high+low)/2-stop)/scale
    if not (1<=scale<=6 and -F(5,7)<=offset<=0):raise AssertionError('terminal algebra')
    return scale,offset

def apply(original_prediction,physical_charges,eta,enabled=True):
    """Exact Fraction composition then one RN-to-F64 per terminal.

    This is not RN(RN(original_terminal)+RN(offset)). Original prediction
    binding is an external mandatory contract, not inferred from these inputs.
    """
    source=original_prediction['q'];p=original_prediction['belief']
    if len(source)!=6 or any(type(v) is not float or not math.isfinite(v) for v in source):
        raise ValueError('original scores')
    if type(p) is not float or not math.isfinite(p) or not 0<=p<=1:raise ValueError('original belief')
    z=2*F(p)-1
    if bits(source[0])!=bits(0.) or bits(source[4])!=bits(float(-z)) or bits(source[5])!=bits(float(z)):
        raise ValueError('not the original terminal decoder')
    if not enabled:
        return list(source),{'mode':'program_disabled','checkpoint_edits':0,
                             'all_six_original_score_words_preserved':True}
    scale,offset=terms(physical_charges,eta)
    q=list(source);q[4]=float(offset-z);q[5]=float(offset+z)
    if not all(math.isfinite(v) for v in q):raise FloatingPointError('terminal result')
    if any(bits(q[i])!=bits(source[i]) for i in range(4)):raise AssertionError('protected continuation')
    if offset==0 and any(bits(a)!=bits(b) for a,b in zip(q,source)):raise AssertionError('zero offset identity')
    old_pair=4 if source[4]>=source[5] else 5
    new_pair=4 if q[4]>=q[5] else 5
    if old_pair!=new_pair:raise AssertionError('terminal pair first-argmax order')
    return q,{'mode':'original_Belief_common_terminal_offset','checkpoint_edits':0,
              'new_fitted_parameters':0,'eta':str(eta),'physical_charges':str(F(physical_charges)),
              'scale':str(scale),'offset':str(offset),'original_belief_word':bits(p).hex(),
              'original_belief_function_changed':False,'continuation_words_preserved':True,
              'terminal_pair_first_argmax_preserved':True,
              'arithmetic':'exact rational utility and original F64 probability; one RN-to-F64 per terminal',
              'risk_semantics':'proxy utilities under original Actor belief, not true-law posterior',
              'path_call_monotonicity_claimed':False,'J_improvement_claimed':False}

def choose(q,mask):
    if len(q)!=6 or len(mask)!=6 or not any(mask):raise ValueError('mask')
    legal=[i for i in range(6) if mask[i]]
    return max(legal,key=lambda i:(q[i],-i))
