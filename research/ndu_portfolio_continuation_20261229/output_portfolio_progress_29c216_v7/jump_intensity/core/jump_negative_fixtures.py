"""Lossless registered mutations of full saved traces; no solver/root import.

The owner retains every complete base trace plus each complete request below.
Each saved mutation stores its full replacement record, not only a changed value.
Materialization is an exact one-record substitution; it never generates a point.
"""
import json
from fractions import Fraction


def need(ok, code):
    if not ok: raise ValueError(code)


def clone(x):
    return json.loads(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False))


def cap_zero_control(records, spec):
    need([r['type'] for r in records[:7]]==['input']+['point']*5+['cell'], 'CONTROL_PREFIX')
    expected=clone(spec);expected['max_splits']=0
    rows=clone(records[:7]);rows[0]['spec']=expected
    points=rows[1:6]
    chosen=max(range(5),key=lambda i:Fraction(points[i]['value'][0]))
    lower=Fraction(points[chosen]['value'][0]);upper=Fraction(rows[6]['upper'])
    need(lower==Fraction(1,2) and upper==Fraction(7,8) and upper-lower>Fraction(expected['epsilon']),
         'REGISTERED_CAP_ZERO_GAP')
    rows.append({'type':'final','id':expected['id'],'status':'HOLD_SPLIT_CAP','selected_point':chosen,
                 'allocation':points[chosen]['a'],'value':points[chosen]['value'],
                 'lower':str(lower),'upper':str(upper),'gap':str(upper-lower),'epsilon':expected['epsilon'],
                 'active_cells':[0],'counts':{'points':5,'cells':1,'splits':0,'root_constructions':5,
                                             'records_before_final':7},
                 'scope':'global explicit-fixture jump-risk interval over Delta4; no CTMC or neural-model claim'})
    return expected,rows


def input_negatives(cases):
    need(type(cases) is list and len(cases)==4,'FIXED_CASES')
    by_id={s['id']:s for s in cases}
    need(set(by_id)=={'zero_jump_parent_regression','controlled_birth','joint_fee_budget','paid_noop_beta0'},
         'FIXED_CASES')
    changes=[('N01','controlled_birth','EVENT_MODEL',('registry','event_model'),'marginal_intensities_only'),
             ('N02','joint_fee_budget','MARK_COVERAGE',('marks',),clone(by_id['joint_fee_budget']['marks'][:2])),
             ('N03','controlled_birth','INTENSITY_DOMAIN',('marks',0,'lambda_a'),['-1','0','0','0']),
             ('N04','joint_fee_budget','CRITIC_ID',('marks',0,'after','critic_id'),'other_critic'),
             ('N05','joint_fee_budget','RESET_BUDGET',('marks',0,'after','budget_after'),True),
             ('N06','joint_fee_budget','RESET_VALUE_FEE',('marks',0,'after','fee'),'-1/8'),
             ('N07','controlled_birth','COMPARISON_DOMAIN',('beta',),'2'),
             ('N08','controlled_birth','INPUT_RATIONAL',('beta',),0.5)]
    out=[]
    for name,base,code,path,value in changes:
        bad=clone(by_id[base]);cursor=bad
        for part in path[:-1]:cursor=cursor[part]
        cursor[path[-1]]=clone(value)
        out.append({'id':name,'kind':'invalid_input','base':base,'expected_code':code,
                    'original_input':clone(by_id[base]),'mutated_input':bad,'path':list(path),
                    'replacement_value':clone(value)})
    return out


def requests(cases, traces, diagnostics):
    """Register exactly twenty non-no-op negatives. Missing source evidence fails."""
    out=input_negatives(cases);by_id={c['id']:c for c in cases}
    need(type(traces) is dict and set(traces)==set(by_id),'TRACE_SET')
    need(type(diagnostics) is list and len(diagnostics)==6,'DIAGNOSTIC_SET')
    zero='zero_jump_parent_regression';birth='controlled_birth'
    def first(base,kind):
        matches=[i for i,r in enumerate(traces[base]) if r.get('type')==kind]
        need(bool(matches),'MUTATION_BASE_MISSING');return matches[0]
    def one(name,base,index,code,path,value):
        original=traces[base][index];replacement=clone(original);cursor=replacement
        for part in path[:-1]:cursor=cursor[part]
        cursor[path[-1]]=clone(value)
        need(json.dumps(replacement,sort_keys=True)!=json.dumps(original,sort_keys=True),'NO_OP_MUTATION')
        out.append({'id':name,'kind':'saved_record','base':base,'record_index':index,'expected_code':code,
                    'original_input':clone(by_id[base]),'original_record':clone(original),
                    'replacement_record':replacement,'path':list(path),'replacement_value':clone(value)})
    one('N09',zero,0,'ORIGINAL_INPUT',('spec','max_splits'),float(by_id[zero]['max_splits']))
    one('N10',birth,0,'INPUT_MODEL',('model','variance_a',0),'2')
    p=first(birth,'point');cell=first(birth,'cell')
    one('N11',birth,p,'POINT_JUMP',('jump_variance',),'2')
    one('N12',birth,p,'POINT_POLYNOMIAL',('u',0),'0')
    one('N13',birth,p,'POINT_COMPARISON',('effective_rates',0,0),False)
    one('N14',birth,cell,'CELL_CENTER',('kappa',),'0')
    finish=first(zero,'split_finish')
    one('N15',zero,finish,'SPLIT_COMPLETION',('children',),list(reversed(traces[zero][finish]['children'])))
    final=len(traces[zero])-1;need(traces[zero][final]['type']=='final','MUTATION_BASE_MISSING')
    one('N16',zero,final,'FINAL_GAP',('gap',),str(Fraction(traces[zero][final]['gap'])+1))
    for name,identity,key,new in [('N17','factor_positive','sign','ZERO'),
                                ('N18','cojump_generator','joint_generator',None)]:
        indices=[i for i,d in enumerate(diagnostics) if d['id']==identity]
        need(len(indices)==1,'DIAGNOSTIC_SET');index=indices[0]
        original=diagnostics[index];replacement=clone(original)
        replacement['evidence'][key]=(original['evidence']['marginal_sum_generator'] if new is None else new)
        need(replacement!=original,'NO_OP_MUTATION')
        out.append({'id':name,'kind':'diagnostic_record','record_index':index,
                    'expected_code':'DIAGNOSTIC_WITNESS','original_record':clone(original),
                    'replacement_record':replacement,'path':['evidence',key]})
    control_spec,control=cap_zero_control(traces[zero],by_id[zero])
    replacement=clone(control[-1]);replacement['status']='HOLD_DEADLINE'
    out.append({'id':'N19','kind':'cap_zero_record','base':zero,'expected_code':'STOP_PRIORITY',
                'original_input':control_spec,'record_index':7,'original_record':clone(control[-1]),
                'replacement_record':replacement,'path':['status']})
    one('N20',zero,first(zero,'point'),'CANONICAL_ROOT',('root','upper'),'2')
    need([r['id'] for r in out]==['N%02d'%i for i in range(1,21)],'NEGATIVE_REGISTRY')
    return out


def materialize(request, traces, diagnostics, cases):
    """Return verifier kind, exact full records, and expected raw input(s)."""
    need(type(request) is dict and type(request.get('kind')) is str,'NEGATIVE_REQUEST')
    kind=request['kind']
    if kind=='invalid_input':
        return 'case',list(traces[request['base']]),clone(request['mutated_input'])
    if kind=='saved_record':
        base=traces[request['base']];expected=request['original_input']
    elif kind=='diagnostic_record':
        base=diagnostics;expected=None
    elif kind=='cap_zero_record':
        by_id={c['id']:c for c in cases}
        expected,base=cap_zero_control(traces[request['base']],by_id[request['base']])
    else:
        raise ValueError('NEGATIVE_KIND')
    index=request['record_index']
    need(type(index) is int and 0<=index<len(base) and
         json.dumps(base[index],sort_keys=True)==json.dumps(request['original_record'],sort_keys=True),
         'NEGATIVE_ORIGINAL_JOIN')
    output=list(base);output[index]=clone(request['replacement_record'])
    return ('diagnostics' if kind=='diagnostic_record' else 'case'),output,clone(expected)
