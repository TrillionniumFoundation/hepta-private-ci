"""Five fixed phases; all scientific work occurs only after frozen release."""
import math,struct
from fractions import Fraction as F
from bounded_io import need,unique,json_bytes
from body_geometry import exact_beta,serialize,check
from matched_system import inward_guard
from saved_inputs import load_compact,rational,ROLES

ARMS=('original_rhs','shared_numeric_guard_rhs')
GRADIENT_PHASES={'gradient_original':'original_rhs','gradient_guarded':'shared_numeric_guard_rhs'}


def prepare(ctx):
    from qualification import run as qualify
    from saved_inputs import bind
    from matched_system import build_frozen_arms
    index=ctx['index'];reader,writer,work,budget=(ctx[k] for k in ('reader','writer','work','budget'))
    ctx['ledger']['qualification_call_started']=True
    qualification=qualify(ctx['np'],work,budget,reader.scope,
                          [index['payloads'][role]['path'] for role in ROLES],ctx['ledger'])
    ctx['ledger']['qualification_call_returned']=True
    qref=writer.json('QUALIFICATION.json',qualification);writer.sync_directory()
    need(qualification['passed'] is True and qualification['test_count']==10
         and qualification['real_payload_reads']==0,'whole qualification before payload admission')
    binding=bind(index,reader,ctx['protocol'])
    system,axes,parent,hraw,qraw,raw=load_compact(index['payloads'],index['payloads'],reader,work,budget,
                                               with_system=True)
    built=build_frozen_arms(system,parent,ctx['np'],work,budget)
    refs={'qualification':qref,'binding':writer.json('INPUT_BINDING.private.json',binding)}
    names={'hidden':'SUPPORTED_H48.f64le','scores':'SUPPORTED_PARENT_Q6.f64le',
           'axis':'SUPPORT_AXIS.private.json','parent':'PARENT_BODY196.f64le','system':'LINEAR_SYSTEM.private.json'}
    copied={}
    for role in ROLES:
        copied[role]=writer.save(names[role],raw[role]);refs['copied_'+role]=copied[role]
    refs['matrix']=writer.save('MATRIX1977x49.f64le',built['matrix'].astype('<f8',copy=False).tobytes())
    refs['parent_beta']=writer.save('PARENT_BETA49.f64le',built['parent'].astype('<f8',copy=False).tobytes())
    for arm in ARMS:
        refs['bounds_'+arm]=writer.save('BOUNDS_'+arm+'.f64le',
            built['bounds'][arm].astype('<f8',copy=False).tobytes())
    refs['numeric_contract']=writer.json('PROPOSAL_NUMERIC_CONTRACT.json',built['metadata'])
    refs['prepared_axis']=writer.json('PREPARED_AXIS.json',dict(original_payloads=index['payloads'],
        copies=copied,arms=list(ARMS),rows=1977,features=1236,dimension=49,guard=built['metadata']['guard'],
        proposal_matrix=refs['matrix'],parent_beta=refs['parent_beta'],
        proposal_bounds={arm:refs['bounds_'+arm] for arm in ARMS},qualified=qref,
        qualification_before_any_payload=True,prior_active_or_candidate_reads=0))
    return dict(complete=True,phase='prepare',files=refs,worlds=177,support_rows=1236,rows=1977,
        dimension=49,arms=list(ARMS),guard=built['metadata']['guard'],
        original_payloads=index['payloads'],copied_payloads=copied,qualification=qref,
        new_encoder=0,new_BFS=0,new_LP=0,new_DP=0,new_PMF=0)


def admit(reader,refs):
    reader.scope.reads.update(ref['path'] for ref in refs)


def gradient(ctx):
    from matched_dual_apg import propose
    phase=ctx['phase'];arm=GRADIENT_PHASES[phase]
    prepared=ctx['previous']['prepare'];refs=prepared['files']
    need(prepared['complete'] is True and prepared['arms']==list(ARMS)
         and prepared['rows']==1977 and prepared['dimension']==49,'complete shared preparation')
    reader,writer,budget,np=(ctx[k] for k in ('reader','writer','budget','np'))
    use=[refs['matrix'],refs['bounds_'+arm],refs['parent_beta'],refs['copied_parent']]
    admit(reader,use);araw,braw,praw,parent=[reader.read(ref) for ref in use]
    need(len(araw)==1977*49*8 and len(braw)==1977*8 and len(praw)==49*8 and len(parent)==1568,
         'complete proposal matrix/bounds/parent extents')
    matrix=np.frombuffer(araw,dtype='<f8').reshape(1977,49)
    bounds=np.frombuffer(braw,dtype='<f8');beta0=np.frombuffer(praw,dtype='<f8')
    trace=writer.stream('ALL_ITERATIONS.private.jsonl');trace_bytes=0
    def record(value):
        nonlocal trace_bytes
        raw=json_bytes(value);need(len(raw)<=512 and trace_bytes+len(raw)<=4<<20,'fixed full trace bytes')
        trace_bytes+=len(raw);trace.write(raw)
    ctx['ledger']['optimizer_call_started']=True
    try:
        proposal=propose(arm,matrix,bounds,beta0,np,budget,record,ctx['ledger'])
        ctx['ledger']['optimizer_call_returned']=True
    finally:trace.close()
    saved={'trace':trace.ref,'proposal':writer.json('SOLE_PROPOSAL.private.json',proposal)}
    if not proposal['complete']:
        return dict(complete=True,phase=phase,arm=arm,files=saved,optimizer_completed=False,
            candidate_produced=False,status=proposal['status'],exact_infeasibility_proved=False,
            original_objective_or_constraints_changed=False,new_head=0)
    need(proposal['work']['iterations_completed']==8192,'exact fixed iteration total')
    candidate=serialize(parent,proposal['point'])
    multipliers=[float.fromhex(word) for word in proposal['multipliers']]
    need(len(multipliers)==1977 and all(math.isfinite(x) and x>=0 for x in multipliers),
         'whole terminal nonnegative dual')
    saved['candidate']=writer.save('TERMINAL_BODY196.f64le',candidate)
    saved['multipliers']=writer.save('TERMINAL_MULTIPLIERS.f64le',struct.pack('<1977d',*multipliers))
    writer.sync_directory()
    return dict(complete=True,phase=phase,arm=arm,files=saved,optimizer_completed=True,
        candidate_produced=True,iterations=8192,gradient_rows=8192*1977,
        status=proposal['status'],only_terminal_candidate=True,no_posthoc_choice=True,new_head=0)


def gradient_original(ctx):return gradient(ctx)
def gradient_guarded(ctx):return gradient(ctx)


def exact(ctx):
    from exact_audit import audit
    prepared=ctx['previous']['prepare']
    reader,writer,work,budget=(ctx[k] for k in ('reader','writer','work','budget'))
    refs=prepared['copied_payloads'];original=prepared['original_payloads']
    admit(reader,refs.values())
    system,axes,parent,hraw,qraw,_=load_compact(refs,original,reader,work,budget,with_system=True)
    guard=rational(prepared['guard'],work)
    fresh_guard,_,_=inward_guard(exact_beta(parent,work),work,budget)
    need(guard==fresh_guard,'guard independently binds only original parent and domain')
    saved={};results={};global_rows=[]
    for phase,arm in GRADIENT_PHASES.items():
        previous=ctx['previous'][phase]
        need(previous['complete'] is True and previous['arm']==arm,'both fixed optimization attempts closed')
        if not previous['candidate_produced']:
            results[arm]=dict(candidate_produced=False,producer_eligible=False,
                status=previous['status'],optimizer_completed=False)
            global_rows.append(dict(arm=arm,candidate_produced=False,source_phase=phase))
            continue
        use=[previous['files']['candidate'],previous['files']['multipliers']]
        admit(reader,use);candidate,multipliers=[reader.read(ref) for ref in use]
        evidence=audit(system,parent,candidate,multipliers,guard,work,budget)
        saved[arm+'_audit']=writer.json(arm+'.EXACT_AUDIT.private.json',evidence)
        writer.sync_directory()
        need(evidence['arithmetic_consistent'],'persisted exact primal/dual arithmetic failure')
        saved[arm+'_candidate']=writer.save(arm+'.BODY196.f64le',candidate)
        results[arm]=dict(candidate_produced=True,optimizer_completed=True,
            producer_eligible=evidence['actual_producer_eligible'],
            original_exact_rows_pass=evidence['original_exact_rows_pass'],
            original_row_failures=evidence['original_row_failures'],
            guard_exact_rows_pass=evidence['guard_exact_rows_pass'],guard_row_failures=evidence['guard_row_failures'],
            exact_radius_pass=evidence['geometry']['exact_radius_pass'],
            protected147_exact=evidence['geometry']['protected147_exact'],
            original_optimality_gap_valid=evidence['original_optimality_gap_valid'],
            original_objective=evidence['original_objective'],
            primal_minus_original_dual=evidence['primal_minus_original_dual'],
            candidate=saved[arm+'_candidate'],audit=saved[arm+'_audit'])
        global_rows.append(dict(arm=arm,source_phase=phase,source_candidate=use[0],
            source_multipliers=use[1],candidate=saved[arm+'_candidate'],exact_audit=saved[arm+'_audit']))
    saved['global_candidate_seal']=writer.json('ALL_TERMINAL_CANDIDATES_SEALED.json',dict(
        arms=list(ARMS),rows=global_rows,original_system=refs['system'],original_parent=refs['parent'],
        original_radius_unchanged=True,guard=str(guard),actual_head_calls_before_seal=0))
    writer.sync_directory()
    return dict(complete=True,phase='exact',files=saved,arms=results,guard=str(guard),
        all_terminal_candidates_sealed=True,full_fixed_arm_axis=list(ARMS),
        original_rows=1977,new_head=0,new_encoder=0,new_BFS=0,new_LP=0,new_DP=0,new_PMF=0)


def actual(ctx):
    from actual_pair import check_pair
    prepared=ctx['previous']['prepare'];checked=ctx['previous']['exact']
    reader,writer,work,budget=(ctx[k] for k in ('reader','writer','work','budget'))
    need(checked['complete'] is True and checked['all_terminal_candidates_sealed'] is True
         and checked['full_fixed_arm_axis']==list(ARMS) and set(checked['arms'])==set(ARMS),
         'all terminal points sealed before any actual head')
    refs=prepared['copied_payloads'];admit(reader,refs.values())
    _,axes,parent,hraw,qraw,_=load_compact(refs,prepared['original_payloads'],reader,work,budget,with_system=False)
    candidates={};barrier=[]
    for arm in ARMS:
        info=checked['arms'][arm]
        if not info['producer_eligible']:continue
        ref=info['candidate'];admit(reader,[ref]);raw=reader.read(ref)
        geometry=check(parent,raw,work);need(geometry['actual_word_gate'],'independent actual-phase geometry gate')
        candidates[arm]=(raw,geometry);barrier.append(dict(arm=arm,candidate=ref,geometry=geometry))
    barrier_ref=writer.json('BEFORE_ANY_HEAD_BOUND_CANDIDATES.private.json',barrier)
    writer.sync_directory();budget()
    if not candidates:
        return dict(complete=True,phase='actual',files={'candidate_barrier':barrier_ref},
            parent_head_calls=0,candidate_head_calls=0,parent_reproduced=False,
            arms={arm:dict(evaluated=False,teacher_PMF_reused=False,
                reason='NO_FINITE_PROTECTED_ORIGINAL_BALL_POINT') for arm in ARMS},
            new_encoder=0,new_BFS=0,new_DP=0,new_PMF=0)
    result=check_pair(ctx['source_bytes']['joint_deploy.original.py'],parent,candidates,hraw,qraw,
                      axes,writer,budget,ctx['ledger'])
    result['files']['candidate_barrier']=barrier_ref
    return result
