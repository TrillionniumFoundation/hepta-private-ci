"""Whole saved DAG audit, endpoint squares only; no producer or root solver."""
from fractions import Fraction as Q
import dgr_words as W

PROFILE='ndu.dynamic-share.real-conditional-gradient.v1'
BOX=(Q(-1,16),Q(1)); WIDTH=Q(17,16)


def graph_shape(graph):
    W.check(type(graph) is dict and set(graph)=={'schema','nodes','laws','root','origin'}
            and graph['schema']==PROFILE+'.own-dag','Exact input graph schema')
    nodes,laws=graph['nodes'],graph['laws']
    W.check(type(nodes) is tuple and 1<=len(nodes)<=425 and type(laws) is dict and 1<=len(laws)<=11,
            'Bounded finite graph')
    origin=graph['origin']
    W.check(type(origin) is dict and origin.get('hard_values_held_fixed') is True
            and origin.get('selected_actions_held_fixed') is True
            and origin.get('external_mu')==(Q(1,2),Q(1,2)), 'Conditional fixed-task origin semantics')
    depths={};edges=0;used=set();risk_nodes=0;initial_nodes=0
    for node in nodes:
        W.check(type(node) is dict and type(node.get('id')) is str and 1<=len(node['id'])<=512
                and node['id'] not in depths,'Unique complete finite node')
        kind=node.get('kind');fields={'id','kind','role','offset'}
        if kind=='risk':fields|={'children','law','gamma','inside_fee'}
        elif kind=='add_cost':fields|={'children'}
        else:W.check(kind=='leaf','Registered saved node type')
        W.check(set(node)==fields and type(node['offset']) is Q,'Complete exact paid operator')
        children=() if kind=='leaf' else node['children']
        W.check(type(children) is tuple and all(type(c) is str and c in depths for c in children),
                'Independent topological order, no missing child')
        if kind=='leaf':W.check(node['role']=='hard_stop','Fixed hard Stop')
        elif kind=='add_cost':W.check(node['role'] in ('reset','root_prefix') and len(children)==1
                                      and node['offset']<=0,'Undiscounted reset/prefix fee')
        else:
            risk_nodes+=1;W.check(risk_nodes<=11,'Independent maximum complete risk-operator count')
            W.check(node['role'] in ('flow','initial') and node['law'] in laws
                    and type(node['gamma']) is Q and type(node['inside_fee']) is Q,'Complete risk law')
            law=laws[node['law']]
            W.check(type(law) is dict and set(law)=={'p','h','beta','source_identity'}
                    and type(law['source_identity']) is str and type(law['p']) is tuple
                    and len(law['p'])==len(children) and all(type(p) is Q and p>0 for p in law['p'])
                    and sum(law['p'],Q(0))==1,'Normalized complete positive conditional law')
            if node['role']=='initial':
                initial_nodes+=1
                W.equal((law['p'],law['h'],law['beta'],node['gamma'],node['inside_fee'],node['offset']),
                        ((Q(1,2),Q(1,2)),Q(1,2),Q(1,4),Q(1),Q(0),Q(0)),'Fixed external task risk')
            else:
                W.check(len(children)==16 and (law['h'],law['beta'],node['gamma'])==(Q(1,4),Q(1,2),Q(4,5))
                        and node['inside_fee']>=0 and node['offset']<=0,'Exact original flow clock/cost placement')
            used.add(node['law'])
        depths[node['id']]=0 if not children else 1+max(depths[c] for c in children)
        edges+=len(children)
        W.check(depths[node['id']]<=8 and edges<=6800,'Finite rank/edge budget')
    W.check(used==set(laws) and nodes[-1]['id']==graph['root'] and nodes[-1]['role']=='initial' and initial_nodes==1,
            'All and only registered laws; fixed initial root')
    return {'nodes':len(nodes),'edges':edges,'laws':len(laws),'risk_nodes':risk_nodes,'depth':depths[graph['root']]}


def local_risk(p,x,h,beta,saved):
    W.check(all(BOX[0]<=v[0]<=v[1]<=BOX[1] for v in x),'Whole value box')
    mean=W.sum_intervals(W.scaled(a,b) for a,b in zip(x,p))
    pair=W.sum_intervals(W.scaled(W.squared(W.minus(x[i],x[j])),p[i]*p[j])
                         for i in range(len(x)) for j in range(i+1,len(x)))
    centered=W.sum_intervals(W.scaled(W.squared(W.minus(a,mean)),b) for a,b in zip(x,p))
    cap=W.interval(Q(0),WIDTH*WIDTH/4)
    pair,centered=W.intersection(pair,cap),W.intersection(centered,cap)
    variance=W.interval(min(pair[0],centered[0]),max(pair[1],centered[1]))
    operand=W.plus(W.interval(Q(1)),W.scaled(variance,1/h))
    W.check(type(saved) is dict and 'sigma' in saved,'Complete saved local root witness')
    sigma=saved['sigma'];W.square_bracket(sigma,operand,'Whole-child risk')
    value=W.minus(mean,W.scaled(W.minus(sigma,W.interval(Q(1))),h*beta))
    value=W.intersection(value,W.interval(min(a[0] for a in x),max(a[1] for a in x)))
    q,g=[],[]
    for weight,a in zip(p,x):
        difference=W.minus(a,mean)
        seed=W.scaled(W.minus(W.interval(Q(1)),W.scaled(W.divide(difference,sigma),beta)),weight)
        seed=W.intersection(seed,W.interval(weight*(1-beta*WIDTH),weight*(1+beta*WIDTH)))
        W.check(seed[0]>0,'Positive-box value derivative')
        q.append(seed)
        g.append(W.minus(a,W.scaled(W.divide(W.squared(difference),sigma),beta/2)))
    total=W.sum_intervals(q);W.check(total[0]<=1<=total[1],'Cash-additive seed sum')
    expected={'p':p,'children':tuple(x),'h':h,'beta':beta,'mean':mean,
        'centered_variance':centered,'pairwise_variance':pair,'variance':variance,'radicand':operand,
        'sigma':sigma,'value':value,'q':tuple(q),'g':tuple(g),'full_child_intervals_used':True,
        'gauge':'v-beta*(v-mean)^2/(2*sigma); simplex tangent only','actual_primitive_error_qualified':False}
    W.equal(saved,expected,'All saved local risk/gradient fields')
    return expected


def forward(graph,saved):
    counts=graph_shape(graph);values={};local={};records=[]
    W.check(type(saved) is dict and type(saved.get('local')) is dict,'Full saved primal')
    for node in graph['nodes']:
        key=node['id'];kind=node['kind']
        if kind=='leaf':value=W.interval(node['offset'])
        elif kind=='add_cost':value=W.plus(values[node['children'][0]],W.interval(node['offset']))
        else:
            law=graph['laws'][node['law']]
            item=local_risk(law['p'],tuple(values[c] for c in node['children']),law['h'],law['beta'],saved['local'][key])
            local[key]=item
            value=W.plus(W.scaled(W.minus(item['value'],W.interval(node['inside_fee'])),node['gamma']),W.interval(node['offset']))
        W.check(BOX[0]<=value[0]<=value[1]<=BOX[1],'Full paid value stays in box')
        values[key]=value;records.append({'id':key,'value':value,'risk':local.get(key)})
    expected={'schema':PROFILE+'.own-dag-forward','graph_pin':W.pin(graph),'value':values[graph['root']],
        'values':values,'local':local,'records':tuple(records),'counts':counts,
        'actual':None,'hard_codec_differentiated':False}
    W.equal(saved,expected,'Complete own-policy forward result')
    return expected


def reverse(graph,primal,saved):
    zero=W.interval(Q(0));bars={n['id']:zero for n in graph['nodes']};bars[graph['root']]=W.interval(Q(1))
    lawbars={key:[zero for _ in law['p']] for key,law in graph['laws'].items()}
    leaves={};trace=[]
    # Each edge contribution is independently reconstructed; a shared owner is
    # only updated by addition, never assignment or averaging.
    for node in reversed(graph['nodes']):
        key=node['id'];incoming=bars[key];contributions=[]
        if node['kind']=='leaf':leaves[key]=incoming
        elif node['kind']=='add_cost':
            child=node['children'][0];bars[child]=W.plus(bars[child],incoming)
            contributions.append((child,incoming))
        else:
            upstream=W.scaled(incoming,node['gamma']);item=primal['local'][key]
            for index,child in enumerate(node['children']):
                contribution=W.times(upstream,item['q'][index])
                bars[child]=W.plus(bars[child],contribution)
                lawbars[node['law']][index]=W.plus(lawbars[node['law']][index],W.times(upstream,item['g'][index]))
                contributions.append((child,contribution))
        trace.append({'id':key,'incoming_bar':incoming,'child_contributions':tuple(contributions)})
    expected={'schema':PROFILE+'.own-dag-reverse','graph_pin':W.pin(graph),'primal_pin':W.pin(primal),
        'node_bar':bars,'probability_bar':{k:tuple(v) for k,v in lawbars.items()},
        'hard_value_bar_diagnostic':leaves,'trace':tuple(trace),'counts':primal['counts'],
        'sums_shared_nodes_and_laws':True,'fixed_hard_parameter_gradient':0,
        'actual_primitive_error_bound':None,'actual':None}
    W.equal(saved,expected,'Every complete accumulated reverse edge')
    return expected


def directional(graph,directions,saved):
    W.check(set(directions)==set(graph['laws']) and type(saved) is dict and type(saved.get('trace')) is tuple
            and len(saved['trace'])==len(graph['nodes']),'Whole independent directional trace')
    values={};slopes={};trace=[]
    for node,old in zip(graph['nodes'],saved['trace']):
        key=node['id'];W.check(old.get('id')==key,'Exact independent JVP node order')
        if node['kind']=='leaf':value=W.interval(node['offset']);slope=W.interval(Q(0));record=None
        elif node['kind']=='add_cost':
            value=W.plus(values[node['children'][0]],W.interval(node['offset']));slope=slopes[node['children'][0]];record=None
        else:
            law=graph['laws'][node['law']];p=law['p'];dp=directions[node['law']]
            W.check(type(dp) is tuple and len(dp)==len(p) and all(type(a) is Q for a in dp)
                    and sum(dp,Q(0))==0,'Independent law tangent')
            if node['role']=='initial':W.check(all(a==0 for a in dp),'Fixed mu tangent zero')
            x=tuple(values[c] for c in node['children']);dx=tuple(slopes[c] for c in node['children'])
            m=W.sum_intervals(W.scaled(a,b) for a,b in zip(x,p))
            e2=W.sum_intervals(W.scaled(W.squared(a),b) for a,b in zip(x,p))
            var=W.intersection(W.minus(e2,W.squared(m)),W.interval(Q(0),WIDTH*WIDTH/4))
            sigma=old['raw_moments']['sigma']
            W.square_bracket(sigma,W.plus(W.interval(Q(1)),W.scaled(var,1/law['h'])),'Independent raw-moment JVP')
            dm=W.sum_intervals(W.plus(W.scaled(a,d),W.scaled(da,b)) for a,da,b,d in zip(x,dx,p,dp))
            de2=W.sum_intervals(W.plus(W.scaled(W.squared(a),d),W.scaled(W.times(a,da),2*b))
                                for a,da,b,d in zip(x,dx,p,dp))
            dv=W.minus(de2,W.scaled(W.times(m,dm),Q(2)))
            dg=W.minus(dm,W.scaled(W.divide(dv,sigma),law['beta']/2))
            risk=W.minus(m,W.scaled(W.minus(sigma,W.interval(Q(1))),law['h']*law['beta']))
            risk=W.intersection(risk,W.interval(min(a[0] for a in x),max(a[1] for a in x)))
            value=W.plus(W.scaled(W.minus(risk,W.interval(node['inside_fee'])),node['gamma']),W.interval(node['offset']))
            slope=W.scaled(dg,node['gamma'])
            record={'mean':m,'second':e2,'variance':var,'sigma':sigma,'dm':dm,'dsecond':de2,'dvariance':dv}
        W.check(BOX[0]<=value[0]<=value[1]<=BOX[1],'Independent JVP value box')
        values[key]=value;slopes[key]=slope
        trace.append({'id':key,'value':value,'direction':slope,'raw_moments':record})
    expected={'schema':PROFILE+'.raw-moment-jvp','value':values[graph['root']],
        'direction':slopes[graph['root']],'trace':tuple(trace),'uses_q_or_g':False,
        'whole_model_JVP_qualified':False,'actual':None}
    W.equal(saved,expected,'Complete independent directional recurrence')
    return expected
