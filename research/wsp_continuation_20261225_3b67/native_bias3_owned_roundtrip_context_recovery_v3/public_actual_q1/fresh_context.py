"""Fresh official context and context-bound admission; no work on import.

The only evaluation case is a byte-for-byte saved, qualified extent refusal.
It is not the actual candidate and is not a new numerical oracle. The old
context, receipts, failure and image are never edited or reissued by hand.
"""
import hashlib
import io
import json
import zipfile

NAMES = ('CONTEXT_ORIGINAL.json', 'ADMISSION_WORKLOAD.json', 'ADMISSION_EXPECTED.json')
FAILED_NAMES = ('FIRST_FAILED_RESULT.json', 'FIRST_FAILED_COMPONENT.json',
                'FIRST_FAILED_TERMINAL.json', 'FIRST_FAILED_DIAGNOSIS.json')
FUNCTION = 'apply_bias3_with_exact_radius'
KINDS = ('readbuf', 'readbuf', 'mutbuf', 'mutbuf', 'mutbuf')
COUNTS = {'owned_native_attempts_maximum': 2, 'fresh_contexts_maximum': 1,
          'core_admission_requests_maximum': 1, 'emit_requests_maximum': 1,
          'encoding_check_requests_maximum': 1, 'evaluation_requests_maximum': 1,
          'new_compile_maximum': 2, 'Core_maximum': 2,
          'borrowed_native_maximum': 2, 'oracle': 0, 'model': 0, 'PMF': 0,
          'TEST': 0, 'checkpoint_writes': 0}


def need(value, message):
    if not value:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    need(type(raw) is bytes, 'original immutable bytes')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def copied(value):
    return json.loads(canonical(value))


def bind_preparation(originals, archive_raw, contract):
    """Only saved bytes/schema checking, before opening any Hepta service."""
    need(contract['execution_counts'] == COUNTS, 'explicit fresh admission work')
    spec = contract['fresh_context']
    need(spec['schema'] == 'hepta.bias3-fresh-context-admission.v1' and
         spec['saved_case_index'] == 13 and spec['saved_case_id'] ==
         FUNCTION + ':short_packet' and spec['expected_return_status'] == 3,
         'one predeclared saved noncandidate refusal')
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        saved = {}
        for role, record in spec['archive_members'].items():
            raw = z.read(record['member'])
            need(pin(raw) == record['pin'], 'original admission source: ' + role)
            saved[role] = raw
    need(saved['context'] == originals['CONTEXT_ORIGINAL.json'], 'original context bytes')
    build = json.loads(originals['BUILD_RECEIPT.json'])
    need(pin(saved['context'])['sha256'] == build['context']['sha256'], 'old context reference')
    workload, oracle = (json.loads(saved[name]) for name in ('workload', 'oracle'))
    row = oracle['cases'][13]
    need(len(workload['cases']) == len(oracle['cases']) == 30 and
         row['id'] == spec['saved_case_id'] and row['contract_expected_status'] == 3 and
         row['function'] == workload['cases'][13]['function'] == FUNCTION and
         row['arguments'] == workload['cases'][13]['arguments'], 'original row association')
    workload['cases'] = [workload['cases'][13]]
    need(canonical(workload) + b'\n' == originals['ADMISSION_WORKLOAD.json'] and
         canonical(row['expected_observation']) + b'\n' == originals['ADMISSION_EXPECTED.json'],
         'derived source bytes retain original saved guard and observation')
    need(workload['schema'] == 'hepta.hia.agent.workload.v2' and
         workload['warmup_iterations'] == 0 and workload['repetitions'] == 1 and
         workload['foreign_buffer_exports'] == [{'function': FUNCTION, 'max_buffer_bytes': 3168}],
         'one zero-warmup repeated-once borrowed-buffer workload')
    initial = [bytes.fromhex(x['bytes_hex']) for x in row['arguments']]
    need(tuple(map(len, initial)) == (55, 32, 32, 3168, 8), 'original extent-refusal shape')
    expected = {'status': 'returned', 'values': [3], 'buffers': [
        {'argument': k, 'kind': KINDS[k], 'byte_length': len(raw),
         'sha256': pin(raw)['sha256']} for k, raw in enumerate(initial)]}
    need(row['expected_observation'] == expected, 'all saved refusal bytes unchanged')
    old_context = json.loads(saved['context'])
    need(old_context['budget'] == spec['unchanged_context_budget'] and
         old_context['budget']['max_total_wall_ms'] == 60000 and
         old_context['budget']['max_native_wall_ms'] == 10000 and
         old_context['budget']['max_memory_bytes'] == '268435456' and
         old_context['budget']['max_core_steps_per_case'] == 10000000 and
         old_context['installation'] == contract['expected_installation'],
         'same context budgets and installation; no deadline extension')
    failed, component, terminal = (json.loads(originals[n]) for n in FAILED_NAMES[:3])
    need(terminal['job_id'] == spec['failed_producer']['job_id'] and
         terminal['launch_nonce'] == spec['failed_producer']['launch_nonce'] and
         terminal['state'] == 'failed' and type(terminal['exit_code']) is int and
         terminal['exit_code'] == 1 and terminal['cancelled'] is False and
         terminal['timed_out'] is False and all(terminal[k] is True for k in
         ('output_complete', 'output_durable', 'terminal_publication_confirmed')),
         'preserved complete first failure, not an unknown prior invocation')
    need(failed['passed'] is False and failed['operation_key'] == spec['failed_operation_key'] and
         failed['actual_native_entrypoint_count'] == 0 and failed['active_leases_after'] == 0 and
         failed['database_closed_without_owner_cleanup'] is True and
         failed['all_source_environment_and_inputs_after_match'] is True and
         failed['component_result'] == pin(originals['FIRST_FAILED_COMPONENT.json']),
         'preserved zero-invoke/zero-lease failed source closure')
    need(component['passed'] is False and component['failed_phase'] == 'isolated_kernel_adoption'
         and component['isolated_kernel_slot_adoptions'] == 0
         and component['owned_invoke_attempts'] == 0 and component['actual_native_entrypoint_count'] == 0
         and component['complete_owned_records'] == 0 and component['inverse_attempted'] is False
         and component['cleanup_attempted'] is False and
         'E_HIA_BUDGET' in component['error']['message'] and
         'context total wall budget has expired' in component['error']['message'],
         'the actual old failure preceded all owned activity')
    return {'passed': True, 'saved_guard_case_index': 13, 'saved_guard_expected_status': 3,
            'new_oracle_calls': 0, 'old_context': build['context'],
            'old_failure_retained': True, 'old_owned_invocations': 0, 'old_active_leases': 0,
            'trusted_original_failure_authentication_remains_root_boundary': True}


def refresh(contract, evidence, service, client, old_build, old_metadata,
            captures, capture_artifact, write, result):
    """Official fresh receipts. Any error propagates before owned adoption."""
    old_context = json.loads(evidence['CONTEXT_ORIGINAL.json'])
    expected = json.loads(evidence['ADMISSION_EXPECTED.json'])
    workload = json.loads(evidence['ADMISSION_WORKLOAD.json'])
    candidate = old_build['candidate']
    need(candidate['sha256'] == contract['kernel']['core_sha256'] and
         old_build['context']['sha256'] == pin(evidence['CONTEXT_ORIGINAL.json'])['sha256'],
         'same previously qualified Core and original context')
    with service.store.lock:
        old_row = service.store.db.execute('SELECT * FROM contexts WHERE id=?',
            (old_build['context']['id'],)).fetchone()
        need(old_row is not None, 'retained original context row')
        old_row = dict(old_row)
    original_manifest = json.loads(old_row['artifact'])
    original_context_bytes, _ = capture_artifact(service, original_manifest, 'context', captures)
    need(original_context_bytes == evidence['CONTEXT_ORIGINAL.json'], 'retained original context bytes')
    write('context_refresh/ORIGINAL_CONTEXT_ROW_BEFORE.json', old_row)
    raw_core, _ = capture_artifact(service, candidate, None, captures)
    need(pin(raw_core)['sha256'] == contract['kernel']['core_sha256'], 'same original Core bytes')
    counts = {'artifact_requests': 0, 'context_requests': 0, 'core_admission_requests': 0,
              'emit_requests': 0, 'encoding_check_requests': 0, 'evaluation_requests': 0}
    result['fresh_context_api_attempts'] = counts
    def call(label, tool, arguments, count):
        result['phase'] = 'fresh_context_' + label
        counts[count] += 1
        need(counts[count] == 1, 'no admission retry')
        arguments = {'catalog_sha256': service.catalog_sha256,
                     'request_key': contract['operation_key'] + '/refresh/' + label, **arguments}
        write('context_refresh/' + label + '.intent.json', {'tool': tool, 'arguments': arguments})
        write('context_refresh/' + label + '.before.json', result)
        value = client.result(tool, arguments)
        write('context_refresh/' + label + '.done.json', value)
        return value
    def retained(name, reference, kind):
        raw, metadata = capture_artifact(service, reference, kind, captures)
        write('context_refresh/' + name, raw)
        write('context_refresh/' + name + '.metadata.json', metadata)
        return json.loads(raw)

    art = call('workload', 'hia_artifact', {
        'artifact_profile': service.profiles['artifact'],
        'source': {'kind': 'utf8', 'text': evidence['ADMISSION_WORKLOAD.json'].decode('utf-8')}},
        'artifact_requests')
    need(art['artifact']['sha256'] == pin(evidence['ADMISSION_WORKLOAD.json'])['sha256'] and
         art['execution_authority_granted'] is False, 'original saved guard workload capture')
    created = call('context', 'hia_context', {
        'compiler_profile': old_context['compiler_profile'],
        'target_profile': old_context['target_profile'],
        'baseline_program': old_context['baseline_program'], 'workload': art['artifact'],
        'objective': old_context['objective'], 'budget': copied(old_context['budget'])}, 'context_requests')
    context = created['context']
    need(context != old_build['context'] and context['id'] != old_build['context']['id'] and
         context['sha256'] == created['manifest']['sha256'] and
         created['context_is_execution_authority'] is False, 'official new context, not edited clock')
    current_context = retained('CONTEXT.json', created['manifest'], 'context')
    allowed = {'sampled_at', 'workload'}
    need({k: v for k, v in current_context.items() if k not in allowed} ==
         {k: v for k, v in old_context.items() if k not in allowed} and
         current_context['workload'] == art['artifact'] and
         current_context['sampled_at'] == created['sampled_at'],
         'all non-workload and non-time context fields remain identical')
    result['fresh_context'] = copied(context)
    core = call('core', 'hia_verify', {'context': context, 'candidate': candidate,
        'base_program': None, 'validation_profile': service.profiles['validation'],
        'subject': {'kind': 'core'}, 'claims': ['core_admission']}, 'core_admission_requests')
    need(len(core['checks']) == 1 and core['checks'][0]['claim'] == 'core_admission'
         and core['checks'][0]['status'] == 'proved', 'fresh Core admission')
    retained('CORE_RECEIPT.json', core['verification_receipt'], 'verification-receipt')
    result['new_compile'] = None
    emitted = call('emit', 'hia_emit', {'context': context, 'candidate': candidate,
        'backend_profile': old_build['backend_profile'], 'output_kind': old_build['output_kind'],
        'codegen': copied(old_build['codegen']), 'verification_receipts': [core['verification_receipt']]},
        'emit_requests')
    result['new_compile'] = 1
    new_build = retained('BUILD_RECEIPT.json', emitted['build_receipt'], 'build-receipt')
    image_ref = emitted['native_artifact']
    image, metadata = capture_artifact(service, image_ref, 'native', captures)
    expected_metadata = {**old_metadata, 'context': context}
    need(pin(image) == contract['kernel']['image'] and metadata == expected_metadata and
         new_build['native_artifact'] == image_ref and new_build['context'] == context and
         new_build['candidate'] == candidate and new_build['core_sha256'] == candidate['sha256'] and
         new_build['object_artifact'] == old_build['object_artifact'] and
         new_build['object_sha256'] == old_build['object_sha256'] and
         emitted['native_execution_observed'] is False and emitted['adopted'] is False,
         'same exact Core, object, ELF and all metadata except official fresh context')
    write('context_refresh/KERNEL_METADATA.json', metadata)
    write('context_refresh/KERNEL_IMAGE.so', image)
    result['new_compile'] = None
    encoding = call('encoding', 'hia_verify', {'context': context, 'candidate': candidate,
        'base_program': None, 'validation_profile': service.profiles['validation'],
        'subject': {'kind': 'native_artifact', 'backend_profile': old_build['backend_profile'],
                    'native_artifact': image_ref, 'build_receipt': emitted['build_receipt']},
        'claims': ['encoding_check']}, 'encoding_check_requests')
    result['new_compile'] = 2
    need(len(encoding['checks']) == 1 and encoding['checks'][0]['claim'] == 'encoding_check'
         and encoding['checks'][0]['status'] == 'proved', 'fresh encoding rederivation')
    retained('ENCODING_RECEIPT.json', encoding['verification_receipt'], 'verification-receipt')
    result['new_Core'] = None
    result['new_borrowed_native'] = None
    evaluated = call('evaluate', 'hia_evaluate', {'context': context,
        'baseline_artifact': image_ref, 'candidate_artifact': image_ref,
        'build_receipt': emitted['build_receipt'],
        'verification_receipts': [core['verification_receipt'], encoding['verification_receipt']]},
        'evaluation_requests')
    for k in ('report_complete', 'planned_workload_complete', 'termination_confirmed'):
        need(evaluated[k] is True, 'complete fresh admission: ' + k)
    need(evaluated['outcome'] == 'unchanged' and evaluated['adopted'] is False and
         evaluated['baseline_artifact'] == evaluated['candidate_artifact'] == image_ref,
         'same image admission; no model quality or adoption')
    er = retained('EVALUATION_RECEIPT.json', evaluated['evaluation_receipt'], 'evaluation-receipt')
    m = retained('MEASUREMENTS.json', evaluated['measurements'], 'measurements')
    retained('FULL_COST_LEDGER.json', evaluated['full_cost_ledger'], 'cost-ledger')
    need(er['context'] == m['context'] == context and er['build_receipt'] == emitted['build_receipt']
         and m['workload'] == art['artifact'] and m['planned_cases'] == 1
         and m['planned_workload_complete'] is True and len(m['observations']) == 1,
         'context-bound one-case original evaluation evidence')
    row = m['observations'][0]
    need(row['index'] == 0 and row['function'] == FUNCTION and
         row['arguments'] == workload['cases'][0]['arguments'], 'saved guard actually executed')
    for name in ('baseline_vm', 'candidate_vm', 'baseline_native', 'candidate_native'):
        observation = row[name]
        need({k: observation[k] for k in ('status', 'values', 'buffers')} == expected,
             'full original refusal observation: ' + name)
        if name.endswith('_vm'):
            ledger = observation['ledger']
            need(ledger['program_sha256'] == ledger['input_sha256'] == candidate['sha256'] and
                 ledger['steps'] == 24 and ledger['source_used'] is False and
                 ledger['core_step_policy'] == old_context['core_step_policy'], 'saved 24-tick guard path')
        else:
            need(observation['mismatch'] is False, 'native admission mismatch')
    for side in ('baseline', 'candidate'):
        vm, native = m['reference_runs'][side], m['native_runs'][side]
        need(native['traps'] == [], 'no extra trap subprocess')
        for run in (vm, native['normal']):
            need(run['started'] is True and run['status'] == 'returned' and
                 type(run['returncode']) is int and run['returncode'] == 0 and
                 run['termination_confirmed'] is True and run['report']['complete'] is True and
                 run['report']['completed_cases'] == run['report']['planned_cases'] == 1,
                 'exactly one complete reported case in each runner')
        nr = native['normal']['report']
        need(nr['measured_calls'] == 1 and nr['repetitions'] == 1 and nr['warmup'] == 0,
             'no hidden warmup or repetition')
    result['new_Core'] = 2
    result['new_borrowed_native'] = 2
    result['fresh_admission_passed'] = True
    receipt = {'schema': 'hepta.bias3-fresh-context-admission-result.v1', 'passed': True,
               'original_context': old_build['context'], 'fresh_context': context,
               'same_Core_object_ELF': True, 'native_metadata_only_context_changed': True,
               'original_budget_unchanged': True, 'saved_non_candidate_refusal': True,
               'saved_case_index': 13, 'expected_status': 3, 'api_attempts': copied(counts),
               'new_compile': 2, 'new_Core': 2, 'new_borrowed_native': 2,
               'new_oracle': 0, 'new_model': 0, 'decision': None, 'quality_evaluated': False}
    with service.store.lock:
        after_row = service.store.db.execute('SELECT * FROM contexts WHERE id=?',
            (old_build['context']['id'],)).fetchone()
        need(after_row is not None and dict(after_row) == old_row, 'original context row unchanged')
    write('context_refresh/ORIGINAL_CONTEXT_ROW_AFTER.json', dict(after_row))
    result['fresh_admission_receipt'] = write('context_refresh/ADMISSION_RESULT.json', receipt)
    return new_build, evaluated, core, encoding
