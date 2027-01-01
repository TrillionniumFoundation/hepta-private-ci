"""Three isolated phases; all execution is explicit through the once envelope."""
from fractions import Fraction as F
import hashlib
import math
import re
import struct
from bounded_io import need,unique
from body_geometry import exact_beta,serialize,check


def rational(text,work):
    need(type(text) is str and len(text)<=9868 and
         re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?',text),'bounded rational syntax')
    need(all(len(x.lstrip('-'))<=4933 for x in text.split('/')),'pre-int digit budget')
    value=work.value(F(text));need(str(value)==text,'canonical rational words')
    return value


def prepare(ctx):
    from saved_inputs import bind,load_records
    from rational_logit_bounds import RationalLogitBounds
    from logit_system import make_system
    from modular_zero_rank import witness
    index=ctx['index'];reader,writer,work,budget=(ctx[k] for k in ('reader','writer','work','budget'))
    binding=bind(index,reader)
    parent=reader.read(index['bodies']['parent']);reference=reader.read(index['bodies']['reference'])
    reference_geometry=check(parent,reference,work)
    need(reference_geometry['protected147_exact'],'original B49 reference preserves continuation147')
    records,hraw,qraw=load_records(index,reader,work,budget)
    logarithms=RationalLogitBounds(work,budget)
    system=make_system(records,logarithms,work,budget)
    rank=witness(system['zero_rows'],budget)
    submitted=system['counts']['submit_minus']+system['counts']['submit_plus']
    if rank['full_rational_rank_proved'] and submitted:
        branch='IDEAL_LOGIT_FAMILY_EXCLUDED_BY_ZERO_RANK'
    elif rank['full_rational_rank_proved']:
        branch='UNIQUE_IDEAL_ZERO_CANDIDATE'
    else:
        branch='ONE_BOUNDED_CONVEX_PROPOSAL'
    axes=[dict(source=r['source'],teacher=r['teacher'],mask=r['mask'],
        saved_interval=r['saved_interval'],hidden_sha256=r['hidden_sha256'],q6_sha256=r['q6_sha256']) for r in records]
    refs={'hidden':writer.save('SUPPORTED_H48.f64le',hraw),
      'scores':writer.save('SUPPORTED_PARENT_Q6.f64le',qraw),
      'axis':writer.json('SUPPORT_AXIS.private.json',axes),
      'parent':writer.save('PARENT_BODY196.f64le',parent),
      'reference':writer.save('ORIGINAL_B49_REFERENCE_BODY196.f64le',reference)}
    packed_system=dict(schema='hepta.b49-shared-logit-system.v1',parameter_dimension=49,
        support_rows=1236,counts=system['counts'],inequalities=system['inequalities'],
        descriptions=system['descriptions'],zero_row_indices=[i for i,_ in system['zero_rows']],
        strict_margin=str(system['strict_margin']),branch=branch,original_support=refs.copy(),
        exact_zero_equalities_not_relaxed=True,inner_system_only=True)
    refs['system']=writer.json('LINEAR_SYSTEM.private.json',packed_system)
    refs['rank']=writer.json('MODULAR_ZERO_RANK.private.json',rank)
    refs['log_bounds']=writer.json('LOGARITHM_BOUND_WORK.json',logarithms.result())
    refs['reference_geometry']=writer.json('REFERENCE_PROVENANCE_GEOMETRY.private.json',reference_geometry)
    return dict(complete=True,phase='prepare',branch=branch,files=refs,binding=binding,
        worlds=177,original_states=76984,support_rows=1236,counts=system['counts'],
        row_count=len(system['inequalities']),zero_rows=len(system['zero_rows']),
        modular_rank=rank['modular_rank'],submitted_teacher_rows=submitted,
        ideal_family_excluded=branch=='IDEAL_LOGIT_FAMILY_EXCLUDED_BY_ZERO_RANK',
        actual_F64_family_excluded=False,new_BFS=0,new_DP=0,new_PMF=0,new_head=0,solver_calls=0)


def load_prepared(ctx):
    reader,work,budget=(ctx[k] for k in ('reader','work','budget'))
    prior=ctx['previous']['prepare'];refs=prior['files']
    need(prior['complete'] is True and prior['support_rows']==1236 and prior['worlds']==177,
        'complete sealed preparation only')
    reader.scope.reads.update(refs[k]['path'] for k in ('hidden','scores','axis','parent','system','rank'))
    hraw=reader.read(refs['hidden']);qraw=reader.read(refs['scores'])
    axes=unique(reader.read(refs['axis']));parent=reader.read(refs['parent'])
    system=unique(reader.read(refs['system']));rank=unique(reader.read(refs['rank']))
    need(len(hraw)==1236*384 and len(qraw)==1236*48 and type(axes) is list and len(axes)==1236,
        'exact compact original support extent')
    need(system['schema']=='hepta.b49-shared-logit-system.v1' and system['support_rows']==1236
        and system['parameter_dimension']==49 and system['strict_margin']=='1/1099511627776'
        and system['branch']==prior['branch'] and system['original_support']['hidden']==refs['hidden']
        and system['original_support']['scores']==refs['scores'] and system['original_support']['axis']==refs['axis']
        and system['original_support']['parent']==refs['parent'],'complete exact preparation seal linkage')
    features=[]
    for i,axis in enumerate(axes):
        budget();block=hraw[i*384:(i+1)*384];qb=qraw[i*48:(i+1)*48]
        need(hashlib.sha256(block).hexdigest()==axis['hidden_sha256']
            and hashlib.sha256(qb).hexdigest()==axis['q6_sha256'],'compact original words unchanged')
        words=struct.unpack('<48d',block)
        need(all(math.isfinite(x) and abs(x)<=1 for x in words),'complete bounded compact H48')
        features.append(tuple(work.value(F.from_float(x)) for x in words)+(F(1),))
    rows=system['inequalities']
    need(type(rows) is list and len(rows)==prior['row_count']<=2472,'complete inner row count')
    for row in rows:
        need(type(row['feature']) is int and 0<=row['feature']<1236 and row['sign'] in (-1,1),
            'canonical inner row axis')
        row['bound']=rational(row['bound'],work)
    system['features']=features
    return system,rank,axes,parent,hraw,qraw


def solve(ctx):
    from convex_proposal import solve as one_proposal
    from logit_system import check_rows
    writer,work,budget=(ctx[k] for k in ('writer','work','budget'))
    system,rank,axes,parent,hraw,qraw=load_prepared(ctx)
    branch=system['branch']
    need(branch!='IDEAL_LOGIT_FAMILY_EXCLUDED_BY_ZERO_RANK','no solve release after ideal exclusion')
    if branch=='UNIQUE_IDEAL_ZERO_CANDIDATE':
        need(rank['full_rational_rank_proved'] and
            system['counts']['submit_minus']+system['counts']['submit_plus']==0,'fixed unique ideal zero branch')
        proposal=dict(status='EXACT_ZERO_FROM_FULL_RANK',point=[0.0.hex()]*49,solver_calls=0,
            original_open_system_infeasible_proved=False,one_proposal_only=True)
    else:
        need(branch=='ONE_BOUNDED_CONVEX_PROPOSAL' and not rank['full_rational_rank_proved'],
            'exactly one bounded projection branch')
        ctx['ledger']['solver_calls_started']=1
        proposal=one_proposal(system,exact_beta(parent,work),budget)
        ctx['ledger']['solver_calls_completed']=1
    refs={'proposal':writer.json('SOLE_PROPOSAL.private.json',proposal)}
    point=proposal['point']
    finite=(type(point) is list and len(point)==49 and all(type(x) is str and len(x)<=32 and
        math.isfinite(float.fromhex(x)) and float.fromhex(x).hex()==x for x in point))
    if not finite:
        return dict(complete=True,phase='solve',files=refs,producer_eligible=False,
            rejection='NO_FINITE_CANONICAL_SERIALIZED_POINT',solver_calls=proposal['solver_calls'],
            exact_infeasibility_proved=False,original_parameter_budget_unchanged=True)
    candidate=serialize(parent,point);geometry=check(parent,candidate,work)
    exact_rows=check_rows(system['inequalities'],system['features'],exact_beta(candidate,work),work,budget)
    refs.update(candidate=writer.save('CANDIDATE_BODY196.f64le',candidate),
        geometry=writer.json('ACTUAL_WORD_GEOMETRY.private.json',geometry),
        exact_rows=writer.json('EXACT_INNER_ROWS.private.json',exact_rows))
    return dict(complete=True,phase='solve',files=refs,producer_eligible=geometry['actual_word_gate'],
        rejection=None if geometry['actual_word_gate'] else 'ORIGINAL_ACTUAL_WORD_GEOMETRY_GATE',
        solver_calls=proposal['solver_calls'],proposal_status=proposal['status'],
        protected147_exact=geometry['protected147_exact'],exact_radius_pass=geometry['exact_radius_pass'],
        exact_inner_rows_pass=exact_rows['all_exact_inner_rows_pass'],
        exact_inner_row_failures=exact_rows['violations'],
        actual_word_squared_norm=geometry['actual_squared_edit_norm'],
        actual_producer_gate_independent_of_ideal_inner_row_pass=True,
        original_parameter_budget_unchanged=True,exact_infeasibility_proved=False,new_head=0,new_DP=0,new_PMF=0)


def actual(ctx):
    from actual_producer import check_once
    reader,writer,work,budget=(ctx[k] for k in ('reader','writer','work','budget'))
    prior=ctx['previous']['solve']
    need(prior['complete'] is True and prior['producer_eligible'] is True,
        'sole sealed finite/protected/original-ball point before any actual head')
    system,rank,axes,parent,hraw,qraw=load_prepared(ctx)
    ref=prior['files']['candidate'];reader.scope.reads.add(ref['path']);candidate=reader.read(ref)
    geometry=check(parent,candidate,work)
    need(geometry['actual_word_gate'],'independent actual stage word/protection/sphere check')
    return check_once(ctx['source_bytes']['joint_deploy.original.py'],parent,candidate,hraw,qraw,
                      axes,writer,budget,ctx['ledger'],geometry)
