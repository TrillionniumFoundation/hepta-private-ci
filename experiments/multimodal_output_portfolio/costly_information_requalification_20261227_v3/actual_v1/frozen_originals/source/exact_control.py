"""New V3 author implementation of the fixed ten-case mathematics.

Not a byte reconstruction of lost V1/V2. Only the published proof vendors
are inherited verbatim. No model, target, native worker, cloud or LP calls.
"""
from fractions import Fraction as F
from functools import lru_cache
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'vendor'))
import proof_math as pm
from robust_kl import log_interval as original_log
from modal_error_contract import whole_box

ETA=F(4);P=F(1,2000)
EMIT=F(1297036692682703,288230376151711744)
QUERY=F(1297036692682703,144115188075855872)
RHO=F(3,32);KAPPA=F(1,32);AMPLITUDE=F(3,16)
BOX=(F(-7,20),F(1));WIDTH=F(1,1<<160);BISECTIONS=192
MASKS=(0,1,8,9)
LOSSES={0:(F(1),F(1)),1:(F(1,4),F(1)),8:(F(1),F(1,4)),9:(F(3,8),F(3,8))}
COUNTS={'entropic_states':0,'c0_states':0,'c0_calls':0,'root_certificates':0}
ROOT_CERTIFICATES=[]
exp_interval=lru_cache(maxsize=600)(pm.exp_interval)


def log_interval(x):
    x=pm.guarded(x)
    if x<=0 or max(abs(x.numerator).bit_length(),x.denominator.bit_length())>224:
        raise ValueError('Fixed log input bound, with unchanged64 terms/192 bits')
    return original_log(x)


def validate(prior,accuracy,depth,budget):
    if type(prior) is not F or type(accuracy) is not F or not 0<=prior<=1 or not 0<accuracy<1:
        raise ValueError('Exact valid prior and signal accuracy')
    if type(depth) is not int or not 0<=depth<=2 or type(budget) is not int or not 0<=budget<=42:
        raise ValueError('Fixed horizon0..2 and resource0..42')


def branches(prior,accuracy):
    validate(prior,accuracy,0,42)
    mass0=(1-prior)*accuracy+prior*(1-accuracy)
    mass1=(1-prior)*(1-accuracy)+prior*accuracy
    if min(mass0,mass1)<=0 or mass0+mass1!=1:
        raise ValueError('Positive normalized observed-signal branches')
    return ((mass0,prior*(1-accuracy)/mass0),(mass1,prior*accuracy/mass1))


def loss(mask,theta):
    if type(mask) is not int or not 0<=mask<16 or theta not in (0,1):
        raise ValueError('Fixed16 masks and two hidden states')
    return LOSSES[mask&9][theta]


def terminal_loss(prior,mask):
    return (1-prior)*loss(mask,0)+prior*loss(mask,1)


def normalize(terms):
    out={}
    for cost,coefficient in terms:
        cost=pm.guarded(cost);coefficient=pm.guarded(coefficient)
        if coefficient<0:raise ValueError('Positive exponential-polynomial terms')
        if coefficient:out[cost]=pm.guarded(out.get(cost,F())+coefficient)
    return tuple(sorted(out.items()))


def shift(poly,cost):return normalize((x+cost,c) for x,c in poly)


def combine(parts):return normalize((x,w*c) for w,poly in parts for x,c in poly)


@lru_cache(maxsize=8192)
def moment_interval(poly):
    lo=hi=F()
    for cost,c in poly:
        a,b=exp_interval(ETA*cost);lo+=c*a;hi+=c*b
    return pm.guarded(lo),pm.guarded(hi)


def ce_moment(poly):
    lo,hi=moment_interval(poly)
    result=(-log_interval(hi)[1]/ETA,-log_interval(lo)[0]/ETA)
    if not 0<=result[1]-result[0]<=WIDTH:raise ValueError('Fixed CE width gate')
    return result


def better_loss(left,right):
    if left==right:return False
    a,b=moment_interval(left),moment_interval(right)
    if a[1]<b[0]:return True
    if a[0]>b[1]:return False
    raise ArithmeticError('Distinct policies overlap fixed loss intervals; no refinement')


@lru_cache(maxsize=256)
def entropic_state(prior,accuracy,depth,budget):
    validate(prior,accuracy,depth,budget);COUNTS['entropic_states']+=1
    candidates=[]
    for mask in MASKS:
        work=1+mask.bit_count()
        if work<=budget:
            poly=((P+EMIT+mask.bit_count()*P,terminal_loss(prior,mask)),)
            candidates.append({'policy':('emit',mask),'moment':poly,'max_path_work':work})
    if depth and budget>=20:
        law=branches(prior,accuracy)
        children=tuple(entropic_state(post,accuracy,depth-1,budget-19) for _,post in law)
        poly=shift(combine(tuple((row[0],child['moment']) for row,child in zip(law,children))),P+QUERY)
        candidates.append({'policy':('query',*(c['policy'] for c in children)),
            'moment':poly,'max_path_work':19+max(c['max_path_work'] for c in children)})
    if not candidates:raise ValueError('No affordable terminal action')
    best=candidates[0]
    for candidate in candidates[1:]:
        if better_loss(candidate['moment'],best['moment']):best=candidate
    return {**best,'candidates':tuple(candidates),'state':(prior,accuracy,depth,budget)}


def solve_entropic(prior,accuracy,depth,budget):
    validate(prior,accuracy,depth,budget)
    if budget<2:raise ValueError('Entry and at least one state critic must fit')
    state=entropic_state(prior,accuracy,depth,budget-1)
    poly=shift(state['moment'],P)
    if state['max_path_work']+1>budget:raise AssertionError('Whole-path budget')
    return {'policy':state['policy'],'moment':poly,'value_interval':ce_moment(poly),
        'max_path_work':1+state['max_path_work'],'root':state,'entry_cash_once':P}


def terminal_value(prior,mask):
    a,b=log_interval(terminal_loss(prior,mask));cost=EMIT+mask.bit_count()*P+P
    return -b/ETA-cost,-a/ETA-cost


def tanh_enclosed(z):
    # Prior V2 correction: bound |z| onto the original200-bit dyadic grid
    # BEFORE the unchanged96-term Taylor arithmetic. Do not round inward.
    z=abs(pm.guarded(z));lo,hi=pm.down(z),pm.up(z)
    return pm.tanh_square_interval(lo)[0],pm.tanh_square_interval(hi)[1]


def polynomial(y):return pm.guarded((1+RHO)*y+KAPPA*y**3)


def isolate(rhs):
    lo,hi=F(-1),F(1)
    if not polynomial(lo)<=rhs<=polynomial(hi):raise ValueError('Original fixed cubic bracket')
    for _ in range(BISECTIONS):
        mid=(lo+hi)/2
        if polynomial(mid)<=rhs:lo=mid
        else:hi=mid
    return lo,hi


def c0_interval(children,weights):
    COUNTS['c0_calls']+=1
    gate=whole_box(weights,(F(-1),F(1)),*BOX,RHO,KAPPA,AMPLITUDE)
    if len(children)!=2 or any(len(v)!=2 or not BOX[0]<=v[0]<=v[1]<=BOX[1] for v in children):
        raise ValueError('Whole-box child interval admission')
    normalized=gate['normalized_weights'];corners=[]
    for column in (0,1):
        y=tuple(v[column] for v in children);mu=sum(w*v for w,v in zip(normalized,y));z=(y[1]-y[0])/2
        rl,rh=tanh_enclosed(z);rhs=(mu-AMPLITUDE*rh,mu-AMPLITUDE*rl)
        low=isolate(rhs[0])[0];high=isolate(rhs[1])[1]
        corners.append({'children':y,'mean':mu,'z':z,'risk_interval':(rl,rh),
            'rhs_interval':rhs,'root_interval':(low,high),
            'left_residual':polynomial(low)-rhs[0],'right_residual':polynomial(high)-rhs[1]})
    result=(corners[0]['root_interval'][0],corners[1]['root_interval'][1])
    if not 0<=result[1]-result[0]<=WIDTH:raise ValueError('Fixed full root width')
    if any(c['left_residual']>0 or c['right_residual']<0 for c in corners):raise AssertionError('Exact endpoint root signs')
    certificate={'children':children,'weights':weights,'whole_box':gate,'corners':tuple(corners),
        'result':result,'width':result[1]-result[0],'bisections_per_endpoint':BISECTIONS}
    ROOT_CERTIFICATES.append(certificate);COUNTS['root_certificates']+=1
    return result


def greater_interval(left,right):
    if left==right:return False
    if left[0]>right[1]:return True
    if left[1]<right[0]:return False
    raise ArithmeticError('Distinct alternatives overlap fixed utility intervals')


@lru_cache(maxsize=256)
def c0_state(prior,accuracy,depth,budget):
    validate(prior,accuracy,depth,budget);COUNTS['c0_states']+=1;candidates=[]
    for mask in MASKS:
        if 1+mask.bit_count()<=budget:
            candidates.append({'policy':('emit',mask),'value':terminal_value(prior,mask),
                'max_path_work':1+mask.bit_count()})
    if depth and budget>=20:
        law=branches(prior,accuracy)
        children=tuple(c0_state(post,accuracy,depth-1,budget-19) for _,post in law)
        value=c0_interval(tuple(c['value'] for c in children),tuple(w for w,_ in law))
        candidates.append({'policy':('query',*(c['policy'] for c in children)),
            'value':(value[0]-QUERY-P,value[1]-QUERY-P),
            'max_path_work':19+max(c['max_path_work'] for c in children)})
    if not candidates:raise ValueError('No affordable C0 terminal')
    best=candidates[0]
    for c in candidates[1:]:
        if greater_interval(c['value'],best['value']):best=c
    return {**best,'candidates':tuple(candidates),'state':(prior,accuracy,depth,budget)}


def solve_c0(prior,accuracy,depth,budget):
    validate(prior,accuracy,depth,budget)
    if budget<2:raise ValueError('Entry and critic budget')
    root=c0_state(prior,accuracy,depth,budget-1)
    return {'policy':root['policy'],'value_interval':tuple(v-P for v in root['value']),
        'max_path_work':root['max_path_work']+1,'root':root,'entry_cash_once':P}
