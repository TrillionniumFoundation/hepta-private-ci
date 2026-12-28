"""Source/owner/row/terminal/fee bindings using saved words, not new inference."""
from fractions import Fraction
import hashlib
import math
import struct
import protocol as P
from records import Vector, json_bytes, encode

def word_bytes(values):
    return b''.join(struct.pack('<d',x) for x in values)

def word_equal(a,b):
    return word_bytes(a)==word_bytes(b)

def owner_pin(theta):
    theta=tuple(theta)
    if len(theta)!=115 or any(type(x) is not float or not math.isfinite(x) or abs(x)>P.BOX for x in theta):
        raise ValueError('Complete finite original 115-word owner in the fixed box')
    raw=word_bytes(theta)
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def value_pin(value):
    encoded,raw=encode(value,[])
    data=json_bytes(encoded)+raw
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def paths():
    return ('',)+tuple(p for a in range(4) for p in
                       (str(a),)+(tuple(str(a)+str(b) for b in range(4))))

def path_tags():
    return ('S',)+tuple(p for a in range(4) for p in
                        (str(a)+'S',)+(tuple(str(a)+str(b) for b in range(4))))

def admit_graph(row,theta,arm,graph):
    pin=owner_pin(theta)
    if graph['row_id']!=row['row_id'] or graph['arm']!=arm or graph['warmup_n']!=row['warmup_n']:
        raise ValueError('Forward row/arm/input identity')
    nodes=graph['nodes'];w=graph['words'].values
    if len(nodes)!=21 or tuple(m[0] for m in nodes)!=paths() or len(w)!=576:
        raise ValueError('Complete original DFS H2 graph')
    if any(type(x) is not float or not math.isfinite(x) for x in w):
        raise ValueError('Nonfinite forward words')
    by_path={m[0]:m for m in nodes}
    cursor=0;fixed=[]
    for path,remaining,n,d,payload,offset,length in nodes:
        if remaining!=2-len(path) or offset!=cursor or length!=(96 if remaining else 6):
            raise ValueError('Forward offset/layout/remaining mismatch')
        if type(n) is not int or type(d) is not int or d<=0 or not 0<=Fraction(n,d)<=1:
            raise ValueError('Exact hard-quality descriptor')
        if len(bytes.fromhex(payload))!=4:
            raise ValueError('Four original hard bytes')
        if not word_equal((w[offset+5],),(float(Fraction(n,d)),)):
            raise ValueError('Hard gross word does not match its exact descriptor')
        raw=tuple(w[offset:offset+4])
        if path=='':
            if not word_equal(raw,row['raw'].values):
                raise ValueError('Actual root raw input changed')
        else:
            parent=by_path[path[:-1]];po=parent[5];mode=int(path[-1])
            expected=list(w[po:po+4]);expected[mode]=(expected[mode]+row['input'].values[mode])/2.0
            if not word_equal(raw,expected):
                raise ValueError('Selected raw carry differs from original refinement')
        if remaining:
            if any(not 0.0<x<1.0 for x in w[offset+33:offset+38]):
                raise ValueError('Open sigmoid support')
            if any(not 0.0<x<=1.0 for x in w[offset+48:offset+58]):
                raise ValueError('Positive original prior/posterior')
            if arm=='coarse' and any(x!=0.0 for x in w[offset+10:offset+14]):
                raise ValueError('Coarse residual slots must remain zero')
        fixed.append((path,remaining,n,d,payload,Vector(raw)))
        cursor+=length
    if cursor!=576 or not word_equal((graph['value'],),(w[4],)):
        raise ValueError('Root original value binding')
    expected_net=graph['value']-row['warmup_n']*P.PRICE
    if not word_equal((graph['net_value'],),(expected_net,)):
        raise ValueError('Original root warmup fee placement')
    return {'row_id':row['row_id'],'arm':arm,'owner':pin,
            'terminal_graph':value_pin(tuple(fixed)),'graph_words':value_pin(graph['words'])}

def admit_metrics(row,graph,item):
    if item['row_id']!=row['row_id'] or item['arm']!=graph['arm']:
        raise ValueError('Metrics belong to another forward')
    infos=item['paths'];w=item['path_words'].values
    if len(infos)!=21 or tuple(x[0] for x in infos)!=path_tags() or len(w)!=84:
        raise ValueError('Complete original hard path support/order')
    if any(type(x) is not float or not math.isfinite(x) for x in w):
        raise ValueError('Nonfinite complete original hard path words')
    by_path={m[0]:m for m in graph['nodes']}
    fixed=[]
    for i,(tag,k,c,payload,gross,fee,net) in enumerate(infos):
        node=by_path[tag[:-1] if tag.endswith('S') else tag]
        refinements=len(tag.rstrip('S'))
        actors=1 if tag=='S' else 2
        expected_fee=Fraction(row['warmup_n']+refinements+actors,2000)
        if (k,c)!=(refinements,actors) or payload!=node[4] or gross!=Fraction(node[2],node[3]):
            raise ValueError('Path termination/actor count/hard original mismatch')
        if fee!=expected_fee or net!=gross-fee:
            raise ValueError('Fixed exact path fee/net changed')
        if not word_equal(w[4*i+2:4*i+4],(float(net),float(gross))) or w[4*i]<=0.0:
            raise ValueError('Original float(exact net) or positive path probability mismatch')
        fixed.append((tag,k,c,payload,gross,fee,net,Vector(w[4*i+2:4*i+4])))
    if item['raw_probability_sum']<=0.0 or not math.isfinite(item['external_hard_net_CE']):
        raise ValueError('Finite original hard CE and positive law mass')
    if not word_equal((item['recursive_training_NDU'],),(graph['net_value'],)):
        raise ValueError('Metrics/forward NDU association')
    return {'row_id':row['row_id'],'terminal_fee_table':value_pin(tuple(fixed)),
            'full_path_words':value_pin(item['path_words'])}

def commit_batch(*,arm,phase,split,theta,row_ids,source_manifest,graph_checks,metric_checks,
                 graph_refs,metric_refs,ndu,ndu_ref,hard,hard_ref,gradient,metric_words):
    if len(row_ids)!=48 or len(set(row_ids))!=48 or len(graph_checks)!=48 or len(metric_checks)!=48:
        raise ValueError('One full unique 48-row batch in the frozen order')
    if tuple(x['row_id'] for x in graph_checks)!=row_ids or tuple(x['row_id'] for x in metric_checks)!=row_ids:
        raise ValueError('Row order differs across original returns')
    pin=owner_pin(theta)
    if any(x['arm']!=arm or x['owner']!=pin for x in graph_checks):
        raise ValueError('Every forward must use this exact current owner')
    if not all(math.isfinite(x['objective']) for x in (ndu,hard)):
        raise ValueError('Finite complete context returns')
    return {'arm':arm,'phase':phase,'split':split,'row_ids':row_ids,
            'source_manifest_sha256':source_manifest,'owner':Vector(tuple(theta)),'owner_pin':pin,
            'terminal_graphs':tuple(x['terminal_graph'] for x in graph_checks),
            'terminal_fee_tables':tuple(x['terminal_fee_table'] for x in metric_checks),
            'row_forwards':tuple(graph_refs),'row_metrics':tuple(metric_refs),
            'ndu_context':ndu_ref,'hard_context':hard_ref,
            'ndu':ndu['objective'],'hard':hard['objective'],
            'ndu_gradient':ndu['gradient'] if gradient else None,
            'hard_gradient':hard['gradient'] if gradient else None,
            'metric_summary_words':Vector(tuple(metric_words)),
            'metric_word_layout':'per row: NDU, hard CE, expected quality, refinements, actors',
            'metric_scope':'original saved binary64 CE, no directed error enclosure'}

def admit_trial(initial,current,trial,proposal,index,expected_rows):
    for key in ('arm','split','row_ids','source_manifest_sha256','terminal_graphs','terminal_fee_tables'):
        if initial[key]!=current[key] or current[key]!=trial[key]:
            raise ValueError('Actual original batch binding mismatch: '+key)
    if current['split']!='train' or current['row_ids']!=expected_rows or len(set(expected_rows))!=48:
        raise ValueError('Validation rows cannot influence candidate acceptance')
    if proposal['status']!='DIRECTION_PROPOSED' or type(index) is not int or index not in (0,1):
        raise ValueError('No stored direction/candidate ordinal')
    if not word_equal(current['owner'].values,proposal['before'].values):
        raise ValueError('Direction was computed at a different owner')
    for name in ('ndu_gradient','hard_gradient'):
        if not word_equal(current[name].values,proposal[name].values):
            raise ValueError('Direction was computed from different complete gradients')
    expected=tuple(x+proposal['steps'].values[index]*d
                   for x,d in zip(proposal['before'].values,proposal['direction'].values))
    if not word_equal(expected,proposal['owners'][index].values) or not word_equal(expected,trial['owner'].values):
        raise ValueError('Actual trial owner is not the saved direction and step result')
    if owner_pin(expected)!=trial['owner_pin'] or word_equal(expected,current['owner'].values):
        raise ValueError('Candidate owner identity/collision')
    return True
