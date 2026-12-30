"""Independent rational verification of saved finite Bellman analyses.

Does not import finite_control, a square-root algorithm, a model or a codec.
Saved square-root endpoints are checked by exact squared inequalities; the
bounded-simplex maximizer is checked by pairwise exchange optimality.
"""
from fractions import Fraction as F


def exact(left, right):
    if type(left) is not type(right):
        return False
    if type(left) is dict:
        return set(left)==set(right) and all(exact(left[k],right[k]) for k in left)
    if type(left) in (tuple,list):
        return len(left)==len(right) and all(exact(a,b) for a,b in zip(left,right))
    return left==right


class Checks:
    def __init__(self):
        self.count = 0

    def __call__(self, condition, message):
        self.count += 1
        if not condition:
            raise ValueError(message)


def fields(c, value, names, label):
    c(type(value) is dict and set(value) == set(names), label)


def interval(c, value):
    c(type(value) is tuple and len(value) == 2
      and all(type(x) is F and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 8192 for x in value)
      and F(-1,16) <= value[0] <= value[1] <= 1, 'Complete rational interval in K')
    return value


def point(c, saved, ps, xs, h, beta):
    fields(c, saved, ('p','values','h','beta','mean','variance','radical','square_root','value'), 'Whole risk point')
    c(saved['p'] == ps and saved['values'] == xs and saved['h'] == h and saved['beta'] == beta,
      'Risk point joins its own supplied law and successors')
    c(len(ps) == len(xs) and len(ps) in (2,16) and all(type(p) is F and p > 0 for p in ps)
      and sum(ps) == 1 and all(type(x) is F and F(-1,16) <= x <= 1 for x in xs), 'Exact finite risk inputs')
    m = sum(ps[i] * xs[i] for i in range(len(ps)))
    second = sum(ps[i] * xs[i] * xs[i] for i in range(len(ps)))
    variance = second - m*m
    r = 1 + variance/h
    c(variance >= 0 and saved['mean'] == m and saved['variance'] == variance and saved['radical'] == r,
      'Independent raw-second-moment calculation')
    bounds = saved['square_root']
    c(type(bounds) is tuple and len(bounds) == 2 and all(type(x) is F for x in bounds), 'Two rational root endpoints')
    a,b = bounds
    c(0 <= a <= b and a*a <= r <= b*b and b-a <= F(1,1<<128)
      and (a*(1<<128)).denominator == (b*(1<<128)).denominator == 1,
      'Exact outward dyadic root witness, without invoking a root constructor')
    want = (m-h*beta*(b-1), m-h*beta*(a-1))
    c(saved['value'] == want, 'Correct reversed endpoints for negative square-root coefficient')
    c(exact(saved,{'p':ps,'values':xs,'h':h,'beta':beta,'mean':m,'variance':variance,
                  'radical':r,'square_root':bounds,'value':want}),
      'Every risk field has its exact type; bool/int are not Fraction aliases')
    return want


def risk(c, saved, ps, boxes, h, beta):
    fields(c, saved, ('children','low_point','high_point','value','monotonicity_domain'), 'Whole box risk')
    for box in boxes:
        interval(c, box)
    c(saved['children'] == boxes and saved['monotonicity_domain'] == (F(-1,16),F(1)), 'Complete child boxes and domain')
    lo = point(c, saved['low_point'], ps, tuple(b[0] for b in boxes), h, beta)[0]
    hi = point(c, saved['high_point'], ps, tuple(b[1] for b in boxes), h, beta)[1]
    c(saved['value'] == (lo,hi), 'Monotone outward box endpoints')
    c(exact(saved['children'],boxes) and exact(saved['monotonicity_domain'],(F(-1,16),F(1))),
      'Exact types of complete box inputs')
    return interval(c, saved['value'])


def graph_check(c, graph):
    fields(c, graph, ('schema','nodes','roots','prefix_costs','policy','case'), 'Whole fixed graph')
    c(graph['schema'] == 'ndu.finite-bellman.input.v1', 'Input identity')
    nodes = graph['nodes']; c(type(nodes) is dict and 2 <= len(nodes) <= 422, 'Complete finite node set')
    c(type(graph['roots']) is tuple and len(graph['roots']) == len(set(graph['roots'])) == 2
      and all(k in nodes for k in graph['roots']), 'Two fixed roots')
    c(type(graph['prefix_costs']) is tuple and len(graph['prefix_costs']) == 2
      and all(type(x) is F and 0 <= x <= F(1,16) for x in graph['prefix_costs']), 'Exact prefix costs')
    c(type(graph['policy']) is dict and set(graph['policy']) == set(nodes), 'Complete policy')
    order = {k:i for i,k in enumerate(nodes)}
    for key,node in nodes.items():
        fields(c, node, ('hard','emit','decision','entry','features','actions'), 'Whole node')
        c(type(node['hard']) is F and 0 <= node['hard'] <= 1
          and type(node['emit']) is F and 0 <= node['emit'] <= F(1,16)
          and all(type(node[x]) is F and node[x] in (F(0), F(1,2000)) for x in ('decision','entry')), 'Actual tariffs')
        c(type(node['features']) is tuple and len(node['features']) == 9
          and all(type(x) is F for x in node['features']), 'Complete nine-coordinate state')
        acts = node['actions']; c(type(acts) is dict and 'stop' in acts and acts['stop'] == {}, 'Legal Stop')
        c(tuple(acts) == tuple(a for a in ('stop','flow:U','flow:TA','flow:IV','reset') if a in acts)
          and graph['policy'][key] in acts, 'All legal actions, no hidden extras')
        for name,spec in acts.items():
            if name == 'stop':
                continue
            if name == 'reset':
                fields(c,spec,('child',),'Reset schema'); kids=(spec['child'],)
            else:
                fields(c,spec,('children','probabilities','fee'),'Flow schema'); kids=spec['children'];ps=spec['probabilities']
                c(type(kids) is tuple and len(kids)==len(set(kids))==16, 'All distinct atom children')
                c(type(ps) is tuple and len(ps)==16 and all(type(p) is F and p>0 for p in ps)
                  and sum(ps)==1 and type(spec['fee']) is F and 0<=spec['fee']<=F(1,16), 'Flow law and cost')
            c(all(k in nodes and order[k]>order[key] for k in kids), 'No cycle, missing child or backward rank')
    return nodes


def evaluation(c, graph, saved, mode, policy):
    fields(c,saved,('values','actions','root_values_after_prefix','initial'),'Complete evaluation')
    nodes=graph['nodes']; c(set(saved['values'])==set(saved['actions'])==set(nodes), 'No selected-only graph')
    checked={}
    for key in reversed(tuple(nodes)):
        n=nodes[key];qs=saved['actions'][key]
        c(type(qs) is dict and set(qs)==set(n['actions']), 'All actions use this evaluation table')
        for a,spec in n['actions'].items():
            q=qs[a];fields(c,q,('value','risk','children'),'Whole action backup')
            if a=='stop':
                v=n['hard']-n['emit']-n['decision']; want=(v,v); kids=()
                c(q['risk'] is None,'No Stop risk')
            elif a=='reset':
                kids=(spec['child'],);lo,hi=checked[kids[0]]
                want=(lo-F(1,2000)-n['decision'],hi-F(1,2000)-n['decision'])
                c(q['risk'] is None,'No reset risk, entry or discount')
            else:
                kids=spec['children'];boxes=tuple(checked[k] for k in kids)
                lo,hi=risk(c,q['risk'],spec['probabilities'],boxes,F(1,4),F(1,2))
                want=(F(4,5)*(lo-spec['fee'])-n['entry']-n['decision'],
                      F(4,5)*(hi-spec['fee'])-n['entry']-n['decision'])
            c(exact(q['children'],kids) and exact(q['value'],want),'Exact typed same-table child join and tariffs')
            interval(c,q['value'])
        if mode=='policy':
            want=qs[policy[key]]['value']
        else:
            lows=[x['value'][0] for x in qs.values()];highs=[x['value'][1] for x in qs.values()]
            want=((min(lows) if mode=='whole' else max(lows)),max(highs))
        c(exact(saved['values'][key],want),'Correct typed node aggregation')
        checked[key]=interval(c,want)
    roots=tuple(tuple(x-fee for x in checked[k]) for k,fee in zip(graph['roots'],graph['prefix_costs']))
    c(exact(saved['root_values_after_prefix'],roots),'Same typed prefix once, after root value')
    risk(c,saved['initial'],(F(1,2),F(1,2)),roots,F(1,2),F(1,4))
    return checked


def lp_check(c, saved, ps, errors):
    fields(c,saved,('p','errors','lower','upper','weights','value'),'Whole bounded-simplex LP')
    lo=tuple(F(15,32)*p for p in ps);hi=tuple(min(F(1),F(49,32)*p) for p in ps)
    w=saved['weights']
    c(exact(saved['p'],ps) and exact(saved['errors'],errors) and exact(saved['lower'],lo) and exact(saved['upper'],hi),
      'Frozen derivative box, no renormalized edge maxima')
    c(type(w) is tuple and len(w)==16 and all(type(x) is F for x in w)
      and all(lo[i]<=w[i]<=hi[i] for i in range(16)) and sum(w)==1,'Feasible full probability weights')
    c(all(not(errors[i]>errors[j] and w[i]<hi[i] and w[j]>lo[j])
          for i in range(16) for j in range(16)), 'No improving mass exchange: exact LP optimum')
    value=sum(w[i]*errors[i] for i in range(16))
    c(exact(saved['value'],value) and value<=max(errors),'Exact typed LP objective')
    return value


def verify(graph,result):
    c=Checks();nodes=graph_check(c,graph)
    fields(c,result,('schema','case','whole_policy_domain','own','optimal','residuals_from_all_own_children',
        'continuation_bounds','node_error_bounds','propagated_initial_upper','direct_initial_upper',
        'initial_gap_interval','interval_safe_policy','strict_local_changes','improved','feature_aliases',
        'full_graph_optimum_is_offline','continuous_parameter_optimum_claimed',
        'linear_actor_representability_claimed','real_media_run_claimed'),'Whole saved analysis')
    c(result['schema']=='ndu.finite-bellman.analysis.v1' and result['case']==graph['case'],'Analysis identity')
    evaluation(c,graph,result['whole_policy_domain'],'whole',None)
    own=evaluation(c,graph,result['own'],'policy',graph['policy'])
    optimum=evaluation(c,graph,result['optimal'],'optimal',None)
    for name in ('residuals_from_all_own_children','continuation_bounds','node_error_bounds'):
        c(type(result[name]) is dict and set(result[name])==set(nodes),'Full residual graph '+name)
    errors={}
    for key in reversed(tuple(nodes)):
        qs=result['own']['actions'][key]
        residual=(max(F(0),max(q['value'][0] for q in qs.values())-own[key][1]),
                  max(q['value'][1] for q in qs.values())-own[key][0])
        c(residual[1]>=0 and exact(result['residuals_from_all_own_children'][key],residual),
          'Bellman residual exclusively on the same own-policy children')
        edges=result['continuation_bounds'][key]
        c(type(edges) is dict and set(edges)==set(nodes[key]['actions']), 'Every unselected action retained')
        values=[]
        for action,spec in nodes[key]['actions'].items():
            saved=edges[action];fields(c,saved,('value','lp'),'Continuation branch')
            if action=='stop':
                value=F(0);c(saved['lp'] is None,'Stop has no LP')
            elif action=='reset':
                value=errors[spec['child']];c(saved['lp'] is None,'Reset coefficient exactly one')
            else:
                value=F(4,5)*lp_check(c,saved['lp'],spec['probabilities'],tuple(errors[k] for k in spec['children']))
            c(exact(saved['value'],value),'Correct typed continuation coefficient')
            values.append(value)
        errors[key]=residual[1]+max(values)
        c(exact(result['node_error_bounds'][key],errors[key]) and errors[key]>=0,'Full finite DAG error recursion')
    root_errors=[errors[k] for k in graph['roots']]
    bound=(81*max(root_errors)+47*min(root_errors))/128
    uo,up=result['optimal']['initial']['value'],result['own']['initial']['value']
    direct=max(F(0),uo[1]-up[0]);gap=(max(F(0),uo[0]-up[1]),min(bound,direct))
    c(exact(result['propagated_initial_upper'],bound) and exact(result['direct_initial_upper'],direct)
      and exact(result['initial_gap_interval'],gap) and gap[0]<=gap[1], 'Complete typed global initial gap')
    policy=dict(graph['policy']);changed=[]
    for key,node in nodes.items():
        qs=result['own']['actions'][key]
        best=next(iter(node['actions']))
        for action in tuple(node['actions'])[1:]:
            if qs[action]['value'][0]>qs[best]['value'][0]:
                best=action
        if qs[best]['value'][0]>own[key][1]:
            policy[key]=best;changed.append(key)
    c(exact(result['interval_safe_policy'],policy) and exact(result['strict_local_changes'],tuple(changed)),
      'Only strict same-own-child improvements; old action retained on overlap/ties')
    improved=evaluation(c,graph,result['improved'],'policy',policy)
    c(all(improved[k][1]>=own[k][0] for k in nodes), 'Improvement intervals consistent with monotonicity')
    groups={}
    for key,node in nodes.items():
        groups.setdefault((node['features'],tuple(node['actions'])),[]).append(key)
    aliases=[]
    for keys in groups.values():
        if len(keys)<2:
            continue
        regrets={}
        for a in nodes[keys[0]]['actions']:
            lower=max(max(F(0),optimum[k][0]-result['optimal']['actions'][k][a]['value'][1]) for k in keys)
            upper=max(optimum[k][1]-result['optimal']['actions'][k][a]['value'][0] for k in keys)
            regrets[a]=(lower,upper)
        eta=(min(v[0] for v in regrets.values()),min(v[1] for v in regrets.values()))
        aliases.append({'nodes':tuple(keys),'regrets':regrets,'eta':eta,'strict_no_common_optimal_action':eta[0]>0})
    c(exact(result['feature_aliases'],tuple(aliases)),'Complete typed feature/mask alias partition and action regrets')
    c(result['full_graph_optimum_is_offline'] is True
      and result['continuous_parameter_optimum_claimed'] is False
      and result['linear_actor_representability_claimed'] is False
      and result['real_media_run_claimed'] is False,'Exact scope of finite offline result')
    return {'passed':True,'relations':c.count,'nodes':len(nodes),'case':graph['case'],
            'all_action_own_child_residual':True,'complete_K_domain_checked':True,
            'initial_gap_interval':gap,'strict_local_changes':tuple(changed),
            'alias_groups_with_positive_lower_gap':sum(x['eta'][0]>0 for x in aliases)}
