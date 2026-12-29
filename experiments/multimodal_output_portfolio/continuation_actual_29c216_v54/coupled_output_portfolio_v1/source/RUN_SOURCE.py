

# Next original source module: source/exact_jl_math.py
"""Original finite joint-law experiment: exact rationals and outward roots.

This module is concatenated into a new self-contained source. It imports no
historical producer, saved reader, model or native implementation.
"""
from fractions import Fraction as F
from math import isqrt
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import time

BITS = 72
WIDTH = F(1, 1 << 48)
FD_TOLERANCE = F(1, 1 << 20)
MAX_SWEEPS = 192
WORK_NS = 240 * 10**9
START_NS = time.monotonic_ns()
COUNTERS = {'value_solves': 0, 'flow_evaluations': 0, 'sweeps': 0,
            'square_root_enclosures': 0, 'linear_solves': 0, 'law_tables': 0}
PARTIAL = {}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def guard():
    if time.monotonic_ns() - START_NS >= WORK_NS:
        raise TimeoutError('240-second finite joint-law work budget')


def qfloor(value, bits=BITS):
    scale = 1 << bits
    return F((value.numerator * scale) // value.denominator, scale)


def qceil(value, bits=BITS):
    return -qfloor(-value, bits)


def qnearest(value, bits=BITS):
    return qfloor(value + F(1, 2 << bits), bits)


def outward(lo, hi, bits=BITS):
    require(lo <= hi, 'Ordered rational interval')
    return (qfloor(lo, bits), qceil(hi, bits))


def root_interval(value, bits=BITS):
    require(type(value) is F and value >= 0, 'Nonnegative exact radicand')
    COUNTERS['square_root_enclosures'] += 1
    a, b = value.numerator, value.denominator
    na, nb = isqrt(a), isqrt(b)
    if na * na == a and nb * nb == b:
        r = F(na, nb)
        return (r, r)
    scale = 1 << bits
    n = isqrt((a * scale * scale) // b)
    lo, hi = F(n, scale), F(n + 1, scale)
    require(lo * lo <= value <= hi * hi, 'Exact outward square inequality')
    return (lo, hi)


def addi(a, b):
    return (a[0] + b[0], a[1] + b[1])


def negi(a):
    return (-a[1], -a[0])


def subi(a, b):
    return addi(a, negi(b))


def muli(a, b):
    products = [a[i] * b[j] for i in range(2) for j in range(2)]
    return (min(products), max(products))


def scalei(c, a):
    return (c * a[0], c * a[1]) if c >= 0 else (c * a[1], c * a[0])


def divi(a, b):
    require(0 < b[0] <= b[1], 'Strictly positive interval denominator')
    return muli(a, (1 / b[1], 1 / b[0]))


def squarei(a):
    lo = F(0) if a[0] <= 0 <= a[1] else min(a[0] * a[0], a[1] * a[1])
    return (lo, max(a[0] * a[0], a[1] * a[1]))


def sum_intervals(items):
    result = (F(0), F(0))
    for item in items:
        result = addi(result, item)
    return result


def midpoint(pair):
    return (pair[0] + pair[1]) / 2


def radius_from(pair, point):
    return max(abs(pair[0] - point), abs(pair[1] - point))


def magnitude(pair):
    return max(abs(pair[0]), abs(pair[1]))


def same_probability(p):
    require(len(p) == 4 and all(type(x) is F and x > 0 for x in p)
            and sum(p, F(0)) == 1, 'Complete normalized four-state positive law')


def full_value(p, values, h, beta):
    """G+ value interval where the complete-support condition is proved."""
    COUNTERS['flow_evaluations'] += 1
    if COUNTERS['flow_evaluations'] % 64 == 0:
        guard()
    same_probability(p)
    require(len(values) == 4 and beta >= 0 and h > 0
            and beta * (max(values) - min(values)) < 1,
            'Proved complete support, not an unverified numerical support mask')
    mean = sum((p[i] * values[i] for i in range(4)), F(0))
    variance = sum((p[i] * (values[i] - mean) ** 2 for i in range(4)), F(0))
    sl, su = root_interval(1 + variance / h)
    return outward(mean + h * beta * (1 - su), mean + h * beta * (1 - sl))


def local_intervals(p, boxes, h, beta):
    """q and law-gradient intervals over the complete value box."""
    same_probability(p)
    mean = sum_intervals(scalei(p[i], boxes[i]) for i in range(4))
    variance = sum_intervals(scalei(p[i] * p[j], squarei(subi(boxes[i], boxes[j])))
                             for i in range(4) for j in range(i + 1, 4))
    require(variance[0] >= 0, 'Pairwise variance enclosure is nonnegative')
    sigma2 = addi((F(1), F(1)), scalei(1 / h, variance))
    sigma = (root_interval(sigma2[0])[0], root_interval(sigma2[1])[1])
    q, g = [], []
    for box, mass in zip(boxes, p):
        delta = subi(box, mean)
        q.append(scalei(mass, subi((F(1), F(1)), scalei(beta, divi(delta, sigma)))))
        g.append(subi(box, scalei(beta / 2, divi(squarei(delta), sigma))))
    require(all(x[0] > 0 for x in q), 'Saved value boxes certify complete support locally')
    return {'p': p, 'boxes': boxes, 'mean': mean, 'variance': variance,
            'sigma_squared': sigma2, 'sigma': sigma, 'q': q, 'law_g': g}


def solve_linear(matrix, right):
    """Exact Fraction elimination of one supplied finite matrix, no tolerances."""
    COUNTERS['linear_solves'] += 1
    n = len(matrix)
    require(n == 4 and len(right) == n and all(len(row) == n for row in matrix), 'Four-state linear system')
    columns = len(right[0])
    require(1 <= columns <= 3 and all(len(row) == columns for row in right), 'One or three exact RHS columns')
    aug = [list(matrix[i]) + list(right[i]) for i in range(n)]
    for k in range(n):
        pivot = next((i for i in range(k, n) if aug[i][k] != 0), None)
        require(pivot is not None, 'Exact nonsingular saved linear system')
        aug[k], aug[pivot] = aug[pivot], aug[k]
        divisor = aug[k][k]
        aug[k] = [x / divisor for x in aug[k]]
        for i in range(n):
            if i != k:
                factor = aug[i][k]
                aug[i] = [aug[i][j] - factor * aug[k][j] for j in range(n + columns)]
    result = [row[n:] for row in aug]
    residual = [[sum((matrix[i][j] * result[j][c] for j in range(n)), F(0)) - right[i][c]
                 for c in range(columns)] for i in range(n)]
    require(all(x == 0 for row in residual for x in row), 'Exact saved-system residual is zero')
    return result


def transpose(matrix):
    return [list(x) for x in zip(*matrix)]


def matmul(a, b):
    return [[sum((a[i][j] * b[j][c] for j in range(len(b))), F(0))
             for c in range(len(b[0]))] for i in range(len(a))]


def json_safe(value, depth=0):
    require(depth <= 48, 'Bounded output depth')
    if type(value) is F:
        require(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 8192,
                'Bounded output rational words')
        return {'n': str(value.numerator), 'd': str(value.denominator)}
    if type(value) is dict:
        return {key: json_safe(item, depth + 1) for key, item in value.items()}
    if type(value) in (list, tuple):
        return [json_safe(item, depth + 1) for item in value]
    require(value is None or type(value) in (str, int, bool), 'No scientific floating values in output')
    return value


# Next original source module: source/cp_contract.py
"""Fixed new coupled-output profile. Never a random draw of one kernel."""
from fractions import Fraction as F

CP_SCHEMA = 'ndu.coupled-output.finite.v1'
CP_H, CP_SQRT_H, CP_BETA = F(1,4), F(1,2), F(1,2)
CP_ALPHA = F(5,4)
CP_FLOW_FEE = CP_RESET_FEE = F(1,80)
CP_ACTIONS = tuple(range(9))
CP_ROOTS = (
 ('main', (2,1,3,0,0)),
 ('reset_affordable', (1,1,2,0,0)),
 ('reset_rank_zero', (1,0,2,0,0)),
 ('reset_cash_insufficient', (1,1,1,0,0)),
 ('terminal_reset_forbidden', (0,1,2,0,0)),
)
CP_VARIANTS = (
 ('full_shared', 'shared', CP_BETA, CP_ACTIONS),
 ('equal_shared', 'shared', CP_BETA, (4,)),
 ('pure0_shared', 'shared', CP_BETA, (0,)),
 ('pure1_shared', 'shared', CP_BETA, (8,)),
 ('vertices_shared', 'shared', CP_BETA, (0,8)),
 ('wrong_independent', 'independent', CP_BETA, CP_ACTIONS),
 ('no_risk_shared', 'shared', F(0), CP_ACTIONS),
)
CP_CASES = (
 ('hedge_hold', (F(1,20),F(1,20)), 4),
 ('fee_crossover', (F(1,4),F(1,4)), 4),
 ('asymmetric_interior', (F(13,20),F(1,20)), 7),
)
CP_MODELS = (
 ('shared_paid','shared',CP_BETA,CP_FLOW_FEE),
 ('independent_paid','independent',CP_BETA,CP_FLOW_FEE),
 ('no_risk_shared','shared',F(0),CP_FLOW_FEE),
 ('unpaid_shared','shared',CP_BETA,F(0)),
)
CP_MAX_NODES = 3605
CP_MAX_NODES_VARIANT = 515
CP_MAX_G_CALLS = 6000
CP_LOGICAL_CAP = 48 << 20
CP_GZIP_CAP = 12 << 20
CP_CLOSED_BOX = (F(-2),F(2))
CP_COUNTS = {'one_step_options':0, 'dynamic_root_requests':0,
             'dynamic_nodes':0, 'g_point_calls':0, 'joint_scenarios':0,
             'output_component_values':0, 'rejection_controls':0}
CP_PARTIAL = {'schema':'ndu.coupled-output.failure-prefix.v1',
              'one_step':[], 'dynamic':[], 'rejections':[], 'current':None}

def cp_need(ok, message):
    if not ok:
        raise ValueError(message)

def cp_state(state):
    cp_need(type(state) in (tuple,list) and len(state)==5
            and all(type(x) is int for x in state), 'Five exact integer state coordinates')
    t,k,b,z,q = state
    cp_need(0<=t<=2 and 0<=k<=1 and 0<=b<=3 and z in (0,1)
            and -320<=q<=320, 'Fixed time/reset/cash/regime/quality state domain')
    return (t,k,b,z,q)

def cp_state_key(state):
    return '/'.join(str(x) for x in cp_state(state))

def cp_inputs():
    return {'schema':'ndu.coupled-output.inputs.v1',
            'h':CP_H,'sqrt_h':CP_SQRT_H,'beta':CP_BETA,'rho':F(1),
            'lambda':F(0),'alpha':CP_ALPHA,'quality_tick':F(1,160),
            'flow_fee':CP_FLOW_FEE,'reset_fee':CP_RESET_FEE,
            'cash_unit':F(1,80),'flow_cash_units':1,'reset_cash_units':1,
            'actions':list(CP_ACTIONS),'shares':[F(j,8) for j in CP_ACTIONS],
            'root_states':[{'name':name,'state':list(s)} for name,s in CP_ROOTS],
            'terminal_reset_enabled':False,'reset_destination_regime':1,
            'gross_means':[[F(-1,20),F(-1,20)],[F(13,20),F(1,20)]],
            'sigma':[F(1),F(1)],'stop':'current gross quality q/160',
            'scope':'Finite exact two-output simulator; no learned encoder, codec, native, or large-model training'}


# Next original source module: source/cp_step.py
"""Actual joint event: both component outputs use the same event in shared mode."""
def cp_events(law):
    cp_need(law in ('shared','independent'), 'Declared joint-noise law')
    if law == 'shared':
        return ((-1,-1,F(1,2)), (1,1,F(1,2)))
    return tuple((e1,e2,F(1,4)) for e1 in (-1,1) for e2 in (-1,1))

def cp_action_check(state, action):
    t,k,b,z,q = cp_state(state)
    if action == 'stop':
        return
    cp_need(t>0, 'Terminal state permits Stop only')
    cp_need(b>=1, 'Complete cash feasibility before paid transition')
    if action == 'reset':
        cp_need(k>=1 and z==0, 'Reset decreases a positive rank from adverse regime')
        return
    cp_need(type(action) is int and action in CP_ACTIONS, 'Fixed real-share action grid')

def cp_forward(state, action, law, means=None):
    t,k,b,z,q = cp_state(state)
    cp_action_check(state,action)
    cp_need(type(action) is int, 'Two-output forward requires a share, not Stop/reset')
    if means is None:
        means = (F(-1,20),F(-1,20)) if z==0 else (F(13,20),F(1,20))
    cp_need(len(means)==2 and all(type(x) is F for x in means), 'Exact fixed component drifts')
    a = F(action,8); rows=[]
    for e1,e2,p in cp_events(law):
        x1 = CP_H*means[0] + CP_SQRT_H*e1
        x2 = CP_H*means[1] - CP_SQRT_H*e2
        gross = a*x1 + (1-a)*x2
        tick = 160*gross
        cp_need(tick.denominator==1, 'Actual joint output lies on the fixed rational quality grid')
        nxt = cp_state((t-1,k,b-1,z,q+tick.numerator))
        rows.append({'event':[e1,e2],'probability':p,
                     'component_outputs':[x1,x2],'shares':[a,1-a],
                     'combined_gross_increment':gross,'parent_state':list(state),
                     'next_state':list(nxt),'flow_fee':CP_FLOW_FEE,
                     'both_outputs_evaluated':True})
        CP_COUNTS['joint_scenarios'] += 1
        CP_COUNTS['output_component_values'] += 2
    return rows

def cp_reset(state):
    t,k,b,z,q = cp_state(state); cp_action_check(state,'reset')
    nxt = cp_state((t,k-1,b-1,1,q))
    return {'parent_state':list(state),'next_state':list(nxt),
            'fee':CP_RESET_FEE,'elapsed_time_steps':0,
            'rank_decrease':1,'cash_units_spent':1,
            'quality_preserved':True}

def cp_legals(state, shares):
    t,k,b,z,q = cp_state(state)
    result=['stop']
    if t>0 and b>=1:
        result += list(shares)
        if k>0 and z==0:
            result.append('reset')
    return result


# Next original source module: source/cp_value.py
"""Finite acyclic recursive G+ values; every scalar enclosure is retained."""
CP_G_RECORDS=[]
CP_PARTIAL['g_records']=CP_G_RECORDS

def cp_point(p, values, beta, label):
    guard()
    cp_need(len(p) in (2,4) and len(values)==len(p)
            and all(type(x) is F and x>0 for x in p) and sum(p,F(0))==1
            and all(type(x) is F for x in values)
            and beta in (F(0),CP_BETA), 'Complete finite law and rational value vector')
    cp_need(CP_COUNTS['g_point_calls']<CP_MAX_G_CALLS, 'Declared scalar call cap before next call')
    row={'id':len(CP_G_RECORDS)+1,'label':label,'p':p,'values':values,
         'h':CP_H,'beta':beta,'status':'started'}
    CP_G_RECORDS.append(row); CP_COUNTS['g_point_calls'] += 1
    mu=sum((p[i]*values[i] for i in range(len(p))),F(0))
    var=sum((p[i]*(values[i]-mu)**2 for i in range(len(p))),F(0))
    span=max(values)-min(values)
    row.update(mean=mu,variance=var,span=span,radicand=1+var/CP_H)
    cp_need(var>=0 and beta*span<1, 'Every evaluated point proves complete G+ support')
    row['positive_q_lower']=min(p)*(1-beta*span)
    if beta==0:
        row.update(sqrt_interval=None,interval=(mu,mu),status='complete')
    else:
        sl,su=root_interval(row['radicand'])
        ends=(mu+CP_H*beta*(1-su),mu+CP_H*beta*(1-sl))
        interval=ends if ends[0]==ends[1] else outward(*ends)
        row.update(sqrt_interval=(sl,su),interval=interval,status='complete')
    return row

def cp_bound(p, boxes, beta, fee, label):
    cp_need(len(boxes)==len(p) and all(a<=b for a,b in boxes), 'Complete child intervals')
    low=cp_point(p,[box[0] for box in boxes],beta,label+':lower')
    high=cp_point(p,[box[1] for box in boxes],beta,label+':upper')
    ends=((low['interval'][0]-fee)/CP_ALPHA,(high['interval'][1]-fee)/CP_ALPHA)
    lo,hi=ends if ends[0]==ends[1] else outward(*ends)
    return {'g_ids':[low['id'],high['id']],'child_intervals':boxes,
            'fee':fee,'alpha':CP_ALPHA,'interval':(lo,hi)}

def cp_dynamic(name,law,beta,shares):
    cache={}; nodes=[]; completion=[]
    result={'name':name,'law':law,'beta':beta,'allowed_shares':list(shares),
            'nodes':nodes,'completion_order':completion,'roots':[],
            'same_original_objective':law=='shared' and beta==CP_BETA}
    CP_PARTIAL['dynamic'].append(result)
    def solve(state):
        state=cp_state(state); key=cp_state_key(state)
        if key in cache:
            cp_need(cache[key]['status']=='complete','Acyclic current-parent dependency')
            return cache[key]
        guard()
        cp_need(len(nodes)<CP_MAX_NODES_VARIANT and CP_COUNTS['dynamic_nodes']<CP_MAX_NODES,
                'Fixed finite state-record bound before new state')
        row={'id':key,'state':list(state),'status':'started','options':[]}
        cache[key]=row; nodes.append(row); CP_COUNTS['dynamic_nodes']+=1
        t,k,b,z,q=state; stop=F(q,160)
        for action in cp_legals(state,shares):
            option={'action':action}
            row['options'].append(option)
            if action=='stop':
                option.update(kind='stop',optimal_interval=(stop,stop),
                              policy_interval=(stop,stop),children=[])
            elif action=='reset':
                raw=cp_reset(state); child=solve(raw['next_state'])
                option.update(kind='reset',transition=raw,children=[child['id']],
                    optimal_interval=tuple(x-CP_RESET_FEE for x in child['optimal_interval']),
                    policy_interval=tuple(x-CP_RESET_FEE for x in child['deployed_interval']))
            else:
                raw=cp_forward(state,action,law); child=[solve(r['next_state']) for r in raw]
                p=[r['probability'] for r in raw]
                opt=cp_bound(p,[c['optimal_interval'] for c in child],beta,CP_FLOW_FEE,
                             name+':'+key+':'+str(action)+':optimal')
                dep=cp_bound(p,[c['deployed_interval'] for c in child],beta,CP_FLOW_FEE,
                             name+':'+key+':'+str(action)+':deployed')
                option.update(kind='flow',scenarios=raw,children=[c['id'] for c in child],
                              optimal_backup=opt,policy_backup=dep,
                              optimal_interval=opt['interval'],policy_interval=dep['interval'])
        options=row['options']
        chosen=max(options,key=lambda o:o['optimal_interval'][0])
        optimal=(max(o['optimal_interval'][0] for o in options),
                 max(o['optimal_interval'][1] for o in options))
        deployed=chosen['policy_interval']
        cp_need(CP_CLOSED_BOX[0]<=min(optimal[0],deployed[0])
                and max(optimal[1],deployed[1])<=CP_CLOSED_BOX[1]
                and optimal[0]<=optimal[1] and deployed[0]<=deployed[1],
                'Complete closed ordered values')
        loss=(max(F(0),optimal[0]-deployed[1]),max(F(0),optimal[1]-deployed[0]))
        row.update(optimal_interval=optimal,deployed_interval=deployed,
                   selected_action=chosen['action'],policy_loss_interval=loss,
                   own_children_used=True,status='complete')
        cp_need(loss[0]<=loss[1], 'Ordered policy-loss enclosure')
        completion.append(key)
        return row
    for label,state in CP_ROOTS:
        CP_COUNTS['dynamic_root_requests']+=1
        row=solve(state)
        result['roots'].append({'name':label,'node':row['id'],
            'optimal_interval':row['optimal_interval'],'deployed_interval':row['deployed_interval'],
            'selected_action':row['selected_action'],'policy_loss_interval':row['policy_loss_interval']})
    return result


# Next original source module: source/cp_qualify.py
"""Registered one-step cases and required negative/diagnostic controls."""
def cp_one_step():
    all_cases=[]
    for case,means,expected_share in CP_CASES:
        row={'name':case,'gross_means':means,'expected_share_for_qualification':expected_share,
             'Stop':F(0),'models':[]}
        CP_PARTIAL['one_step'].append(row); all_cases.append(row)
        for name,law,beta,fee in CP_MODELS:
            model={'name':name,'law':law,'beta':beta,'fee':fee,'options':[],
                   'same_original_objective':name=='shared_paid'}
            row['models'].append(model)
            for j in CP_ACTIONS:
                CP_COUNTS['one_step_options']+=1
                raw=cp_forward((1,0,1,0,0),j,law,means)
                p=[r['probability'] for r in raw]
                values=[F(r['next_state'][4],160) for r in raw]
                b=cp_bound(p,[(x,x) for x in values],beta,fee,
                           'one:'+case+':'+name+':'+str(j))
                model['options'].append({'share_index':j,'scenarios':raw,'backup':b,
                                         'interval':b['interval']})
        shared=row['models'][0]['options']
        best=shared[expected_share]['interval']
        interior_strict=all(best[0]>o['interval'][1] for o in shared
                            if o['share_index']!=expected_share)
        cp_need(interior_strict,'Declared interior flow strictly dominates every other fixed-grid flow')
        strict_stop=best[0]>0
        if case=='hedge_hold':
            cp_need(best==(F(0),F(0)) and not strict_stop, 'Hedging only ties Stop: mandatory HOLD')
        elif case=='fee_crossover':
            unpaid=row['models'][3]['options']
            cp_need(strict_stop and all(shared[j]['interval'][1]<0<unpaid[j]['interval'][0]
                                       for j in (0,8)), 'Full fee makes both endpoints fail Stop')
        else:
            cp_need(expected_share==7 and strict_stop and best==(F(2,25),F(2,25)),
                    'Actual asymmetric 7/8 paid value is exactly 2/25')
        indep=row['models'][1]['options'][4]['interval']
        equal=shared[4]['interval']
        cp_need(indep[1]<equal[0], 'Independent-noise substitution is an actual different risk value')
        riskless=row['models'][2]['options'][0]['interval']
        cp_need(shared[0]['interval'][1]<riskless[0], 'Omitted risk term changes a pure-endpoint value')
        row['qualification']={'strict_grid_flow_interior':interior_strict,
            'strictly_beats_Stop':strict_stop,'decision':'ACCEPT_LOCAL_FINITE_PROFILE' if strict_stop else 'HOLD',
            'equal_share_index':4,'pure_share_indices':[0,8],
            'independent_noise_detected':True,'risk_omission_detected':True,
            'not_a_random_kernel_mixture':True}
    return all_cases

def cp_rejections():
    requests=[
      {'label':'terminal_reset','state':[0,1,2,0,0],'action':'reset'},
      {'label':'zero_rank_reset','state':[1,0,2,0,0],'action':'reset'},
      {'label':'zero_cash_reset','state':[1,1,0,0,0],'action':'reset'},
      {'label':'zero_cash_flow','state':[1,0,0,0,0],'action':4},
      {'label':'outside_share_grid','state':[1,0,1,0,0],'action':9},
    ]
    for request in requests:
        before=dict(CP_COUNTS)
        try:
            cp_action_check(request['state'],request['action'])
        except ValueError as exc:
            result={'request':request,'rejected':True,'error_class':'ValueError',
                    'message':str(exc),'before':before,'after':dict(CP_COUNTS)}
        else:
            raise ArithmeticError('A fixed invalid-control negative was not rejected')
        cp_need(before==CP_COUNTS,'Rejection before any forward/G evaluation')
        CP_PARTIAL['rejections'].append(result); CP_COUNTS['rejection_controls']+=1
    return CP_PARTIAL['rejections']

def cp_dynamic_relations(runs):
    by={run['name']:run for run in runs}
    roots={run['name']:{r['name']:r for r in run['roots']} for run in runs}
    full=roots['full_shared']
    cp_need(full['reset_affordable']['selected_action']=='reset'
            and full['reset_affordable']['deployed_interval'][0]>0,
            'Actual affordable reset gives a strictly positive complete continuation')
    for name in ('reset_rank_zero','reset_cash_insufficient','terminal_reset_forbidden'):
        cp_need(full[name]['selected_action']=='stop' and
                full[name]['optimal_interval']==(F(0),F(0)), 'Rank/time/cash restriction retains Stop')
    comparisons=[]
    for baseline in ('equal_shared','pure0_shared','pure1_shared','vertices_shared'):
        for name,_state in CP_ROOTS:
            opt=full[name]['optimal_interval']; other=roots[baseline][name]['optimal_interval']
            cp_need(opt[1]>=other[0], 'Complete control contains each fixed-share restricted control')
            comparisons.append({'baseline':baseline,'root':name,
                                'difference_interval':(opt[0]-other[1],opt[1]-other[0]),
                                'common_original_objective':True})
    return {'same_objective_comparisons':comparisons,
            'different_objective_controls':['wrong_independent','no_risk_shared'],
            'all_controls_retained':True,'continuous_terminal_limit_claimed':False,
            'terminal_reset_disabled_does_not_imply_uniform_terminal_continuity':True}


# Next original source module: source/cp_experiment.py
"""Bounded one-run producer and durable complete mathematical records."""
def cp_experiment(progress):
    guard()
    inputs=cp_inputs()
    progress('INPUTS')
    one=cp_one_step(); progress('ONE_STEP')
    runs=[]
    for name,law,beta,shares in CP_VARIANTS:
        runs.append(cp_dynamic(name,law,beta,shares))
        progress('DYNAMIC:'+name)
    relations=cp_dynamic_relations(runs)
    rejects=cp_rejections(); progress('REJECTIONS')
    cp_need(CP_COUNTS['one_step_options']==108 and CP_COUNTS['dynamic_root_requests']==35
            and CP_COUNTS['rejection_controls']==5, 'Complete registered cases and roots, none dropped')
    cp_need(CP_COUNTS['dynamic_nodes']<=CP_MAX_NODES and CP_COUNTS['g_point_calls']<=CP_MAX_G_CALLS
            and len(CP_G_RECORDS)==CP_COUNTS['g_point_calls']
            and all(r['status']=='complete' for r in CP_G_RECORDS), 'Finite complete scalar and node trace')
    cp_need(CP_COUNTS['output_component_values']==2*CP_COUNTS['joint_scenarios'],
            'Both physical component outputs retained for every joint event')
    progress('COMPLETE')
    result={'schema':CP_SCHEMA,'passed':True,'inputs':inputs,'one_step':one,
            'dynamic':runs,'dynamic_relations':relations,'rejections':rejects,
            'g_records':CP_G_RECORDS,'counts':dict(CP_COUNTS),'arithmetic_counters':dict(COUNTERS),
            'elapsed_work_ns':time.monotonic_ns()-START_NS,
            'scope':{'same_event_two_simultaneous_outputs':True,
                     'action_is_actual_output_share':True,'random_kernel_selection':False,
                     'finite_time':2,'max_resets':1,'max_cash_units':3,
                     'new_model_codec_native_calls':0,'training_or_gradient_calls':0,
                     'ordinary_paid_J_adoption':False,'real_encoder_admission':None,
                     'PDE_convergence_or_uniform_terminal_limit':False},
            'limits':{'nodes':CP_MAX_NODES,'nodes_per_variant':CP_MAX_NODES_VARIANT,
                      'g_point_calls':CP_MAX_G_CALLS,'logical_bytes':CP_LOGICAL_CAP,
                      'gzip_bytes':CP_GZIP_CAP,'work_ns':WORK_NS,'bits':BITS}}
    guard()
    return result

def cp_pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def cp_sync():
    fd=os.open('.',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)

def cp_source():
    import stat
    path=Path(__file__).resolve()
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as s:
        before=os.fstat(s.fileno())
        cp_need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size<=256<<10,
                'Bounded original standalone source')
        raw=s.read((256<<10)+1); cp_need(s.read(1)==b'','Complete source EOF')
        after=os.fstat(s.fileno())
    named=path.lstat()
    keys=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
    cp_need(len(raw)==before.st_size and all(getattr(before,k)==getattr(after,k)==getattr(named,k)
            for k in keys),'Source full original token')
    return {'path':str(path),'pin':cp_pin(raw),'token':{k:getattr(before,k) for k in keys}}

def cp_write(path,body,cap):
    cp_need(len(body)<=cap,'Finite complete artifact; never truncate')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as s:
        s.write(body); s.flush(); os.fsync(s.fileno())
    cp_sync()
    with path.open('rb') as s:
        got=s.read(cap+1); cp_need(s.read(1)==b'','Saved full artifact EOF')
    cp_need(got==body,'Whole written artifact exact readback')
    return cp_pin(body)

def cp_main():
    os.umask(0o077)
    started=time.monotonic_ns()
    error=None; preservation=[]; artifact=None; logical=None
    before=after=None; result=None; progress_rows=[]
    def progress(stage):
        row={'seq':len(progress_rows)+1,'stage':stage,'counts':dict(CP_COUNTS)}
        raw=(json.dumps(row,sort_keys=True,separators=(',',':'))+'\n').encode()
        progress_stream.write(raw); progress_stream.flush(); os.fsync(progress_stream.fileno())
        cp_sync(); progress_rows.append(row)
    with Path('CP_PROGRESS.jsonl').open('xb') as progress_stream:
        try:
            before=cp_source()
            result=cp_experiment(progress)
        except Exception as exc:
            error={'class':type(exc).__name__,'message':str(exc)[:4000]}
        try:
            after=cp_source()
            cp_need(before is None or before==after,'Complete producer source before/after')
        except Exception as exc:
            preservation.append('source-after:'+type(exc).__name__+':'+str(exc)[:1000])
        try:
            payload=result if error is None and not preservation else {
                'schema':'ndu.coupled-output.failure-prefix.v1','passed':False,
                'error':error,'preservation_errors':preservation,'prefix':CP_PARTIAL,
                'counts':dict(CP_COUNTS),'arithmetic_counters':dict(COUNTERS)}
            raw=(json.dumps(json_safe(payload),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
            cp_need(len(raw)<=CP_LOGICAL_CAP,'Complete logical record cap')
            logical=cp_pin(raw)
            compressed=gzip.compress(raw,compresslevel=9,mtime=0)
            name='COUPLED_ACTUAL.json.gz' if payload.get('passed') is True else 'CP_FAILURE_PREFIX.json.gz'
            artifact={'path':name,**cp_write(Path(name),compressed,CP_GZIP_CAP)}
        except Exception as exc:
            preservation.append('artifact:'+type(exc).__name__+':'+str(exc)[:1000])
    progress_raw=Path('CP_PROGRESS.jsonl').read_bytes()
    cp_need(len(progress_raw)<=64<<10,'Bounded complete progress')
    process={'schema':'ndu.coupled-output.process.v1','passed':error is None and not preservation and result is not None,
             'error':error,'preservation_errors':preservation,'artifact':artifact,'logical_result':logical,
             'progress':{'path':'CP_PROGRESS.jsonl',**cp_pin(progress_raw)},
             'source_before':before,'source_after':after,
             'elapsed_total_ns':time.monotonic_ns()-started,'counts':dict(CP_COUNTS),
             'model_codec_native_calls':0,'training_or_gradient_calls':0}
    body=(json.dumps(process,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    cp_write(Path('CP_PROCESS.json'),body,64<<10)
    sys.stdout.write(body.decode()); sys.stdout.flush()
    return 0 if process['passed'] else 1

if __name__=='__main__':
    raise SystemExit(cp_main())
