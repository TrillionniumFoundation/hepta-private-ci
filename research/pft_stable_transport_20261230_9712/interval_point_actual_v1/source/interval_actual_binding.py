"""New interval adapter identity closure; no array loading or solver call."""
from fractions import Fraction as F
import hashlib
import json
import math
import re

CORE_SHA={'arithmetic':'a7a773cdc8b0fd52af189f4d9c539eff9a7b3c64967684810d666dd358f71483',
 'point':'d244566179d80e67c8779a083d78dabeff091b484aa6f2634a59996bebd27f71',
 'solver':'371f816fc208ad0def7e7479f0fb0772db462577f85f25c8e1aff305bbed535a'}
CORE_NAMES={'arithmetic':'interval_arithmetic.py','point':'interval_point_oracle.py','solver':'interval_solver.py'}
PARENT_SHA='5fbbe94d91db50974ac4366c4d415d90aa7e0102114a0fb734b7897d6c1c2a5b'
OLD_CORE_SHA='628d80375cd7e9c25de9efd1cf1642cca9a76faefe43654dabc4490025592b9e'
OLD_RUNNER_SHA='aadce26a3e8f7bbd0062afc6b8900bda9e4b738971c5675a6ce3bf51e96992c1'
PROFILE=dict(cpus=1,threads=1,address_space_bytes=536870912,file_bytes=67108864,cpu_seconds=120,wall_seconds=180)
LIMITS=dict(columns=768,workers=8,input_lines=8192,fraction_bits=8192,exact_ops=5000000,
            float_endpoint_ops=50000000,rounds=96,message_bytes=32768,initial_bytes=16777216)
NUMERIC=dict(target_gap=dict(numerator_hex='0x1',denominator_hex=hex(1000000)),max_rounds=96,limits=LIMITS,
    execution_model='binary64 RN-even; adjacent nextafter; gradual underflow; no fused arithmetic',
    summation='explicit outward pairwise tree; exact aggregate head/support',
    uncertain_policy='retain bracket and valid bounds; no exact fallback',
    endpoint_policy='u=1 left derivative only; right=null',
    worker_execution='single-process logical workers; no physical network')
OLD_INPUTS={'coefficients','forward','global_freeze','global_manifest','input_manifest','joint_freeze',
 'joint_public','joint_request','joint_witness','ledger_context','ledger_freeze','ledger_profile',
 'ledger_public','ledger_seal','original_manifest','original_protocol'}
INPUTS=OLD_INPUTS|{'exact_public','exact_cost','exact_protocol','exact_request'}
FAILED_V1={'signed_nonorthogonal','multiple_faces','energy_line_tie','subnormal_pipeline','endpoint_only_line','small_reference_two'}
SUPPLEMENT_V2={'signed_nonorthogonal','multiple_faces','energy_line_tie','subnormal_pipeline','endpoint_only_line','signed_best_completion'}


class BindingError(ValueError):
    pass


def inc(work,key,n=1):work[key]=work.get(key,0)+n


def need(ok,text,work):
    inc(work,'checks_attempted')
    if not ok:raise BindingError(text)
    inc(work,'checks_completed')


def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()


def digest(x):return hashlib.sha256(canonical(x)).hexdigest()


def identity(x,work):
    need(type(x) is dict and {'bytes','sha256'}<=set(x),'identity record required',work)
    need(type(x['bytes']) is int and 0<=x['bytes']<=8388608,'bounded identity bytes',work)
    need(type(x['sha256']) is str and re.fullmatch('[0-9a-f]{64}',x['sha256']) is not None,'SHA identity',work)
    return {k:x[k] for k in ('bytes','sha256')}


def exact(x,work):
    inc(work,'fraction_records_attempted')
    need(type(x) is dict and {'numerator_hex','denominator_hex'}<=set(x),'exact rational record',work)
    ns,ds=x['numerator_hex'],x['denominator_hex']
    need(all(type(v) is str and len(v)<=2051 and re.fullmatch(r'-?0x[0-9a-f]+',v) for v in (ns,ds)),'bounded hex rational',work)
    n,d=int(ns,16),int(ds,16)
    need(d>0 and hex(n)==ns and hex(d)==ds and math.gcd(n,d)==1,'canonical reduced rational',work)
    need(max(abs(n).bit_length(),d.bit_length())<=8192,'rational bit cap',work)
    inc(work,'fraction_records_completed')
    return F(n,d)


def qwire(x):return dict(numerator_hex=hex(x.numerator),denominator_hex=hex(x.denominator))


def delta(upper,lower,work):
    inc(work,'exact_subtractions_attempted')
    value=upper-lower
    need(max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=8192,'subtraction bit cap',work)
    inc(work,'exact_subtractions_completed')
    return value


def ownership():
    return {'worker_'+str(i):list(range(191*i,191*(i+1))) for i in range(4)}


def profile_check(profile,work):
    need(canonical(profile)==canonical(NUMERIC),'exact numeric profile mismatch',work)


def source_gate(sources,work):
    need(type(sources) is dict and 1<=len(sources)<=32,'source roster cap',work)
    for role,sha in {**CORE_SHA,'parent_binding':PARENT_SHA}.items():
        need(role in sources and identity(sources[role],work)['sha256']==sha,'immutable source identity: '+role,work)
    return {k:identity(v,work) for k,v in sorted(sources.items())}


def core_qualification(docs,sources,work):
    inc(work,'core_qualification_attempted')
    c1,c2=docs['core_controls_v1'],docs['core_controls_v2']
    r1,r2=docs['core_receipt_v1'],docs['core_receipt_v2']
    need(c1['schema']=='hepta.interval-point.synthetic-controls.v1' and c1['attempts']==21 and c1['passed']==15,'core first-round history',work)
    need(c2['schema']=='hepta.interval-point.synthetic-supplement.v2' and c2['attempts']==c2['passed']==6,'core supplement completion',work)
    need(len(c1['controls'])==21 and sum(x['passed'] is True for x in c1['controls'])==15,'core first-round cases',work)
    failed=[x for x in c1['controls'] if x['passed'] is not True]
    need({x['name'] for x in failed}==FAILED_V1 and all(x['error_type']=='ZeroDivisionError' for x in failed),'preserved reference failures',work)
    need(len(c2['controls'])==6 and {x['name'] for x in c2['controls']}==SUPPLEMENT_V2 and all(x['passed'] is True for x in c2['controls']),'targeted supplement cases',work)
    for index,(controls,cost) in enumerate(((c1,r1),(c2,r2)),1):
        need(cost['status']==('failed' if index==1 else 'passed') and cost['exit_code']==(1 if index==1 else 0),'core qualification terminal classification',work)
        need(cost['child_terminal_confirmed'] is True and cost['terminal_unknown'] is False and cost['sources_unchanged'] is True,'core terminal/source evidence',work)
        need(cost['source_before']==cost['source_after'],'core qualification pre/post sources',work)
        need(cost['artifacts']['CONTROLS.json']==identity(sources['core_controls_v'+str(index)],work),'core controls receipt hash',work)
        need(cost['controls_attempted']==controls['attempts'] and cost['controls_passed']==controls['passed'] and cost['counts']==controls['counts'],'core receipt counts',work)
        for role,name in CORE_NAMES.items():
            need(cost['source_before'][name]==identity(sources[role],work),'same qualified core: '+role,work)
        need(controls['actual_science_runs']==controls['true_input_arrays_decoded']==controls['old_suite_reruns']==0,'synthetic-only core qualification',work)
    need(c1['counts']['old_reference_solves_completed']==c1['counts']['old_reference_solves_attempted']==2,'two prior references',work)
    need(c2['counts']['old_reference_solves_attempted']==c2['counts']['old_reference_solves_completed']==0,'no repeated old references',work)
    union=docs['core_union']
    totals={k:c1['counts'].get(k,0)+c2['counts'].get(k,0) for k in set(c1['counts'])|set(c2['counts'])}
    need(union['qualified_for_actual_protocol_review'] is True and union['control_attempts_total']==27 and union['failed_attempts_preserved']==6 and union['counts']==totals,'qualification union and failure preservation',work)
    for role,name in CORE_NAMES.items():need(union['core_sources'][name]==identity(sources[role],work),'qualification union source',work)
    parent,cost=docs['parent_controls'],docs['parent_receipt']
    need(parent['status']=='passed' and parent['counts']['cases_attempted']==parent['counts']['cases_passed']==26,'inherited binding qualification',work)
    need(parent['source_before']==parent['source_after'] and parent['source_input_identities_unchanged'] is True,'inherited binding source stability',work)
    need(parent['source_before']['point_actual_binding.py']==identity(sources['parent_binding'],work),'inherited binding byte identity',work)
    need(cost['status']=='passed' and cost['child_terminal_confirmed'] is True and cost['terminal_unknown'] is False and cost['sources_unchanged'] is True,'inherited binding terminal receipt',work)
    need(cost['source_before']==cost['source_after'] and cost['counts']==parent['counts'],'inherited receipt source/count closure',work)
    need(cost['artifacts']['CONTROLS.json']==identity(sources['parent_controls'],work),'inherited binding controls linkage',work)
    inc(work,'core_qualification_completed')


def adapter_qualification(docs,sources,work):
    inc(work,'adapter_qualification_attempted')
    controls,cost=docs['adapter_controls'],docs['adapter_receipt']
    need(controls['schema']=='hepta.interval-point.adapter-controls.v1' and controls['status']=='passed','adapter qualification status',work)
    need(controls['counts']['cases_attempted']==controls['counts']['cases_passed']==8,'eight new boundary controls',work)
    need(controls['source_before']==controls['source_after'] and controls['sources_unchanged'] is True,'adapter sources changed',work)
    for role,name in {'adapter_binding':'interval_actual_binding.py','runner':'interval_actual_runner.py',
                      'operator':'interval_actual_operator.py',**CORE_NAMES,'parent_binding':'parent_point_binding.py'}.items():
        need(controls['source_before'][name]==identity(sources[role],work),'adapter qualified source: '+role,work)
    need(all(controls[k]==0 for k in ('actual_NPZ_reads','actual_solver_calls','old_solver_calls','model_forwards')),'adapter synthetic-only scope',work)
    need(cost['status']=='passed' and cost['child_terminal_confirmed'] is True and cost['terminal_unknown'] is False and cost['sources_unchanged'] is True,'adapter qualification terminal/source receipt',work)
    need(cost['artifacts']['CONTROLS.json']==identity(sources['adapter_controls'],work),'adapter controls receipt linkage',work)
    need(cost['source_before']==cost['source_after'] and cost['counts']==controls['counts'],'adapter receipt source/count closure',work)
    need(cost['protocol_identity']==identity(sources['adapter_protocol'],work),'adapter protocol receipt linkage',work)
    inc(work,'adapter_qualification_completed')


def exact_reference(bound,docs,ids,work):
    inc(work,'exact_reference_attempted')
    public,cost,protocol,request=(docs[k] for k in ('exact_public','exact_cost','exact_protocol','exact_request'))
    need(set(ids)==INPUTS and set(protocol['inputs'])==OLD_INPUTS,'full old/new input roster',work)
    need(public['schema']=='hepta.point-actual.public-result.v1' and public['status']=='bounded_all_feasible_kappa_ideal_family','old exact result schema/status',work)
    need(all(public[k] is True for k in ('completed','result_valid_for_claim','source_input_bindings_unchanged','core_trace_completed')) and public['core_trace_status']=='completed','old exact completion',work)
    need(cost['schema']=='hepta.point-actual.operator.v1' and cost['status']=='completed' and cost['exit_code']==0,'old exact operator completion',work)
    need(cost['child_terminal_confirmed'] is True and cost['terminal_unknown'] is False and cost['child_claim_valid'] is True,'old exact authoritative terminal',work)
    need(cost['subprocess_attempted']==cost['subprocess_started']==cost['subprocess_completed']==1 and cost['automatic_science_retry'] is False,'one old exact attempt',work)
    need(cost['artifacts']['POINT_RESULTS.public.json']==identity(ids['exact_public'],work),'old public output hash link',work)
    need(cost['artifacts']['POINT_WITNESS.private.json']==public['private_witness'],'old private witness link without read',work)
    need(cost['child_counts']==public['work'] and public['work']['new_solver_calls_attempted']==public['work']['new_solver_calls_completed']==1,'old actual solver count',work)
    need(all(public[k]==0 for k in ('model_forwards','candidate_constructions','old_solver_calls','Gram_recomputations','hull_recomputations','new_basis_computations')),'old same-family scope',work)
    need(cost['request_sha256']==ids['exact_request']['sha256'] and public['protocol_sha256']==ids['exact_protocol']['sha256'],'old request/protocol raw links',work)
    need(request['protocol_sha256']==ids['exact_protocol']['sha256'] and request['protocol_bytes']==ids['exact_protocol']['bytes'] and request['request_id']==protocol['request_id'],'old request protocol binding',work)
    need(protocol['schema']=='hepta.point-actual.protocol.v1' and canonical(protocol['profile'])==canonical(PROFILE)==canonical(cost['profile']),'old execution profile',work)
    need({'binding','core','runner','operator','operator_helpers','theory','core_controls','core_operator_receipt','core_review'}<=set(protocol['sources']) and len(protocol['sources'])<=24,'old complete source roster',work)
    need(protocol['max_rounds']==96 and exact(protocol['target_gap'],work)==F(1,2**100),'old exact numeric profile',work)
    need(protocol['sources']['core']['sha256']==OLD_CORE_SHA and protocol['sources']['binding']['sha256']==PARENT_SHA and protocol['sources']['runner']['sha256']==OLD_RUNNER_SHA==cost['runner_source_sha256'],'old executable identities',work)
    for role in OLD_INPUTS:
        need(identity(protocol['inputs'][role],work)==identity(ids[role],work),'same original input: '+role,work)
    expected={'protocol':identity(ids['exact_protocol'],work)}
    expected.update({'source:'+k:identity(v,work) for k,v in protocol['sources'].items()})
    expected.update({'input:'+k:identity(v,work) for k,v in protocol['inputs'].items()})
    entries={}
    for e in public['file_read_ledger']:
        need(e['alias'] not in entries and all(e[k] is True for k in ('attempted','completed','identity_qualified')),'old complete unique read ledger',work)
        entries[e['alias']]={'bytes':e['python_read_bytes'],'sha256':e['sha256']}
    need(set(entries)==set(expected)|{'post:'+k for k in expected},'old exact complete pre/post roster',work)
    for key,value in expected.items():
        need(entries[key]==entries['post:'+key]==value,'old exact source pre/post: '+key,work)
    inherited=public['inherited_binding']
    need(inherited['parent_id']==bound['parent_id'] and inherited['ten_artifact_sha256']==bound['artifact_sha256'],'same parent and ten artifacts',work)
    need(inherited['point_context_sha256']==bound['context']==protocol['expected_point_context'],'same old context',work)
    need(inherited['complete_ownership']==bound['ownership']==ownership(),'same complete column ownership',work)
    need(inherited['ledger_source_bindings_verified']==bound['old_source_bindings_verified']==117 and inherited['joint_file_identities_verified']==bound['joint_file_identities_verified']==166,'same full upstream audit coverage',work)
    need(inherited['Gram_inherited_not_recomputed'] is True and inherited['full_ledger_family_inherited'] is True and inherited['only_actual_array_decoded']=='w','same mathematical source semantics',work)
    answer=public['output']
    lower,upper,gap,c=(exact(answer[k],work) for k in ('lower','upper','gap','c'))
    need(0<=lower<=upper and delta(upper,lower,work)==gap and c==bound['c']>0,'old exact enclosure/c',work)
    need(answer['full_positive_domain_covered'] is True and answer['all_feasible_kappa'] is True and answer['stored_weight_optimality'] is False,'old exact mathematical domain',work)
    inc(work,'exact_reference_completed')
    return dict(lower=lower,upper=upper,c=c,
                identities={k:identity(ids[k],work) for k in ('exact_public','exact_cost','exact_protocol','exact_request')})


def make_context(bound,ids,sources,numeric,reference,work):
    inc(work,'context_constructions_attempted')
    profile_check(numeric,work)
    source_ids=source_gate(sources,work)
    need(set(ids)==INPUTS,'new complete input roster',work)
    input_ids={k:identity(v,work) for k,v in sorted(ids.items())}
    need(bound['ownership']==ownership() and bound['context_payload']['ownership']==ownership(),'full fixed ownership required',work)
    need(bound['context_payload']['physical_rows']==list(range(4,768)),'physical row correspondence',work)
    need(bound['context_payload']['parent_id']==bound['parent_id'] and bound['context_payload']['ten_artifact_sha256']==bound['artifact_sha256'],'parent payload semantic identity',work)
    need(bound['context_payload']['h_source']==input_ids['forward'] and bound['context_payload']['w_archive']==input_ids['coefficients'] and bound['context_payload']['gram_and_c_witness']==input_ids['joint_witness'],'context source semantics',work)
    need(bound['context_payload']['gram_order']==['a0','a1','v'] and bound['context_payload']['h_semantics']=='max(0, full canonical affine lines) on [0,1]; u=0 is envelope-only','geometry/domain semantics',work)
    need(bound['context_payload']['core_sha256']==OLD_CORE_SHA and digest(bound['context_payload'])==bound['context'],'unchanged parent context',work)
    payload=dict(schema='hepta.interval-point.actual-context.v1',parent_context=bound['context_payload'],
        parent_context_sha256=bound['context'],ownership=ownership(),physical_rows=list(range(4,768)),
        parent_id=bound['parent_id'],ten_artifact_sha256=bound['artifact_sha256'],
        all_input_identities=input_ids,all_source_identities=source_ids,numeric_profile=numeric,
        exact_reference_identities=reference['identities'],reference_usage='overlap only; no tightening of new solver bounds')
    inc(work,'context_constructions_completed')
    return payload,digest(payload)


def check_answer(answer,bound,reference,work):
    inc(work,'answer_checks_attempted')
    need(answer['schema']=='hepta.interval-point.solve.v1' and answer['status']=='bounded_all_feasible_kappa_ideal_family','new answer schema/status',work)
    for k in ('lower','upper','gap','c','best_u','target_gap','squared_distance_to_unique_u_minimizer_upper'):
        need(type(answer[k]) is F,'exact answer field: '+k,work)
    lower,upper,gap,c=(answer[k] for k in ('lower','upper','gap','c'))
    need(0<=lower<=upper and delta(upper,lower,work)==gap and c==bound['c']>0,'new enclosure/c consistency',work)
    need(lower<=reference['upper'] and reference['lower']<=upper,'same-family reference overlap failed',work)
    need(answer['target_gap']==F(1,1000000) and type(answer['target_gap_met']) is bool and answer['target_gap_met']==(gap<=F(1,1000000)),'exact target/gap classification',work)
    lo,hi=answer['bracket']
    need(type(lo) is F and type(hi) is F and 0<lo<=hi<=1 and 0<answer['best_u']<=1,'new point/bracket domain',work)
    need(answer['squared_distance_to_unique_u_minimizer_upper']==gap/c,'distance bound',work)
    need(answer['full_positive_domain_covered'] is True and answer['all_feasible_kappa'] is True and answer['stored_weight_optimality'] is False,'new mathematical scope',work)
    term=answer['termination']
    need(term in ('endpoint_optimum','target_gap','derivative_uncertain','round_budget'),'termination enum',work)
    if term=='endpoint_optimum':need(lo==hi==1,'endpoint position',work)
    if term=='target_gap':need(answer['target_gap_met'] is True,'false precision claim',work)
    if term=='derivative_uncertain':
        need(answer['derivative_uncertain_observed'] is True and not answer['target_gap_met'] and lo<hi,'uncertain bounds must remain',work)
    if term=='round_budget':need(answer['midpoint_rounds_completed']==96 and not answer['target_gap_met'],'round budget classification',work)
    need(answer['initial_distribution_measured'] is False and answer['initial_serialization_measured'] is True and answer['physical_network_measured'] is False,'physical/logical accounting semantics',work)
    need(all(answer[k]==0 for k in ('exact_query_fallbacks','model_forwards','NPZ_reads','candidate_constructions','physical_network_operations')),'core operation scope',work)
    inc(work,'answer_checks_completed')


def root_review(review,sources,ids,numeric,request_id,work):
    inc(work,'root_review_checks_attempted')
    need(review['schema']=='hepta.interval-point.actual-root-review.v1' and review['accepted_for_one_actual'] is True and review['request_id']==request_id,'root source review identity',work)
    executable=('arithmetic','point','solver','parent_binding','adapter_binding','runner','operator','operator_helpers')
    need(review['source_sha256']=={k:sources[k]['sha256'] for k in executable},'root reviewed source set',work)
    need(review['input_identities']=={k:identity(v,work) for k,v in sorted(ids.items())},'root reviewed input set',work)
    need(canonical(review['numeric_profile'])==canonical(numeric)==canonical(NUMERIC),'root reviewed numeric profile',work)
    inc(work,'root_review_checks_completed')
