"""Finite own-policy DAG. A shared child or law receives the SUM of cotangents.

This module has no max/argmax operation and does not reconstruct a live tape.
Nodes are supplied children-first, with complete exact fixed costs and laws.
"""
from fractions import Fraction as F
import dg_interval as I
import dg_risk as R
import dg_contract as C
import dg_wire as W


def validate(graph):
    C.need(type(graph) is dict and set(graph)=={'schema','nodes','laws','root','origin'}
           and graph['schema']==C.PROFILE+'.own-dag', 'Exact conditional DAG interface')
    nodes,laws=graph['nodes'],graph['laws']
    C.need(type(nodes) is tuple and 1<=len(nodes)<=C.MAX_NODES
           and type(laws) is dict and 1<=len(laws)<=C.MAX_LAWS, 'Finite full graph/law caps')
    C.need(type(graph['origin']) is dict and graph['origin'].get('hard_values_held_fixed') is True
           and graph['origin'].get('selected_actions_held_fixed') is True
           and graph['origin'].get('external_mu')==C.MU, 'Explicit conditional and fixed-task semantics')
    used=set(); ids=set(); edges=0; depth={}; risk_nodes=0; initial_nodes=0
    for node in nodes:
        C.need(type(node) is dict and type(node.get('id')) is str and 1<=len(node['id'])<=512
               and node['id'] not in ids, 'Unique complete node identity')
        kind=node.get('kind')
        expected={'id','kind','role','offset'}
        if kind=='add_cost':expected|={'children'}
        elif kind=='risk':expected|={'children','law','gamma','inside_fee'}
        else:C.need(kind=='leaf','Registered finite operator')
        C.need(set(node)==expected and type(node['offset']) is F, 'Exact original operator fields')
        kids=() if kind=='leaf' else node['children']
        C.need(type(kids) is tuple and all(type(x) is str and x in ids for x in kids),
               'All children precede their parent; sharing is permitted')
        if kind=='leaf':
            C.need(node['role']=='hard_stop','Fixed same-node hard Stop endpoint')
        elif kind=='add_cost':
            C.need(node['role'] in ('reset','root_prefix') and len(kids)==1 and node['offset']<=0,
                   'One undiscounted reset/prefix edge; no refund')
        else:
            risk_nodes+=1
            C.need(risk_nodes<=C.MAX_RISK_NODES,'At most ten flow operators and one initial operator')
            C.need(node['role'] in ('flow','initial') and node['law'] in laws
                   and type(node['gamma']) is F and type(node['inside_fee']) is F,
                   'Original conditional risk law and fixed exact fees')
            law=laws[node['law']]; p=law['p']
            C.need(type(law) is dict and set(law)=={'p','h','beta','source_identity'}
                   and type(law['source_identity']) is str and type(p) is tuple
                   and len(kids)==len(p), 'Complete law and ordered successors')
            if node['role']=='initial':
                initial_nodes+=1
                C.need(tuple(p)==C.MU and law['h']==C.INITIAL_H and law['beta']==C.INITIAL_BETA
                       and node['gamma']==1 and node['inside_fee']==0 and node['offset']==0,
                       'Fixed external mu initial risk, not learned request reweighting')
            else:
                C.need(len(p)==16 and law['h']==C.H and law['beta']==C.BETA
                       and node['gamma']==C.GAMMA and node['inside_fee']>=0 and node['offset']<=0,
                       'Original flow discount/inside tariff/outside entry+decision tariff')
            used.add(node['law'])
        ids.add(node['id']);edges+=len(kids)
        depth[node['id']]=0 if not kids else 1+max(depth[c] for c in kids)
        C.need(depth[node['id']]<=8 and edges<=C.MAX_EDGES,'Finite rank and total edges')
    C.need(graph['root'] in ids and used==set(laws),'Exact root and no unregistered/unused law')
    C.need(nodes[-1]['id']==graph['root'] and nodes[-1]['role']=='initial' and initial_nodes==1,
           'One final fixed-task risk node')
    return {'nodes':len(nodes),'edges':edges,'laws':len(laws),'risk_nodes':risk_nodes,'depth':depth[graph['root']]}


def forward(graph):
    counts=validate(graph); values={}; local={}; records=[]
    for node in graph['nodes']:
        key=node['id'];kind=node['kind']
        if kind=='leaf': value=I.iv(node['offset'])
        elif kind=='add_cost':value=I.add(values[node['children'][0]],I.iv(node['offset']))
        else:
            law=graph['laws'][node['law']]
            item=R.evaluate(law['p'],[values[c] for c in node['children']],law['h'],law['beta'])
            local[key]=item
            value=I.add(I.scale(I.sub(item['value'],I.iv(node['inside_fee'])),node['gamma']),I.iv(node['offset']))
        C.need(C.K[0]<=value[0]<=value[1]<=C.K[1], 'Complete interval inside K; no silent clipping of a cost edge')
        values[key]=value
        records.append({'id':key,'value':value,'risk':local.get(key)})
    return {'schema':C.PROFILE+'.own-dag-forward','graph_pin':W.fingerprint(graph),'value':values[graph['root']],
            'values':values,'local':local,'records':tuple(records),'counts':counts,
            'actual':None,'hard_codec_differentiated':False}


def reverse(graph, primal):
    counts=validate(graph)
    C.need(primal['schema']==C.PROFILE+'.own-dag-forward' and primal['graph_pin']==W.fingerprint(graph)
           and set(primal['values'])=={n['id'] for n in graph['nodes']},
           'Complete same-graph forward result')
    zero=I.iv(F(0)); bars={n['id']:zero for n in graph['nodes']};bars[graph['root']]=I.iv(F(1))
    pbar={name:[zero for _ in law['p']] for name,law in graph['laws'].items()}
    leaf={};trace=[]
    for node in reversed(graph['nodes']):
        key=node['id']; seed=bars[key]; edges=[]
        if node['kind']=='leaf':leaf[key]=seed
        elif node['kind']=='add_cost':
            child=node['children'][0];bars[child]=I.add(bars[child],seed)
            edges.append((child,seed))
        else:
            item=primal['local'][key]; upstream=I.scale(seed,node['gamma'])
            for i,child in enumerate(node['children']):
                child_seed=I.mul(upstream,item['q'][i]);bars[child]=I.add(bars[child],child_seed)
                pbar[node['law']][i]=I.add(pbar[node['law']][i],I.mul(upstream,item['g'][i]))
                edges.append((child,child_seed))
        trace.append({'id':key,'incoming_bar':seed,'child_contributions':tuple(edges)})
    return {'schema':C.PROFILE+'.own-dag-reverse','graph_pin':W.fingerprint(graph),'primal_pin':W.fingerprint(primal),'node_bar':bars,
            'probability_bar':{k:tuple(v) for k,v in pbar.items()},'hard_value_bar_diagnostic':leaf,
            'trace':tuple(trace),'counts':counts,'sums_shared_nodes_and_laws':True,
            'fixed_hard_parameter_gradient':0,'actual_primitive_error_bound':None,'actual':None}
