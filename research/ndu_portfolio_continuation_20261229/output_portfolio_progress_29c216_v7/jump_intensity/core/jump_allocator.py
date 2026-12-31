"""Finite Delta4 jump-risk bounds; explicit marked-event fixtures, not a CTMC simulation."""
from fractions import Fraction as Q
from math import isqrt
import time

BITS = 96


def require(ok, code):
    if not ok:
        raise ValueError(code)


def scalar(x):
    require(type(x) is str and len(x) <= 80, 'INPUT_RATIONAL')
    v = Q(x)
    require(str(v) == x and max(abs(v.numerator).bit_length(), v.denominator.bit_length()) <= 64,
            'INPUT_RATIONAL')
    return v


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), Q(0))


def wire(x):
    if type(x) is Q:
        require(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 8192,
                'OUTPUT_RATIONAL_BITS')
        return str(x)
    if type(x) in (list, tuple):
        return [wire(v) for v in x]
    if type(x) is dict:
        return {k: wire(v) for k, v in x.items()}
    require(type(x) in (str, int, bool, type(None)), 'WIRE_TYPE')
    return x


def identity(x, code):
    require(type(x) is str and 1 <= len(x) <= 64 and
            all(c.isascii() and (c.isalnum() or c in '_.-') for c in x), code)
    return x


def qualify(spec):
    require(type(spec) is dict and set(spec) == {
        'schema','id','r','R','L','z0','beta','epsilon','max_splits',
        'registry','current','marks','comparison'}, 'INPUT_SCHEMA')
    require(spec['schema'] == 'ndu.jump-risk.delta4.v1', 'INPUT_SCHEMA')
    require(type(spec['id']) is str and 1 <= len(spec['id']) <= 64, 'INPUT_ID')
    require(type(spec['max_splits']) is int and 0 <= spec['max_splits'] <= 4096, 'SPLIT_CAP')
    require(all(type(spec[k]) is list for k in ('r','R','L','z0')) and
            all(type(row) is list for row in spec['R']+spec['L']), 'INPUT_SEQUENCE')
    r = tuple(map(scalar, spec['r']))
    R = tuple(tuple(map(scalar, row)) for row in spec['R'])
    L = tuple(tuple(map(scalar, row)) for row in spec['L'])
    z0 = tuple(map(scalar, spec['z0']))
    beta, epsilon = scalar(spec['beta']), scalar(spec['epsilon'])
    require(len(r) == len(R) == 4 and all(len(row) == 4 for row in R), 'FOUR_DIMENSIONS')
    require(1 <= len(L) == len(z0) <= 4 and all(len(row) == 4 for row in L), 'RISK_SHAPE')
    require(all(R[i][j] == R[j][i] for i in range(4) for j in range(4)), 'SYMMETRIC_R')
    require(all(abs(x) <= 4 for x in r + z0 + sum(R, ()) + sum(L, ())), 'COEFFICIENT_CAP')
    require(0 <= beta <= 4 and 0 < epsilon <= 1, 'OBJECTIVE_DOMAIN')
    registry = spec['registry']
    require(type(registry) is dict and set(registry) ==
            {'event_model','scope','channels','patterns'}, 'EVENT_REGISTRY')
    require(registry['event_model'] == 'finite_exclusive_unit_marks' and
            registry['scope'] == 'explicit_finite_fixture', 'EVENT_MODEL')
    channels, patterns = registry['channels'], registry['patterns']
    require(type(channels) is list and len(channels) <= 4, 'CHANNELS')
    for name in channels: identity(name, 'CHANNELS')
    require(channels == sorted(set(channels)), 'CHANNELS')
    require(type(patterns) is list and len(patterns) <= 8 and
            all(type(row) is list and 1 <= len(row) <= 4 for row in patterns), 'EVENT_PATTERNS')
    for row in patterns:
        require(all(type(x) is str and x in channels for x in row) and
                row == sorted(set(row)), 'EVENT_PATTERNS')
    pattern_tuples = tuple(tuple(row) for row in patterns)
    require(pattern_tuples == tuple(sorted(set(pattern_tuples))), 'EVENT_PATTERNS')
    current = spec['current']
    require(type(current) is dict and set(current) ==
            {'state_id','critic_id','value','budget'}, 'CURRENT_STATE')
    identity(current['state_id'], 'CURRENT_STATE');identity(current['critic_id'], 'CRITIC_ID')
    value = scalar(current['value'])
    require(abs(value) <= 4 and type(current['budget']) is int and
            0 <= current['budget'] <= 1024, 'CURRENT_STATE')
    marks = spec['marks']
    require(type(marks) is list and len(marks) == len(patterns), 'MARK_COVERAGE')
    ids, net, lam0, lama, vertex_rates = [], [], [], [], []
    states = {current['state_id']:(value,current['budget'])}
    for j, mark in enumerate(marks):
        require(type(mark) is dict and set(mark) ==
                {'id','channels','lambda0','lambda_a','after'}, 'MARK_SCHEMA')
        name = identity(mark['id'], 'MARK_ID')
        require(name not in ids, 'MARK_ID')
        require(type(mark['channels']) is list and mark['channels'] == patterns[j] and
                all(type(x) is str for x in mark['channels']), 'MARK_COVERAGE')
        base = scalar(mark['lambda0'])
        require(type(mark['lambda_a']) is list and len(mark['lambda_a']) == 4, 'INTENSITY_SHAPE')
        co = tuple(map(scalar, mark['lambda_a']))
        require(abs(base) <= 4 and all(abs(x) <= 4 for x in co), 'INTENSITY_COEFFICIENT')
        rates = tuple(base+x for x in co)
        require(all(0 <= x <= 4 for x in rates), 'INTENSITY_DOMAIN')
        after = mark['after']
        require(type(after) is dict and set(after) ==
                {'state_id','critic_id','value','fee','budget_cost','budget_after'}, 'RESET_SCHEMA')
        identity(after['state_id'], 'RESET_STATE')
        require(type(after['critic_id']) is str and after['critic_id'] == current['critic_id'], 'CRITIC_ID')
        av, fee = scalar(after['value']), scalar(after['fee'])
        require(abs(av) <= 4 and 0 <= fee <= 4, 'RESET_VALUE_FEE')
        cost, remaining = after['budget_cost'], after['budget_after']
        require(type(cost) is int and type(remaining) is int and
                0 <= cost <= current['budget'] and remaining == current['budget']-cost, 'RESET_BUDGET')
        state_pair = (av,remaining)
        require(after['state_id'] not in states or states[after['state_id']] == state_pair, 'STATE_IDENTITY')
        states[after['state_id']] = state_pair
        ids.append(name);net.append(av-value-fee);lam0.append(base);lama.append(co);vertex_rates.append(rates)
    comparison = spec['comparison']
    require(type(comparison) is dict and set(comparison) ==
            {'scope','innovation_bound','margin'} and
            comparison['scope'] == 'registered_innovation_box', 'COMPARISON_SCHEMA')
    bound, margin = scalar(comparison['innovation_bound']), scalar(comparison['margin'])
    require(0 <= bound <= 4 and 0 < margin <= 1 and all(abs(d) <= bound for d in net), 'INNOVATION_BOX')
    require(beta*bound <= 1-margin, 'COMPARISON_DOMAIN')
    mean0 = sum((lam0[j]*net[j] for j in range(len(net))), Q(0))
    mean_a = tuple(sum((lama[j][i]*net[j] for j in range(len(net))), Q(0)) for i in range(4))
    variance0 = sum((lam0[j]*net[j]*net[j] for j in range(len(net))), Q(0))
    variance_a = tuple(sum((lama[j][i]*net[j]*net[j] for j in range(len(net))), Q(0)) for i in range(4))
    require(all(variance0+x >= 0 for x in variance_a), 'JUMP_VARIANCE_DOMAIN')
    total_r = tuple(r[i]+mean_a[i] for i in range(4))
    kappa_R = max([Q(0)] + [sum(abs(R[i][j]) for j in range(4) if j != i)-R[i][i]
                            for i in range(4)])
    vertex_g = []
    for vertex in range(4):
        z = tuple(z0[j]+L[j][vertex] for j in range(len(L)))
        vertex_g.append(tuple(2*sum((L[j][i]*z[j] for j in range(len(L))), Q(0))+
                              variance_a[i] for i in range(4)))
    Dq2 = max(dot(g,g) for g in vertex_g)
    kappa = kappa_R+beta*Dq2/4
    model = {'mark_ids':ids,'net_innovations':net,'lambda0':lam0,'lambda_a':lama,
             'intensities_at_vertices':vertex_rates,'mean0':mean0,'mean_a':mean_a,
             'r_total':total_r,'variance0':variance0,'variance_a':variance_a,
             'kappa_R':kappa_R,'gq_at_vertices':vertex_g,'Dq2':Dq2,'kappa':kappa,
             'innovation_bound':bound,'comparison_margin':margin}
    return total_r, R, L, z0, beta, epsilon, kappa, model


def solve(spec, emit, *, deadline_ns):
    """Emit all point/cell/coverage records; return only a complete global interval.

    A deadline is checked between complete refinements. External process limits
    cover any exception or interruption during a refinement; its prefix is not
    a successful result. No claim counts every Fraction operation or limb cost.
    """
    require(type(deadline_ns) is int and deadline_ns > time.monotonic_ns(), 'DEADLINE')
    r, R, L, z0, beta, epsilon, kappa, model = qualify(spec)
    spec = wire(spec)
    points, points_by_a, cells, active = {}, {}, {}, {}
    records, splits, roots = 0, 0, 0
    best = None

    def output(record):
        nonlocal records
        emit(wire(record))
        records += 1

    def point(a):
        nonlocal best, roots
        a = tuple(a)
        require(len(a) == 4 and min(a) >= 0 and sum(a) == 1, 'FEASIBLE_POINT')
        if a in points_by_a:
            return points[points_by_a[a]]
        z = tuple(z0[i] + dot(L[i], a) for i in range(len(L)))
        rates = tuple(model['lambda0'][j]+dot(model['lambda_a'][j],a)
                      for j in range(len(model['net_innovations'])))
        mean = dot(rates,model['net_innovations'])
        variance = sum((rates[j]*model['net_innovations'][j]**2 for j in range(len(rates))),Q(0))
        require(min(rates,default=Q(0)) >= 0 and variance >= 0, 'POINT_INTENSITY')
        require(mean == model['mean0']+dot(model['mean_a'],a) and
                variance == model['variance0']+dot(model['variance_a'],a), 'POINT_JUMP_FORM')
        rad = 1 + dot(z, z) + variance
        scale = 1 << BITS
        k = isqrt((rad.numerator << (2*BITS)) // rad.denominator)
        low = Q(k, scale)
        high = low if low*low == rad else Q(k+1, scale)
        roots += 1
        Ra = tuple(dot(row, a) for row in R)
        base = model['mean0'] + dot(r, a) - dot(a, Ra)/2
        values = (base-beta*(high-1), base-beta*(low-1))
        u = tuple(sum((L[j][i]*z[j] for j in range(len(L))), Q(0)) +
                  model['variance_a'][i]/2 for i in range(4))
        tau = (beta/high,beta/low)
        factors = tuple((1-max(tau[0]*d,tau[1]*d),1-min(tau[0]*d,tau[1]*d))
                        for d in model['net_innovations'])
        require(all(lo >= model['comparison_margin'] for lo,hi in factors), 'POINT_COMPARISON')
        effective = tuple((rates[j]*lo,rates[j]*hi) for j,(lo,hi) in enumerate(factors))
        row = {'type':'point','id':len(points),'a':a,'z':z,'base':base,
               'base_gradient':tuple(r[i]-Ra[i] for i in range(4)), 'u':u,
               'root':{'bits':BITS,'radicand':rad,'lower':low,'upper':high},
               'value':values,'tau':tau,'mark_intensities':rates,'jump_mean':mean,
               'jump_variance':variance,'effective_factors':factors,'effective_rates':effective}
        output(row)
        points[row['id']] = row
        points_by_a[a] = row['id']
        if best is None or values[0] > points[best]['value'][0]:
            best = row['id']
        return row

    def cell(vertices, parent, branch, depth):
        center = tuple(sum((v[i] for v in vertices), Q(0))/len(vertices) for i in range(4))
        p = point(center)
        terms = []
        for v in vertices:
            d = tuple(v[i]-center[i] for i in range(4))
            ud = dot(p['u'], d)
            terms.append(dot(p['base_gradient'], d) - min(p['tau'][0]*ud,p['tau'][1]*ud)
                         + kappa*dot(d,d)/2)
        edges = [(sum((vertices[i][k]-vertices[j][k])**2 for k in range(4)), i, j)
                 for i in range(len(vertices)) for j in range(i+1,len(vertices))]
        length, i, j = max(edges, key=lambda e:(e[0],-e[1],-e[2]))
        row={'type':'cell','id':len(cells),'parent':parent,'branch':branch,'depth':depth,
             'vertices':vertices,'center_point':p['id'],'kappa':kappa,'upper_terms':terms,
             'upper':p['value'][1]+max(terms),'edge':[i,j],'diameter_squared':length}
        output(row)
        cells[row['id']] = row
        return row

    vertices=tuple(tuple(Q(int(i==j)) for i in range(4)) for j in range(4))
    output({'type':'input','spec':spec,'model':model,
            'scope':'full jump mean and jump risk over Delta4','bits':BITS})
    for v in vertices:
        point(v)
    first=cell(vertices,None,None,0)
    active[first['id']]=first
    stop=None
    while True:
        lower=points[best]['value'][0]
        for identity in sorted(list(active)):
            c=active[identity]
            if c['upper'] <= lower:
                output({'type':'prune','cell':identity,'best_point':best,'lower':lower,'upper':c['upper']})
                del active[identity]
        upper=max([lower]+[c['upper'] for c in active.values()])
        if upper-lower <= epsilon:
            stop='COMPLETE_EPSILON';break
        if splits >= spec['max_splits']:
            stop='HOLD_SPLIT_CAP';break
        if time.monotonic_ns() >= deadline_ns:
            stop='HOLD_DEADLINE';break
        c=max(active.values(),key=lambda x:(x['upper'],-x['id']))
        require(c['diameter_squared'] > 0, 'ROOT_PRECISION_INSUFFICIENT')
        i,j=c['edge'];vs=c['vertices']
        midpoint=tuple((vs[i][k]+vs[j][k])/2 for k in range(4))
        planned=[len(cells),len(cells)+1]
        output({'type':'split_start','cell':c['id'],'edge':[i,j],'midpoint':midpoint,
                'children':planned,'best_point':best,'lower':lower,'global_upper':upper})
        one,two=list(vs),list(vs)
        one[i]=midpoint;two[j]=midpoint
        left=cell(tuple(one),c['id'],0,c['depth']+1)
        right=cell(tuple(two),c['id'],1,c['depth']+1)
        require([left['id'],right['id']]==planned,'CHILD_IDS')
        output({'type':'split_finish','cell':c['id'],'children':planned})
        del active[c['id']]
        active[left['id']],active[right['id']]=left,right
        splits+=1
    result={'type':'final','id':spec['id'],'status':stop,'selected_point':best,
            'allocation':points[best]['a'],'value':points[best]['value'],
            'lower':lower,'upper':upper,'gap':upper-lower,'epsilon':epsilon,
            'active_cells':sorted(active),'counts':{'points':len(points),'cells':len(cells),
                'splits':splits,'root_constructions':roots,'records_before_final':records},
            'scope':'global explicit-fixture jump-risk interval over Delta4; no CTMC or neural-model claim'}
    output(result)
    return wire(result)


def diagnostic(spec, case_specs):
    """Six registered finite algebra checks; zero/negative factors are not admitted controls."""
    require(type(spec) is dict and type(spec.get('kind')) is str, 'DIAGNOSTIC_INPUT')
    identity(spec.get('id'), 'DIAGNOSTIC_ID')
    kind=spec['kind'];case=None;roots=0
    if kind == 'effective_factor':
        require(set(spec)=={'id','kind','beta','u','intensity','z','expected_sign'}, 'DIAGNOSTIC_INPUT')
        beta,u,rate=scalar(spec['beta']),scalar(spec['u']),scalar(spec['intensity'])
        require(type(spec['z']) is list and 1<=len(spec['z'])<=4, 'DIAGNOSTIC_INPUT')
        z=tuple(map(scalar,spec['z']))
        require(0<=beta<=4 and abs(u)<=4 and 0<=rate<=4 and all(abs(v)<=4 for v in z), 'DIAGNOSTIC_DOMAIN')
        rad=1+dot(z,z)+rate*u*u;scale=1<<BITS
        k=isqrt((rad.numerator<<(2*BITS))//rad.denominator)
        lo=Q(k,scale);hi=lo if lo*lo==rad else Q(k+1,scale);roots=1
        endpoints=(1-beta*u/lo,1-beta*u/hi);lower,upper=min(endpoints),max(endpoints)
        sign='POSITIVE' if lower>0 else 'NEGATIVE' if upper<0 else 'ZERO' if lower==upper==0 else 'UNRESOLVED'
        require(type(spec['expected_sign']) is str and sign==spec['expected_sign'], 'DIAGNOSTIC_CLASS')
        evidence={'root':{'bits':BITS,'radicand':rad,'lower':lo,'upper':hi},
                  'factor_interval':(lower,upper),'effective_rate_interval':(rate*lower,rate*upper),
                  'sign':sign,'comparison_scope':'point diagnostic only; no global comparison admission'}
    elif kind == 'cojump_counterexample':
        require(set(spec)=={'id','kind','x','increment','intensity'}, 'DIAGNOSTIC_INPUT')
        x,inc,rate=scalar(spec['x']),scalar(spec['increment']),scalar(spec['intensity'])
        require(abs(x)<=4 and 0<inc<=4 and 0<rate<=4, 'DIAGNOSTIC_DOMAIN')
        before=x*x;single=(x+inc)**2;joint=(x+2*inc)**2
        actual=rate*(joint-before);marginal=2*rate*(single-before)
        evidence={'value_before':before,'one_channel_value':single,'joint_event_value':joint,
                  'joint_generator':actual,'marginal_sum_generator':marginal,
                  'generator_error':actual-marginal,'required_error':2*rate*inc*inc,
                  'joint_net_variance':rate*(joint-before)**2,
                  'naive_channel_net_variance':2*rate*(single-before)**2,
                  'classification':'MARGINAL_ONLY_MODEL_REJECTED'}
    elif kind in ('support_birth','edge_curvature'):
        expected=({'id','kind','case_id','mark_id','from','to'} if kind=='support_birth' else
                  {'id','kind','case_id','at','direction','root','expected_sign'})
        require(set(spec)==expected and type(case_specs) is list, 'DIAGNOSTIC_INPUT')
        matches=[c for c in case_specs if type(c) is dict and c.get('id')==spec['case_id']]
        require(len(matches)==1, 'DIAGNOSTIC_CASE');case=matches[0]
        r,R,L,z0,beta,epsilon,kappa,model=qualify(case)
        if kind=='support_birth':
            require(type(spec['from']) is list and type(spec['to']) is list, 'DIAGNOSTIC_INPUT')
            a,b=tuple(map(scalar,spec['from'])),tuple(map(scalar,spec['to']))
            require(all(len(v)==4 and min(v)>=0 and sum(v)==1 for v in (a,b)), 'DIAGNOSTIC_SIMPLEX')
            require(type(spec['mark_id']) is str and spec['mark_id'] in model['mark_ids'], 'DIAGNOSTIC_MARK')
            j=model['mark_ids'].index(spec['mark_id']);d=model['net_innovations'][j]
            ra=model['lambda0'][j]+dot(model['lambda_a'][j],a)
            rb=model['lambda0'][j]+dot(model['lambda_a'][j],b)
            require(ra==0 and rb>0, 'DIAGNOSTIC_BIRTH')
            evidence={'mark_id':spec['mark_id'],'net_innovation':d,'rate_from':ra,'rate_to':rb,
                      'rate_direction':rb-ra,'jump_mean_direction':(rb-ra)*d,
                      'jump_variance_direction':(rb-ra)*d*d,
                      'scope':'exact affine intensity derivative on this directed segment'}
        else:
            require(type(spec['at']) is list and type(spec['direction']) is list, 'DIAGNOSTIC_INPUT')
            a,direction=tuple(map(scalar,spec['at'])),tuple(map(scalar,spec['direction']))
            require(len(a)==len(direction)==4 and min(a)>=0 and sum(a)==1 and sum(direction)==0,
                    'DIAGNOSTIC_SIMPLEX')
            require(min(a[i]+direction[i] for i in range(4))>=0, 'DIAGNOSTIC_SIMPLEX')
            z=tuple(z0[j]+dot(L[j],a) for j in range(len(L)))
            rad=1+dot(z,z)+model['variance0']+dot(model['variance_a'],a)
            s=scalar(spec['root'])
            require(s>=1 and s*s==rad and (s*(1<<BITS)).denominator==1, 'DIAGNOSTIC_ROOT')
            g=tuple(2*sum((L[j][i]*z[j] for j in range(len(L))),Q(0))+model['variance_a'][i]
                    for i in range(4))
            Ld=tuple(dot(row,direction) for row in L)
            quadratic=dot(direction,tuple(dot(row,direction) for row in R))
            gd=dot(g,direction)
            second=-quadratic-beta*dot(Ld,Ld)/s+beta*gd*gd/(4*s*s*s)
            sign='POSITIVE' if second>0 else 'NEGATIVE' if second<0 else 'ZERO'
            require(sign==spec['expected_sign'] and type(spec['expected_sign']) is str, 'DIAGNOSTIC_CLASS')
            evidence={'radicand':rad,'exact_root':s,'direction_R_direction':quadratic,
                      'L_direction_squared':dot(Ld,Ld),'gq_dot_direction':gd,
                      'second_directional_derivative':second,'sign':sign,
                      'scope':'fixed critic, control-independent beta, one-sided feasible edge'}
    else:
        raise ValueError('DIAGNOSTIC_KIND')
    return wire({'type':'diagnostic','id':spec['id'],'input':spec,'case_spec':case,
                 'evidence':evidence,'root_constructions':roots})


def produce_diagnostics(specs, case_specs, emit, *, deadline_ns):
    require(type(specs) is list and 1<=len(specs)<=16, 'DIAGNOSTIC_COUNT')
    ids=[];roots=0
    for spec in specs:
        require(type(deadline_ns) is int and time.monotonic_ns()<deadline_ns, 'DIAGNOSTIC_DEADLINE')
        row=diagnostic(spec,case_specs)
        require(row['id'] not in ids, 'DIAGNOSTIC_ID')
        emit(row);ids.append(row['id']);roots+=row['root_constructions']
    return {'ids':ids,'records':len(ids),'root_constructions':roots,'actual_scope':'finite exact algebra'}
