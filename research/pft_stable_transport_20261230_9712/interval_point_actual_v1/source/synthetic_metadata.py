"""Pure synthetic metadata fixtures: no real input reads and no numerical solve."""
from fractions import Fraction as F
import copy
import hashlib
import interval_actual_binding as bind


def marker(name):
    return dict(path='/synthetic/'+name,bytes=1,sha256=hashlib.sha256(name.encode()).hexdigest())


def raw_identity(obj):
    raw=bind.canonical(obj)
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def fixtures(source_refs):
    sources=copy.deepcopy(source_refs)
    ids={k:marker(k) for k in bind.OLD_INPUTS}
    parent=hashlib.sha256(b'synthetic-parent').hexdigest()
    artifacts={k:hashlib.sha256(k.encode()).hexdigest() for k in
               ('analytic','analytic_manifest','candidate_manifest','coefficients','global_public','global_witness','input','input_manifest','strict_public','strict_witness')}
    payload=dict(schema='hepta.point-actual.context.v1',parent_id=parent,ten_artifact_sha256=artifacts,
        core_sha256=bind.OLD_CORE_SHA,ownership=bind.ownership(),physical_rows=list(range(4,768)),
        h_source={k:ids['forward'][k] for k in ('bytes','sha256')},
        w_archive={k:ids['coefficients'][k] for k in ('bytes','sha256')},
        gram_and_c_witness={k:ids['joint_witness'][k] for k in ('bytes','sha256')},
        gram_order=['a0','a1','v'],h_semantics='max(0, full canonical affine lines) on [0,1]; u=0 is envelope-only')
    bound=dict(parent_id=parent,artifact_sha256=artifacts,context_payload=payload,context=bind.digest(payload),
               ownership=bind.ownership(),c=F(1),gram=((F(0),F(0),F(0)),(F(0),F(1),F(0)),(F(0),F(0),F(1))),
               old_source_bindings_verified=117,joint_file_identities_verified=166)
    old_sources={k:marker(k) for k in ('binding','core','runner','operator','operator_helpers','theory','core_controls','core_operator_receipt','core_review')}
    old_sources['binding']['sha256']=bind.PARENT_SHA
    old_sources['core']['sha256']=bind.OLD_CORE_SHA
    old_sources['runner']['sha256']=bind.OLD_RUNNER_SHA
    protocol=dict(schema='hepta.point-actual.protocol.v1',request_id='synthetic-old-exact',profile=bind.PROFILE,
        sources=old_sources,inputs=copy.deepcopy(ids),expected_point_context=bound['context'],
        target_gap=bind.qwire(F(1,2**100)),max_rounds=96)
    ids['exact_protocol']=dict(path='/synthetic/protocol',**raw_identity(protocol))
    request=dict(request_id=protocol['request_id'],protocol_path='/synthetic/protocol',
                 protocol_bytes=ids['exact_protocol']['bytes'],protocol_sha256=ids['exact_protocol']['sha256'],
                 output_directory='/synthetic/output')
    ids['exact_request']=dict(path='/synthetic/request',**raw_identity(request))
    expected={'protocol':{k:ids['exact_protocol'][k] for k in ('bytes','sha256')}}
    expected.update({'source:'+k:{kk:v[kk] for kk in ('bytes','sha256')} for k,v in old_sources.items()})
    expected.update({'input:'+k:{kk:v[kk] for kk in ('bytes','sha256')} for k,v in protocol['inputs'].items()})
    ledger=[]
    for prefix in ('','post:'):
        for alias,v in expected.items():
            ledger.append(dict(alias=prefix+alias,attempted=True,completed=True,identity_qualified=True,
                               python_read_bytes=v['bytes'],sha256=v['sha256']))
    public=dict(schema='hepta.point-actual.public-result.v1',status='bounded_all_feasible_kappa_ideal_family',
        completed=True,result_valid_for_claim=True,source_input_bindings_unchanged=True,
        core_trace_completed=True,core_trace_status='completed',file_read_ledger=ledger,
        protocol_sha256=ids['exact_protocol']['sha256'],private_witness=raw_identity({'synthetic':True}),
        work=dict(new_solver_calls_attempted=1,new_solver_calls_completed=1),model_forwards=0,
        candidate_constructions=0,old_solver_calls=0,Gram_recomputations=0,hull_recomputations=0,new_basis_computations=0,
        inherited_binding=dict(parent_id=parent,ten_artifact_sha256=artifacts,point_context_sha256=bound['context'],
             complete_ownership=bind.ownership(),ledger_source_bindings_verified=117,joint_file_identities_verified=166,
             Gram_inherited_not_recomputed=True,full_ledger_family_inherited=True,only_actual_array_decoded='w'),
        output=dict(lower=bind.qwire(F(1)),upper=bind.qwire(F(1)),gap=bind.qwire(F(0)),c=bind.qwire(F(1)),
                    full_positive_domain_covered=True,all_feasible_kappa=True,stored_weight_optimality=False))
    ids['exact_public']=dict(path='/synthetic/public',**raw_identity(public))
    cost=dict(schema='hepta.point-actual.operator.v1',status='completed',exit_code=0,
        child_terminal_confirmed=True,terminal_unknown=False,child_claim_valid=True,
        subprocess_attempted=1,subprocess_started=1,subprocess_completed=1,automatic_science_retry=False,
        artifacts={'POINT_RESULTS.public.json':raw_identity(public),'POINT_WITNESS.private.json':public['private_witness']},
        child_counts=public['work'],request_sha256=ids['exact_request']['sha256'],profile=bind.PROFILE,
        runner_source_sha256=bind.OLD_RUNNER_SHA)
    ids['exact_cost']=dict(path='/synthetic/cost',**raw_identity(cost))
    docs=dict(exact_public=public,exact_cost=cost,exact_protocol=protocol,exact_request=request)
    return bound,docs,ids,sources


def qualification_docs(sources):
    def ident(role):return {k:sources[role][k] for k in ('bytes','sha256')}
    names=bind.CORE_NAMES
    core_ids={name:ident(role) for role,name in names.items()}
    c1=dict(schema='hepta.interval-point.synthetic-controls.v1',attempts=21,passed=15,
        controls=[dict(name='synthetic_pass_'+str(i),passed=True) for i in range(15)]+
                 [dict(name=n,passed=False,error_type='ZeroDivisionError') for n in sorted(bind.FAILED_V1)],
        counts=dict(old_reference_solves_attempted=2,old_reference_solves_completed=2),
        actual_science_runs=0,true_input_arrays_decoded=0,old_suite_reruns=0)
    c2=dict(schema='hepta.interval-point.synthetic-supplement.v2',attempts=6,passed=6,
        controls=[dict(name=n,passed=True) for n in sorted(bind.SUPPLEMENT_V2)],
        counts=dict(old_reference_solves_attempted=0,old_reference_solves_completed=0),
        actual_science_runs=0,true_input_arrays_decoded=0,old_suite_reruns=0)
    docs=dict(core_controls_v1=c1,core_controls_v2=c2)
    for i,c in ((1,c1),(2,c2)):
        role='core_controls_v'+str(i);sources[role]=dict(path='/synthetic/'+role,**raw_identity(c))
        cost=dict(status='failed' if i==1 else 'passed',exit_code=1 if i==1 else 0,
            child_terminal_confirmed=True,terminal_unknown=False,sources_unchanged=True,
            source_before=copy.deepcopy(core_ids),source_after=copy.deepcopy(core_ids),
            controls_attempted=c['attempts'],controls_passed=c['passed'],counts=c['counts'],
            artifacts={'CONTROLS.json':ident(role)})
        docs['core_receipt_v'+str(i)]=cost
        sources['core_receipt_v'+str(i)]=dict(path='/synthetic/cost'+str(i),**raw_identity(cost))
    union=dict(qualified_for_actual_protocol_review=True,control_attempts_total=27,
               failed_attempts_preserved=6,counts=c1['counts'],core_sources=core_ids)
    docs['core_union']=union;sources['core_union']=dict(path='/synthetic/union',**raw_identity(union))
    parent=dict(status='passed',counts=dict(cases_attempted=26,cases_passed=26),
        source_before={'point_actual_binding.py':ident('parent_binding')},
        source_after={'point_actual_binding.py':ident('parent_binding')},source_input_identities_unchanged=True)
    docs['parent_controls']=parent;sources['parent_controls']=dict(path='/synthetic/parent-controls',**raw_identity(parent))
    pcost=dict(status='passed',child_terminal_confirmed=True,terminal_unknown=False,sources_unchanged=True,
               source_before=parent['source_before'],source_after=parent['source_after'],counts=parent['counts'],
               artifacts={'CONTROLS.json':ident('parent_controls')})
    docs['parent_receipt']=pcost;sources['parent_receipt']=dict(path='/synthetic/parent-cost',**raw_identity(pcost))
    adapter_ids={name:ident(role) for role,name in {'adapter_binding':'interval_actual_binding.py',
        'runner':'interval_actual_runner.py','operator':'interval_actual_operator.py',
        **names,'parent_binding':'parent_point_binding.py'}.items()}
    controls=dict(schema='hepta.interval-point.adapter-controls.v1',status='passed',
        counts=dict(cases_attempted=8,cases_passed=8),source_before=adapter_ids,
        source_after=copy.deepcopy(adapter_ids),sources_unchanged=True,
        actual_NPZ_reads=0,actual_solver_calls=0,old_solver_calls=0,model_forwards=0)
    docs['adapter_controls']=controls;sources['adapter_controls']=dict(path='/synthetic/adapter-controls',**raw_identity(controls))
    sources['adapter_protocol']=dict(path='/synthetic/adapter-protocol',**raw_identity({'synthetic':True}))
    acost=dict(status='passed',child_terminal_confirmed=True,terminal_unknown=False,sources_unchanged=True,
        source_before=adapter_ids,source_after=copy.deepcopy(adapter_ids),counts=controls['counts'],
        protocol_identity=ident('adapter_protocol'),artifacts={'CONTROLS.json':ident('adapter_controls')})
    docs['adapter_receipt']=acost;sources['adapter_receipt']=dict(path='/synthetic/adapter-cost',**raw_identity(acost))
    return docs


def answer(kind='derivative_uncertain'):
    z=dict(schema='hepta.interval-point.solve.v1',status='bounded_all_feasible_kappa_ideal_family',
        lower=F(0),upper=F(2),gap=F(2),c=F(1),best_u=F(3,4),target_gap=F(1,1000000),
        squared_distance_to_unique_u_minimizer_upper=F(2),target_gap_met=False,
        bracket=(F(1,2),F(1)),full_positive_domain_covered=True,all_feasible_kappa=True,
        stored_weight_optimality=False,termination=kind,derivative_uncertain_observed=kind=='derivative_uncertain',
        midpoint_rounds_completed=96 if kind=='round_budget' else 1,
        initial_distribution_measured=False,initial_serialization_measured=True,physical_network_measured=False,
        exact_query_fallbacks=0,model_forwards=0,NPZ_reads=0,candidate_constructions=0,physical_network_operations=0)
    return z
