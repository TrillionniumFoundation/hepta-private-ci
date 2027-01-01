"""Independent saved-data join for the one signed-fee qualification; no candidate imports."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json

SOURCE = Path('/home/agent/ndu-signed-fees-fixed18-282018-r392-v1')
OUT = Path(__file__).parent
LOCATION = OUT.parent/'r392_signed_fee_location_admission'
ROOT_SOURCE = OUT.parent/'r392_signed_fee_qualification_source_v1'


def pin(b):
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())


def q(value):
    assert type(value) is list and len(value)==2
    assert all(type(x) is str and len(x)<=256 for x in value)
    n,d=map(int,value)
    assert d>0 and value==[str(n),str(d)]
    result=F(n,d)
    assert result.numerator==n and result.denominator==d
    return result


def band(value):
    lo,hi=q(value['lo']),q(value['hi'])
    assert lo<=hi
    return lo,hi


raw=(SOURCE/'actual_v1/RESULT.json').read_bytes()
assert pin(raw)==dict(bytes=51972,sha256='c6a8faed759652ab187617047a7acb7b34fc6eaa808e2da4e03d90fd51d4c0bd')
r=json.loads(raw)
freeze_raw=(SOURCE/'RUN_FREEZE.json').read_bytes()
assert pin(freeze_raw)==dict(bytes=2688,sha256='92d42767614415347853068e37a8204582eb518831f35971d6de6a4b1800aa56')
freeze=json.loads(freeze_raw)
assert freeze_raw==(LOCATION/'RUN_FREEZE.json').read_bytes()
assert r['sources_before']==r['sources_used']==r['sources_after']==freeze['files']
for name,expected in freeze['files'].items():
    assert pin((SOURCE/name).read_bytes())==expected
    assert (SOURCE/name).read_bytes()==(ROOT_SOURCE/name).read_bytes()
assert r['interpreter_before']==r['interpreter_after']==freeze['interpreter']['pin']
assert r['status']=='PASS' and r['first_error'] is None and r['secondary_errors']==[]
assert r['module_imports_entered']==r['module_imports_returned']==3
assert r['qualifier_entered']==r['qualifier_returned']==1
assert len(r['environment']['affinity'])==1 and r['environment']['nice']>=15
assert r['environment']['limits']==dict(RLIMIT_AS=[268435456]*2,RLIMIT_CORE=[0,0],
    RLIMIT_CPU=[10,15],RLIMIT_FSIZE=[67108864]*2,RLIMIT_NOFILE=[64,64])
transport=json.loads((SOURCE/'transport_v1/RESULT.json').read_bytes())
assert transport['launch_attempted'] and transport['launch_returned'] and transport['terminal_known']
assert transport['exit_code']==0 and transport['first_error'] is None and not transport['secondary_errors'] and not transport['io_errors']
assert not transport['timed_out'] and not transport['termination_requested']
for stream in ('stdout','stderr'):
    data=(SOURCE/f'transport_v1/{stream.upper()}.original').read_bytes()
    assert transport[stream]==dict(**pin(data),complete_after_terminal=True)
assert not (SOURCE/'transport_v1/STDERR.original').read_bytes()
terminal=json.loads((SOURCE/'transport_v1/STDOUT.original').read_bytes())
assert terminal['status']=='PASS' and terminal['result']==pin(raw) and terminal['complete_result_retained']
assert terminal['first_error'] is None and terminal['retention_error'] is None and terminal['secondary_errors']==[]
outer=json.loads((OUT/'LAUNCH_EXEC.original.json').read_bytes())
assert outer['exit_code']==0 and json.loads(outer['output'])==transport
qual=r['qualification']
assert qual['status']=='PASS' and qual['current_case'] is None and qual['first_error'] is None
assert [x['id'] for x in qual['rows']]==[f'C{i:02}' for i in range(1,11)]+[f'X{i:02}' for i in range(1,9)]
assert (qual['calls_entered'],qual['calls_returned'],qual['expected_refusals'])==(20,12,8)
expected=[(F(-1,16),F(-1,16)),(F(1,128),F(7,128)),(F(-7,128),F(-1,128)),
    (F(-1,2),F(-1,4)),(F(-2),F(-1)),(F(-7,256),F(23,256)),
    (F(-1,16),F(-1,16)),(F(-1,16),F(1,8)),(F(1,64),F(5,64)),(F(-1,8),F(3,8))]
errors=['common payoff monotonicity bound exceeded','probability box has no unit mass',
    'negative extra fee unsupported','negative discount unsupported','positive ordered inverse slopes required',
    'beta: exact Fraction required','duplicate fee event label','one to four explicit fee events required']
normal_calls=[]; all_calls=[]
for index,row in enumerate(qual['rows']):
    all_calls.extend(row['calls'])
    if index<10:
        assert row['status']=='PASS'
        assert band(row['calls'][-1]['journal']['result'])==expected[index]
        normal_calls.extend(row['calls'])
    else:
        assert row['status']=='PASS_EXPECTED_REFUSAL' and len(row['calls'])==1
        c=row['calls'][0]['journal']
        assert c['status']=='FAILED' and c['calls_entered']==1 and c['calls_returned']==0
        assert c['lp']==[] and c['result'] is None
        assert c['first_error']==dict(type='ValueError',message=errors[index-10])
assert len(all_calls)==20 and len(normal_calls)==12
for call in all_calls:
    j=call['journal']
    assert all(j[k]==0 for k in ('isqrt_started','isqrt_returned','h_calls','model_calls','provider_calls','budget_mutations'))
assert sum(c['journal']['checked_operations'] for c in all_calls)==460
assert max(c['journal']['maximum_integer_bits'] for c in all_calls)==9
reference={x['case']:x for x in qual['reference_vertices']}
assert len(reference)==qual['reference_vertices_entered']==qual['reference_vertices_returned']==9
assert sum(x['attempted_vertices'] for x in reference.values())==30
assert sum(len(x['vertices']) for x in reference.values())==15
lp_rows=0; stop_rows=0
for row in qual['rows'][:10]:
    for call in row['calls']:
        j=call['journal']; assert j['status']=='COMPLETE' and j['calls_returned']==1
        if call['mode']=='DIRECT_STOP':
            a,e=map(band,call['input'])
            assert band(j['result'])==(a[0]-e[1],a[1]-e[0]);stop_rows+=1
            continue
        inp=call['input'];lo_y,hi_y=band(inp['payoff'])
        radius=q(inp['beta'])*(hi_y-lo_y)
        weights=[];increments=[]
        for event in inp['events']:
            pl,ph=band(event['probability'])
            gamma,gain,fee=map(band,(event['discount'],event['child_gain'],event['extra_fee']))
            products=[g*v for g in gamma for v in gain]
            weights.append(((1-radius)*pl,min(F(1),(1+radius)*ph)))
            increments.append((min(products)-fee[1],max(products)-fee[0]))
        assert weights==[band(x['interval']) for x in j['weights']]
        assert increments==[band(x['difference']) for x in j['increments']]
        if len(weights)==1:
            points={(F(1),)}
        else:
            assert len(weights)==2
            left=max(weights[0][0],1-weights[1][1]);right=min(weights[0][1],1-weights[1][0])
            assert left<=right
            points={(left,1-left),(right,1-right)}
        low=min(sum(p*d[0] for p,d in zip(point,increments)) for point in points)
        high=max(sum(p*d[1] for p,d in zip(point,increments)) for point in points)
        assert band(j['F_difference'])==(low,high)
        assert {tuple(map(q,point)) for point in reference[row['id']]['vertices']}==points
        for lp,value,side in zip(j['lp'],(low,high),(0,1)):
            point=tuple(map(q,lp['point']))
            assert sum(point)==1 and all(a<=p<=b for p,(a,b) in zip(point,weights))
            assert q(lp['value'])==value==sum(p*d[side] for p,d in zip(point,increments))
            assert lp['status']=='COMPLETE'
            lp_rows+=1
        m,M=map(q,inp['slopes']);a,b=band(inp['local_advantage'])
        assert band(j['result'])==(a+low/(M if low>=0 else m),b+high/(m if high>=0 else M))
assert lp_rows==18 and stop_rows==3
composite=qual['rows'][8]['calls']
assert composite[2]['input']['events'][0]['child_gain']==composite[0]['journal']['result']
assert composite[2]['input']['events'][1]['child_gain']==composite[1]['journal']['result']
assert qual['exact_risk_entered']==qual['exact_risk_returned']==8
for pair,wanted in zip(qual['exact_risk_pairs'],(F(-1,16),F(15,512),F(-17,512),F(25,576))):
    values=[]
    for arm in ('baseline','candidate'):
        x=pair[arm];p=list(map(q,x['probabilities']));y=list(map(q,x['payoffs']))
        assert sum(p)==1 and len(p)==len(y)
        mean=sum(pi*yi for pi,yi in zip(p,y));variance=sum(pi*(yi-mean)**2 for pi,yi in zip(p,y))
        beta,delta,root=map(q,(x['beta'],x['delta'],x['exact_root']))
        assert root*root==1+variance/delta and x['root_identity_checked'] and x['status']=='COMPLETE'
        value=mean-beta*delta*(root-1)
        assert (q(x['mean']),q(x['variance']),q(x['value']))==(mean,variance,value)
        values.append(value)
    assert (values[1]-values[0])/2==q(pair['exact_affine_H_difference'])==wanted
assert len(qual['exact_risk_pairs'])==4
report=dict(schema='hepta.signed-fees.fixed18.root-saved-join.v1',status='PASS',
    result=pin(raw),freeze=pin(freeze_raw),candidate_reexecution=0,H_calls=0,model_provider_calls=0,
    actual_case_count=18,actual_candidate_entered=20,actual_candidate_returned=12,actual_exact_refusals=8,
    actual_continue_returned=9,actual_stop_returned=3,actual_candidate_LP_rows=18,
    actual_reference_vertex_calls=9,actual_vertex_attempts=30,actual_feasible_vertices=15,
    actual_exact_risk_calls=8,actual_checked_arithmetic_operations=460,actual_maximum_integer_bits=9,
    root_saved_analytical_simplex_joins=9,root_saved_direct_stop_joins=3,root_saved_risk_moment_joins=8,
    positive_root_cases=['C02','C09'],negative_root_cases=['C01','C03','C04','C05','C07'],
    zero_overlapping_root_cases=['C06','C08','C10'],
    owner_elapsed_ns=r['elapsed_ns'],transport_elapsed_ns=transport['elapsed_ns'],
    source_and_interpreter_before_use_after_equal=True,complete_dual_streams=True,
    physical_fee_calibration=False,actual_generator_admitted=False,global_optimality_established=False,
    scope='Fixed conditional signed-fee mathematics; not a trained multimodal model or measured real-world fee law.')
with (OUT/'ROOT_ACTUAL_JOIN.json').open('xb') as handle:
    handle.write((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(report,sort_keys=True))

