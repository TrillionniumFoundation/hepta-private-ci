"""Join original requests, admission, lowering proof and execution artifacts."""
import base64
from q13_io import parse, pin, require, same, artifact_ref
from q13_capture_plan import CATALOG, STAGES, get_refs
from q13_custody import operation_response, artifact, workload_upload_response
from role_join import ROLES

PROFILES = {
    'compiler_profile': ('hia-compiler-v1', 'd182764194579f7a23cb78f88c245dfe15dd5f3fe993ff237dc5cc95b23ff31f'),
    'target_profile': ('hia-target-v1', '1b899b87637db6848c49d31e6df0b66cde994ee3d2a5a426141bc2468d080dd7'),
    'backend_profile': ('hia-backend-v1', '18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76'),
    'core_validation': ('hia-validation-v1', 'df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b'),
    'native_validation': ('hia-validation_scalar_calls-v1', 'a5e07e3bd9813c1d3672268f82eee911c61f89ea5ddcf743fd909afd4b5c3426'),
    'lowering_profile': ('hia-lowering-v1', '863aec21c079762f40f6d77bf4bda1b05a7e4b5c0a90893b82044f7cc5a8723a'),
}

def profile(value, name):
    label, digest = PROFILES[name]
    require(same(value, {'id': label, 'sha256': digest}), 'unchanged official profile: ' + name)

def stage_chain(audit, batch, items, workload_raw):
    role = 'sum' if batch < 20 else 'affine'; prefix = 'batch_%02d' % batch
    require(set(items) == set(STAGES), 'all seven original service stages')
    requests = {}; responses = {}
    for name in STAGES:
        if name == 'WORKLOAD_ARTIFACT':
            request, response = workload_upload_response(audit, items[name], prefix + '/service/' + name)
        else:
            request, response = operation_response(audit, items[name], prefix + '/service/' + name,
                                                  need_normal=name in ('NATIVE_PROOF', 'EVALUATE'))
        require(request.get('catalog_sha256') == CATALOG, 'same official catalog for each request')
        requests[name] = request; responses[name] = response
    q, r = requests['WORKLOAD_ARTIFACT'], responses['WORKLOAD_ARTIFACT']['result']
    source = q['source']
    if source['kind'] == 'utf8': supplied = source['text'].encode('utf8')
    elif source['kind'] == 'base64': supplied = base64.b64decode(source['data'], validate=True)
    else: raise ValueError('unsupported actual saved artifact upload representation')
    require(supplied == workload_raw and r['artifact']['sha256'] == pin(workload_raw)['sha256'] and
            r['byte_length'] == str(len(workload_raw)), 'exact original 188-case workload bytes')
    workload = r['artifact']; require(artifact_ref(workload), 'actual workload reference')
    q, r = requests['CONTEXT'], responses['CONTEXT']['result']; context = r['context']
    require(same(q['workload'], workload) and q['baseline_program']['sha256'] == ROLES[role][1],
            'context has exact role source Core and saved workload')
    for key in ('compiler_profile', 'target_profile'):
        profile(q[key], key); require(same(q[key], r[key]), 'context profile echo')
    require(type(context['id']) is str and context['id'].startswith('ctx-') and
            r['manifest']['sha256'] == context['sha256'], 'bound context manifest')
    budget = q['budget']
    for key, value in {'max_candidates': 1, 'max_memory_bytes': '536870912',
                       'max_model_tokens': 0, 'max_native_wall_ms': 60000,
                       'max_total_wall_ms': 3600000}.items():
        require(same(budget[key], value), 'unchanged declared context budget: ' + key)
    for name in STAGES[2:]:
        require(same(requests[name]['context'], context), 'one context throughout ' + name)
    q, r = requests['CANDIDATE'], responses['CANDIDATE']['result']
    require(q['change']['kind'] == 'import' and q['change']['format'] == 'core-json' and
            same(q['change']['source'], requests['CONTEXT']['baseline_program']), 'original imported role Core')
    canonical = r['candidate']
    require(artifact_ref(canonical) and r['core_admitted'] is True and r['adopted'] is False,
            'actual canonical Core admission, no adoption')
    for name in ('CORE_ADMISSION', 'EMIT', 'NATIVE_PROOF'):
        require(same(requests[name]['candidate'], canonical), 'same canonical Core request')
    q, r = requests['CORE_ADMISSION'], responses['CORE_ADMISSION']['result']
    profile(q['validation_profile'], 'core_validation')
    require(q['claims'] == ['core_admission'] and q['subject'] == {'kind': 'core'}, 'core admission claim')
    checks = r['checks']; require(len(checks) == 1, 'one original core claim')
    c = checks[0]; profile(c['profile'], 'core_validation')
    require(c['claim'] == 'core_admission' and c['status'] == 'proved' and
            same(c['subject']['candidate'], canonical) and same(c['subject']['context'], context),
            'proved actual core admission in same context')
    core_receipt = r['verification_receipt']
    q, r = requests['EMIT'], responses['EMIT']['result']
    profile(q['backend_profile'], 'backend_profile'); profile(q['codegen']['lowering_profile'], 'lowering_profile')
    require(q['codegen']['kind'] == 'canonical' and q['output_kind'] == 'shared' and
            q['verification_receipts'] == [core_receipt], 'same admitted canonical direct emission')
    require(r['codegen_backend'] == 'hia-direct' and r['external_assembler_used'] is False and
            r['llvm_codegen_used'] is False and same(r['candidate'], canonical), 'actual direct native emission')
    native, build = r['native_artifact'], r['build_receipt']
    require(artifact_ref(native) and artifact_ref(build), 'actual native/build refs')
    q, r = requests['NATIVE_PROOF'], responses['NATIVE_PROOF']['result']
    profile(q['validation_profile'], 'native_validation')
    require(q['claims'] == ['lowering_refinement'] and q['subject']['kind'] == 'native_artifact' and
            same(q['subject']['native_artifact'], native) and same(q['subject']['build_receipt'], build),
            'actual emitted native is the exact lowering subject')
    c = r['checks'][0]; profile(c['profile'], 'native_validation')
    require(c['status'] == 'proved' and same(c['subject']['candidate'], canonical) and
            same(c['subject']['context'], context), 'actual lowering proved')
    q, r = requests['EVALUATE'], responses['EVALUATE']['result']
    require(same(q['candidate_artifact'], native) and same(q['baseline_artifact'], native) and
            same(q['build_receipt'], build) and
            q['verification_receipts'] == [core_receipt, responses['NATIVE_PROOF']['result']['verification_receipt']],
            'same native self baseline with both actual proof receipts')
    refs = get_refs(responses['NATIVE_PROOF'], responses['EVALUATE'])
    audit.check(prefix + ':all-seven-stage-identity-joins', True)
    return {'batch': batch, 'core_role': role, 'source_core_sha256': ROLES[role][1],
            'workload_upload_custody_kind': items['WORKLOAD_ARTIFACT'].get('custody_kind', 'started_original'),
            'context': context, 'context_id': context['id'], 'canonical': canonical,
            'native_artifact': native, 'build_receipt': build, 'workload': workload,
            'objective': requests['CONTEXT']['objective'], 'references': refs,
            'proof_check': c, 'evaluate_request': q, 'evaluate_response': responses['EVALUATE'],
            'lowering_refinement_status': 'proved', 'evaluate_completed': True,
            'candidate_observation_artifact_sha256s': [refs['measurements']['sha256']]}


def full_artifacts(audit, chain, items):
    batch = chain['batch']; prefix = 'batch_%02d/artifacts' % batch
    require(set(items) == {'native_evidence', 'measurements', 'evaluation_receipt', 'cost_ledger'},
            'all four complete artifact categories')
    raw = {}; objs = {}
    for kind in items:
        raw[kind], objs[kind] = artifact(audit, items[kind], chain['references'][kind], prefix + '/' + kind)
    evidence = objs['native_evidence']; validation = evidence['validation']
    require(evidence['outcome'] == 'proved' and evidence['deadline_met'] is True and
            evidence['method'] == 'independent_scalar_call_supplied_elf_validation', 'original full proof outcome')
    require(same(evidence['proof_binding'], {k: v for k, v in chain['proof_check'].items()
                if k not in ('evidence_artifact', 'assumptions_artifact')}), 'complete original proof binding')
    require(evidence['checker_sha256'] == chain['proof_check']['checker']['auxiliary_checker_sha256'],
            'same identified deployed checker')
    require(same(evidence['source_identity'], validation['source_identity']) and
            same(evidence['source_identity'], validation['checker']['source_identity']),
            'full retained checker source identity dictionaries agree')
    require(validation['complete'] is True and validation['ok'] is True and
            validation['status'] == 'smt_validated' and validation['validation_mode'] == 'independent_supplied_bytes',
            'all obligations of original native proof completed')
    require(validation['function'] == ROLES[chain['core_role']][0], 'correct native role export')
    for obj in (evidence['artifact_binding'], validation['subject']):
        require(obj['final_image_sha256'] == chain['native_artifact']['sha256'] and
                obj['input_sha256'] == chain['canonical']['sha256'], 'exact Core/final image proof identity')
    require(same(evidence['artifact_binding']['native_artifact'], chain['native_artifact']) and
            same(evidence['artifact_binding']['build_receipt'], chain['build_receipt']), 'native/build evidence binding')
    obligations = validation['obligations']; queries = evidence['queries']
    require(len(obligations) == len(queries) == 5, 'all five original proof obligations')
    names = ('caller_contract_nonvacuous', 'machine_memory_access_bounds',
             'sysv_stack_alignment_and_preservation', 'all_inputs_reach_a_terminal_model_outcome',
             'core_to_final_image_return_abort_and_caller_bytes')
    for i, (obligation, query) in enumerate(zip(obligations, queries)):
        expected = 'sat' if i == 0 else 'unsat'
        require(obligation['name'] == names[i] and obligation['expected'] == expected and
                obligation['result'] == expected and obligation['reason_unknown'] is None,
                'original obligation result, not a new SMT run')
        require(obligation['query_file'] == query['name'] and
                obligation['query_sha256'] == query['sha256'] == query['artifact']['sha256'],
                'exact stored query identity')
        require(type(obligation['solver_timeout_ms']) is int and
                0 < obligation['solver_timeout_ms'] <= 60000, 'original unchanged solver deadline')
    # Preserve the actual assumptions and non-claims; do not infer broader safety.
    require(chain['proof_check']['global_safety_proved'] is False and
            chain['proof_check']['execution_authority_granted'] is False and
            bool(chain['proof_check']['unproved_obligations']), 'proof scope preserved')
    evaluation = objs['evaluation_receipt']; request = chain['evaluate_request']
    require(evaluation['schema'] == 'hepta.hia.agent.evaluation.v1' and
            evaluation['outcome'] == 'unchanged' and evaluation['adopted'] is False and
            evaluation['net_optimization_benefit_proved'] is False, 'self baseline is not a performance benefit')
    for key in ('context', 'candidate_artifact', 'baseline_artifact', 'build_receipt', 'verification_receipts'):
        require(same(evaluation[key], request[key]), 'evaluation receipt request binding: ' + key)
    for field in ('planned_workload_complete', 'report_complete', 'termination_confirmed'):
        require(evaluation[field] is True, 'complete evaluation receipt')
    for field, kind in (('measurements', 'measurements'), ('full_cost_ledger', 'cost_ledger')):
        require(same(evaluation[field], chain['references'][kind]), 'exact evaluation artifact relation')
    for field in ('candidate_core_sha256', 'baseline_core_sha256'):
        require(evaluation[field] == chain['canonical']['sha256'], 'same canonical Core in receipt')
    ledger = objs['cost_ledger']
    require(ledger['schema'] == 'hepta.hia.agent.cost-ledger.v1' and
            same(ledger['context'], chain['context']) and ledger['entries_truncated'] is False and
            ledger['failed_attempts_retained'] is True and ledger['net_optimization_benefit_proved'] is False,
            'complete observed ledger, failures retained, no benefit claim')
    entries = ledger['entries']; require(type(entries) is list and len(entries) <= 100000, 'bounded full cost entries')
    prior = 0
    for entry in entries:
        sequence = entry['sequence']
        require(type(sequence) is int and sequence > prior and type(entry['tool']) is str and
                type(entry['status']) is str, 'entire original ledger sequence')
        prior = sequence
    chain['measurements_pin'] = pin(raw['measurements'])
    audit.save('batch_%02d/CHAIN.json' % batch, {'batch': batch, 'context': chain['context'],
        'workload_upload_custody_kind': chain['workload_upload_custody_kind'],
        'canonical': chain['canonical'], 'native_artifact': chain['native_artifact'],
        'references': chain['references'], 'native_lowering': 'proved',
        'ledger_entries': len(entries), 'external_costs_complete': ledger['external_costs_complete'],
        'full_search_cost_complete': ledger['full_search_cost_complete'],
        'performance_claim': False, 'proof_assumptions': chain['proof_check']['assumptions'],
        'unproved_obligations': chain['proof_check']['unproved_obligations']})
    audit.check('batch_%02d:four-original-artifacts-complete' % batch, True)
    return raw['measurements'], objs['measurements']
