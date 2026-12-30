"""Whole-result independent saved reader. No producer import or root search."""
from fractions import Fraction as Q
import dgr_words as W
import dgr_law as L
import dgr_dag as D

PROFILE='ndu.dynamic-share.real-conditional-gradient.v1'


def exposure(item,saved):
    W.check(type(item) is dict and set(item)=={'id','row','physical_identity','alpha','drives','held_bar','dalpha','ddrives'},
            'Complete exposure input')
    a,d,b,da,dd=(item[k] for k in ('alpha','drives','held_bar','dalpha','ddrives'))
    W.check(type(a) is tuple and type(da) is tuple and len(a)==len(da)==4
            and all(type(x) is Q and x>=0 for x in a) and sum(a,Q(0))==1
            and all(type(x) is Q for x in da) and sum(da,Q(0))==0,'Actual exposure and simplex direction')
    W.check(type(d) is tuple and type(dd) is tuple and len(d)==len(dd)==4
            and all(type(row) is tuple and len(row)==5 and all(type(x) is Q for x in row) for row in d+dd)
            and type(b) is tuple and len(b)==5 and all(type(x) is Q for x in b),'All original five-word drives/cotangents')
    held=tuple(sum((a[m]*d[m][j] for m in range(4)),Q(0)) for j in range(5))
    dh=tuple(sum((da[m]*d[m][j]+a[m]*dd[m][j] for m in range(4)),Q(0)) for j in range(5))
    bd=tuple(tuple(W.interval(a[m]*b[j]) for j in range(5)) for m in range(4))
    ba=tuple(W.interval(sum((b[j]*d[m][j] for j in range(5)),Q(0))) for m in range(4))
    left=sum((x*y for x,y in zip(b,dh)),Q(0))
    right=sum((ba[m][0]*da[m]+sum((bd[m][j][0]*dd[m][j] for j in range(5)),Q(0)) for m in range(4)),Q(0))
    W.check(left==right,'Full20-product plus4-coordinate differential transpose identity')
    W.equal(saved,{'id':item['id'],'forward_real_extension':held,'direction':dh,
        'reverse':{'drive_bar':bd,'alpha_bar':ba,'actual_RN64_mixed_forward_reproduced':False,
                   'derivative_of_RNE_claimed':False},'dual_left':left,'dual_right':W.interval(right),
        'RNE_primal_reproduced':False},'Complete exposure result')


def verify(input_bytes,result_bytes):
    inputs=W.load(input_bytes);result=W.load(result_bytes)
    W.check(type(inputs) is dict and set(inputs)=={'schema','graph','marginal_words','directions','exposures'}
            and inputs['schema']==PROFILE+'.algebra-input','Full saved input schema')
    required={'schema','input_pin','law_records','primal','reverse','law_vjp','directions','exposures',
              'counts','physical_primitives_or_codec_called','source_archive_admitted_here','full_model_gradient_error_bound','actual'}
    W.check(type(result) is dict and set(result)==required and result['schema']==PROFILE+'.algebra-result',
            'Whole finite result, not a selected subset')
    W.equal(result['input_pin'],W.pin(inputs),'Original full input binding')
    graph=inputs['graph'];counts=D.graph_shape(graph)
    flow_ids={n['law'] for n in graph['nodes'] if n['kind']=='risk' and n['role']=='flow'}
    W.check(type(inputs['marginal_words']) is dict and set(inputs['marginal_words'])==flow_ids
            and type(result['law_records']) is dict and set(result['law_records'])==flow_ids
            and type(result['law_vjp']) is dict and set(result['law_vjp'])==flow_ids,'Every actual flow word/law/transpose')
    for key in sorted(flow_ids):
        law=result['law_records'][key];L.verify(law)
        W.equal(law['input_f64le'],inputs['marginal_words'][key],'Actual source marginal words')
        W.equal(law['p'],graph['laws'][key]['p'],'Original full graph atom probabilities')
    primal=D.forward(graph,result['primal']);reverse=D.reverse(graph,primal,result['reverse'])
    for key in sorted(flow_ids):L.verify_transpose(result['law_records'][key],reverse['probability_bar'][key],result['law_vjp'][key])
    W.check(type(inputs['directions']) is tuple and type(result['directions']) is tuple
            and len(inputs['directions'])==len(result['directions'])==4,'Four complete saved directions')
    labels=set()
    for entry,saved in zip(inputs['directions'],result['directions']):
        W.check(type(entry) is dict and set(entry)=={'label','marginal_tangents'}
                and type(entry['label']) is str and 1<=len(entry['label'])<=64 and entry['label'] not in labels
                and set(entry['marginal_tangents'])==flow_ids,'Complete unique direction input')
        labels.add(entry['label'])
        W.check(type(saved) is dict and set(saved)=={'label','law_tangents','independent','comparison'}
                and saved['label']==entry['label'] and set(saved['law_tangents'])==set(graph['laws']),
                'Complete directional output and law coverage')
        for key,law in graph['laws'].items():
            if key in flow_ids:L.verify_direction(result['law_records'][key],entry['marginal_tangents'][key],saved['law_tangents'][key])
            else:W.equal(saved['law_tangents'][key],tuple(Q(0) for _ in law['p']),'Zero fixed initial-measure tangent')
        independent=D.directional(graph,saved['law_tangents'],saved['independent'])
        dot=W.sum_intervals(W.scaled(seed,delta) for key in graph['laws']
                            for seed,delta in zip(reverse['probability_bar'][key],saved['law_tangents'][key]))
        jvp=independent['direction'];overlap=max(dot[0],jvp[0])<=min(dot[1],jvp[1])
        W.check(overlap,'Necessary independent-direction interval overlap')
        W.equal(saved['comparison'],{'reverse_dot':dot,'jvp':jvp,'necessary_overlap':overlap,
            'sufficient_gradient_proof':False,'primitive_FD_or_runtime_qualified':False},'Exact overlap interpretation')
    W.check(type(inputs['exposures']) is tuple and type(result['exposures']) is tuple
            and len(inputs['exposures'])==len(result['exposures'])<=96,'Complete bounded exposure output')
    names=set()
    for item,saved in zip(inputs['exposures'],result['exposures']):
        W.check(type(item.get('id')) is str and item['id'] not in names and type(item.get('row')) is int
                and item['row'] in (0,1) and type(item.get('physical_identity')) is str,'Unique original exposure identity')
        names.add(item['id']);exposure(item,saved)
    W.equal(result['counts'],{'forward_passes':1,'reverse_passes':1,'raw_moment_directional_passes':4,
        'flow_laws':len(flow_ids),'exposure_records':len(inputs['exposures'])},'Complete logical counts')
    W.equal((result['physical_primitives_or_codec_called'],result['source_archive_admitted_here'],
             result['full_model_gradient_error_bound'],result['actual']),(False,False,None,None),'No false runtime qualification')
    return {'schema':PROFILE+'.saved-relations','algebra_relations_passed':True,
        'input_pin':W.pin(inputs),'result_pin':W.pin(result),'checks':W.CHECKS,'graph_counts':counts,
        'root_searches':0,'producer_imports':0,'model_or_native_calls':0,
        'actual_source_or_live_VJP_admitted':False,'actual':None}
