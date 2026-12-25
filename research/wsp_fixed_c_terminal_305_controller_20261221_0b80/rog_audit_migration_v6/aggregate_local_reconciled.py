"""Once-only saved-scalar aggregation with explicit Colab/local provenance.

No graph, Actor, policy, LP, DP, random source or provider is executed here.
The original bounded summary/gate functions are imported only after their full
frozen source manifest and the original local driver's durable H receipts pass.
"""
from collections import Counter
import os
from pathlib import Path
import resource
import sys
import time

sys.dont_write_bytecode = True
sys.set_int_max_str_digits(20000)
sys.path.insert(0, str(Path(__file__).resolve().parent))
import migration_common_ordered as m
import verify_local_ordered as v


def bounds():
    resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))


def tool_object(raw):
    value = m.unique(raw)
    if value.get('status') == 'fulfilled':
        value = value['value']
    m.need(isinstance(value, dict) and value.get('isError') is not True,
           'successful original H tool envelope')
    structured = value.get('structuredContent')
    if structured is not None:
        m.need(isinstance(structured, dict), 'H structured object')
        return structured
    content = value.get('content')
    m.need(isinstance(content, list) and content and
           content[0].get('type') == 'text' and type(content[0].get('text')) is str,
           'original H JSON text envelope')
    value = m.unique(content[0]['text'])
    m.need(isinstance(value, dict), 'original H JSON object')
    return value


def driver_terminal(protocol):
    names = ('H_DRIVER_ORDERED_START_RAW.json', 'H_DRIVER_ORDERED_STATUS_RAW.json', 'H_DRIVER_ORDERED_READ_RAW.json')
    admission_raw = m.read(m.ROOT / 'AGGREGATE_RECONCILIATION_FROZEN.json', 1 << 20)
    admission = m.unique(admission_raw)
    m.need(admission['event'] == 'fixed-c-v6-saved-aggregate-launch-reconciliation' and
           admission['scientific_execution_count'] == 0 and
           admission['actual_driver_protocol'] == m.pin(m.read(m.ROOT / 'PROTOCOL_ORDERED_FROZEN.json')),
           'fixed saved-result receipt admission, no science rerun')
    for name, expected in admission['source_files'].items():
        m.read(m.ROOT / name, 4 << 20, expected)
    raw = {name: m.read(m.ROOT / 'control' / name, 4 << 20,
                       admission['driver_receipts'][name]) for name in names}
    start, status, read = (tool_object(raw[name]) for name in names)
    job = start['job']
    m.need(job['host'] == 'rog' and job['args'] == ['-c', protocol['h_command']] and
           job['idempotency_key'] == protocol['h_idempotency_key'] and
           start['reused'] is False and job['id'] == admission['actual_driver_job_id'] and
           job['launch_state'] == 'launch_unknown' and start['launch'] == dict(
               automatic_retry=False, job_id=job['id'], outcome='unknown',
               reconcile_via='process_status', state='launch_unknown', status_authoritative=False),
           'unchanged original unknown-start identity; durable success still mandatory below')
    job_id = job['id']
    m.need(type(job_id) is str and job_id and status['job_id'] == read['job_id'] == job_id and
           status['state'] == 'succeeded' and status['exit_code'] == 0 and
           status['timed_out'] is False and status['cancelled'] is False and
           status['output_complete'] is True and status['output_durable'] is True and
           status['terminal_publication_confirmed'] is True,
           'original H durable success before any saved audit decode')
    streams = {}
    for name in ('stdout', 'stderr'):
        record = read[name]
        m.need(type(record['bytes_hex']) is str and len(record['bytes_hex']) <= 8 << 20,
               'bounded original H log byte encoding')
        data = bytes.fromhex(record['bytes_hex'])
        size = record['size']
        m.need(type(size) is int and 0 <= size <= 4 << 20 and record['offset'] == 0 and
               record['eof'] is True and record['next_offset'] == size == len(data) and
               status['log_bytes'][name]['seen'] == status['log_bytes'][name]['stored'] == size and
               status['log_synced'][name] is True and status['log_truncated'][name] is False and
               status['log_errors'][name] is None, 'complete durable original H log range')
        streams[name] = m.pin(data)
    return dict(job_id=job_id, host='rog', idempotency_key=job['idempotency_key'],
                request_digest=job['request_digest'], executable=job['executable'],
                raw_receipts={name: m.pin(body) for name, body in raw.items()},
                complete_streams=streams, output_durable=True, exit_code=0,
                original_start_state='launch_unknown', original_start_rewritten=False,
                reconciled_by_same_job_authoritative_durable_success=True,
                receipt_admission=m.pin(admission_raw),
                role='supervisor of local audit children; not a Colab execution')


def audit_report_checks(report, batch, binding, index, seal_raw, seal, manifest, c):
    m.need(report['event'] == c.EVENT and report['phase'] == 'audit' and
           report['request_id'] == batch['request_id'] and report['batch_input'] == batch['batch'] and
           report['entry_sha256'] == manifest['entry']['sha256'] and
           report['modules'] == manifest['modules'] and
           report['runtime_identity_sha256'] == binding['runtime_identity_sha256'] and
           report['input_attestation_sha256'] == binding['before_attestation_sha256'] and
           report['resources_sha256'] == binding['resources_sha256'],
           'unchanged original per-batch audit/source/receipt bindings')
    inventory = {row['name']: row for row in batch['private_inventory']}
    m.need(report['payload_input'] == {key: inventory['PAYLOAD.zip'][key]
                                      for key in ('bytes', 'sha256')} and
           report['global_release'] == dict(global_seal=m.pin(seal_raw),
               candidate_artifact=seal['batches'][index]['artifact'],
               all_case_byte_pins_verified_before_law_read=True),
           'same five-input payload and complete pre-audit candidate seal')
    m.need(all(row['permitted'] is True for row in report['source_open_audit']) and
           all(report['counts'][key] == 0 for key in ('Actor', 'Bellman_max_DP', 'new_worlds')),
           'original scientific read/work boundary')
    for value in report['counts'].values():
        m.need(type(value) is int and value >= 0, 'exact original nonnegative work count')


def main():
    bounds()
    os.umask(0o077)
    start, cpu = time.monotonic(), time.process_time()
    m.need(m.ROOT == m.EXPECTED_ROOT, 'fixed owned aggregate root')
    output = m.ROOT / 'aggregate_reconciled_once'
    m.mkdir(output)
    current, row_count = None, 0
    try:
        protocol, protocol_raw, ready = m.frozen_protocol()
        m.create(output / 'START.json', m.jb(dict(event=m.EVENT, protocol=m.pin(protocol_raw),
            pid=os.getpid(), time=time.time(), saved_output_only=True, retry_permitted=False)))
        h_binding = driver_terminal(protocol)
        end_raw = m.read(m.ROOT / 'control' / 'run_ordered_once' / 'END.json', 1 << 20)
        end = m.unique(end_raw)
        m.need(end['complete'] is True and end['event'] == m.EVENT and
               end['protocol'] == m.pin(protocol_raw) and end['cases'] == 289 and
               end['reused_a00_cases'] == 16 and end['source_inputs_unchanged'] is True and
               end['outer_H_durable_success_still_required'] is True and
               end['aggregate_quality_gate_not_evaluated'] is True and
               [row['batch_index'] for row in end['completed']] == list(range(1, 20)) and
               not (m.ROOT / 'control' / 'run_ordered_once' / 'STOPPED.json').exists(),
               'one complete local parent run, not partial or stopped work')
        c, official, manifest, source_raw = m.load_originals()
        from seal_construct import verify_job
        from aggregate import summaries
        from bounded_aggregate import (Budget, MAX_REPORT_BYTES, METADATA_RESERVE_BYTES,
            OTHER_SUMMARY_RESERVE_BYTES, compact_saved_row, gate_without_aggregate_denominators)
        budget = Budget(start)
        prepared_raw = m.read(m.ROOT / 'metadata' / 'ORIGINAL_AUDIT_PREPARED.json', 1 << 20, m.PREPARED_SHA)
        prepared = m.unique(prepared_raw)
        seal_raw = m.read(m.ROOT / 'metadata' / 'GLOBAL_SEAL.json', 4 << 20, m.SEAL_SHA)
        seal = m.unique(seal_raw)
        retirement_raw = m.read(m.ROOT / 'metadata' / 'A01_FINAL_ROUTER_RECORD.json', 65536)
        retirement = m.verify_retirement(retirement_raw)
        _metadata, cases = c.load_master(m.ROOT / 'metadata' / 'DATA_INTERFACE_PLAN.json')
        m.need(prepared['schema'] == 'fixed-c-prepared-batches-v2' and prepared['phase'] == 'audit' and
               prepared['event'] == seal['event'] == c.EVENT and
               prepared['source_manifest'] == m.pin(source_raw) and
               prepared['global_seal'] == m.pin(seal_raw) and prepared['exact_case_count'] == 305 and
               [row['batch_index'] for row in prepared['batches']] == list(range(20)) and
               seal['all_305_cases_sealed'] is True and seal['unknown_jobs'] == [] and
               [row['index'] for row in seal['cases']] == list(range(305)) and
               [row['batch_index'] for row in seal['batches']] == list(range(20)),
               'same complete original 305 scientific/preparation/seal axis')
        # Continuation below never reads graph inputs or calls the scientific Entry.
        old_item_raw = m.read(m.ROOT / 'metadata' / 'A00_RECEIPT_ITEM.json', 65536)
        old_item = m.unique(old_item_raw)
        old_verified_raw = m.read(m.ROOT / 'metadata' / 'A00_VERIFIED.json', 65536)
        old_verified = m.unique(old_verified_raw)
        rows, bindings, original_root_results = [], [], []
        jobs, scientific_batches = set(), set()
        counts = Counter()
        local_verified_pins = []
        for index, batch in enumerate(prepared['batches']):
            current = index
            budget.check()
            axis = cases[index * 16:min(305, (index + 1) * 16)]
            if index == 0:
                raw, _docs, binding = verify_job(old_item, batch, manifest, 'audit')
                artifact = raw['result']
                report, decoded = c.read_case_archive(artifact, index, axis)
                m.need(old_item['batch_index'] == old_verified['batch_index'] == 0 and
                       old_verified['artifact'] == m.pin(artifact) and
                       old_verified['binding'] == binding and old_verified['cases'] == 16 and
                       old_verified['receipt_item'] == m.pin(old_item_raw) and
                       old_verified['original_counts'] == report['counts'] and
                       old_verified['all_required_original_audit_receipt_checks_passed'] is True and
                       old_verified['own_runtime_released'] is True,
                       'a00 original nine-role verification reused without reexecution')
                origin = 'formal_colab_reused'
            else:
                row, completed = ready['batches'][index - 1], end['completed'][index - 1]
                m.need(row['batch_index'] == completed['batch_index'] == index and
                       completed['path'] == str(Path(row['directory']) / 'VERIFIED.json'),
                       'exact local completed-slot metadata identity')
                verified_raw = m.read(Path(completed['path']), 1 << 20, completed)
                verified = m.unique(verified_raw)
                artifact, report, decoded, binding = v.result_bytes(
                    row, batch, axis, seal, manifest, c, official)
                m.need(verified['batch_index'] == index and
                       verified['local_execution_id'] == row['local_execution_id'] and
                       verified['scientific_batch_id'] == batch['request_id'] and
                       verified['artifact'] == m.pin(artifact) and verified['binding'] == binding and
                       verified['cases'] == len(axis) == len(decoded) and
                       verified['counts'] == report['counts'] and
                       verified['outcomes'] == dict(Counter(value['outcome'] for _, value, _ in decoded)) and
                       m.pin(m.jb(verified['actual_local_child_cost'])) == binding['end'] and
                       verified['aggregate_quality_gate_not_evaluated'] is True,
                       'original local VERIFIED metadata equals full saved-result recheck')
                local_verified_pins.append(dict(batch_index=index, **m.pin(verified_raw)))
                origin = 'rog_local_supervised_process'
            audit_report_checks(report, batch, binding, index, seal_raw, seal, manifest, c)
            m.need(binding['job_id'] not in jobs and batch['request_id'] not in scientific_batches,
                   'unique selected scientific and real execution identities')
            jobs.add(binding['job_id'])
            scientific_batches.add(batch['request_id'])
            counts.update(report['counts'])
            for (record, value, expanded_pin), case in zip(decoded, axis):
                m.need(value['index'] == case['index'] and value['case_id'] == case['case_id'] and
                       value['group'] == case['group'] and value['split'] == case['split'],
                       'unfiltered original case/group/split axis')
                if value['outcome'] == 'AUDITED':
                    m.need(value['candidate_outcome'] == seal['cases'][case['index']]['record']['outcome'] and
                           value['extra_price'] == '0' and value['production_NDU'] is False and
                           value['all_state_gate_claim'] is False and
                           value['independent_law_used_for_construction'] is False,
                           'original frozen-candidate and scientific-scope claims')
                budget.check()
                rows.append(compact_saved_row(value, case, budget))
                row_count += 1
                original_root_results.append(dict(index=case['index'], case_id=case['case_id'],
                    batch_index=index, execution_origin=origin, artifact=m.pin(artifact),
                    record=record, expanded_json=expanded_pin,
                    original_exact_per_root_result_unchanged=True))
            bindings.append(dict(batch_index=index, execution_origin=origin,
                                 cases=len(axis), binding=binding))
        m.need([row['index'] for row in rows] == list(range(305)) and
               len(jobs) == len(scientific_batches) == len(bindings) == 20 and
               sum(row['cases'] for row in bindings[1:]) == 289,
               'complete mixed-origin 305 audit axis without duplicate/replaced worlds')
        budget.check()
        all_optimal = seal['all_305_optimal']
        gate, gate_proof = gate_without_aggregate_denominators(rows, all_optimal)
        result = dict(schema='fixed-c-terminal-305-mixed-origin-result-v6', event=c.EVENT,
            migration_event=m.EVENT, complete_verified_mixed_origin_audit_axis=True,
            complete_formal_audit_axis=False,
            execution_origin_counts=dict(formal_colab_batches=1, reused_formal_colab_worlds=16,
                                         local_supervised_batches=19, local_supervised_worlds=289),
            actual_worlds=305, all_candidates_optimal=all_optimal,
            all_worlds_audited=gate_proof['all_audited'], frozen_root_research_gate=gate,
            exact_gate_proof=gate_proof, production_NDU_qualified=False,
            original_196_weight_equivalence=False, extra_price='0',
            all_state_nonregression_claim=False, fixed_C_information_policy=True,
            new_control_capacity='terminal-cell retention probability; at most one fractional own cell',
            source_manifest=m.pin(source_raw), candidate_global_seal=m.pin(seal_raw),
            audit_prepared_index=m.pin(prepared_raw), local_protocol=m.pin(protocol_raw),
            local_prepared=protocol['prepared_local'], local_driver_end=m.pin(end_raw),
            local_H_driver=h_binding, local_VERIFIED_records=local_verified_pins,
            legacy_a00_receipt_item=m.pin(old_item_raw), legacy_a00_verified=m.pin(old_verified_raw),
            retired_provider_history=dict(original_receipt=m.pin(retirement_raw),
                request_id=retirement['request_id'], current_state='REJECTED',
                phase='allocation_absent', historical_allocation_outcome='unknown',
                original_request_replayed=False),
            work_counts=dict(counts), verified_mixed_origin_bindings=bindings,
            formal_bindings=[bindings[0]['binding']],
            local_bindings=[row['binding'] for row in bindings[1:]],
            original_exact_per_root_results=original_root_results,
            original_per_root_values_or_probabilities_rewritten=False,
            cross_world_statistics_do_not_determine_the_qualification_gate=True,
            missing_external_price=True, original_NDU_objective_not_instantiated=True,
            CVaR_mean_scope='arithmetic mean of per-world CVaR, not mixture-distribution CVaR',
            controller_new_Actor=0, controller_new_DP=0, controller_new_LP=0,
            controller_provider_calls=0, fabricated_colab_receipts=0,
            actual_local_execution_is_not_formal_provider_authentication=True,
            original_aggregate_exit0_and_complete_output_still_required=True)
        mandatory_raw = c.jb(result)
        m.need(len(mandatory_raw) <= METADATA_RESERVE_BYTES, 'unchanged mandatory exact-result reserve')
        budget.output_remaining = min(3 << 20, MAX_REPORT_BYTES - len(mandatory_raw) -
                                      OTHER_SUMMARY_RESERVE_BYTES)
        result['summaries'] = summaries(rows, budget)
        result['aggregation_limits'] = budget.report_limits()
        result['aggregation_CPU_seconds_before_output'] = time.process_time() - cpu
        result['aggregation_wall_seconds_before_output'] = time.monotonic() - start
        raw = c.jb(result)
        m.need(len(raw) <= MAX_REPORT_BYTES, 'unchanged complete 4MiB aggregate cap, no truncation')
        result_pin = m.create(output / 'RESULT.json', raw)
        m.need(time.process_time() <= 60 and time.monotonic() - start < 90,
               'aggregate resources through result fsync')
        m.create(output / 'END.json', m.jb(dict(event=m.EVENT, complete=True, result=result_pin,
            source_manifest=m.pin(source_raw), protocol=m.pin(protocol_raw),
            CPU_seconds_after_RESULT_fsync=time.process_time(),
            wall_seconds_after_RESULT_fsync=time.monotonic() - start,
            aggregate_exit0_still_required=True, provider_calls=0, scientific_calls=0)))
        descriptor = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        print(m.jb(dict(result=result_pin, frozen_root_research_gate=gate,
            unsupported_statistic_counts=budget.unsupported, production_NDU_qualified=False,
            complete_verified_mixed_origin_audit_axis=True,
            post_fsync_CPU_seconds=time.process_time(),
            post_fsync_wall_seconds=time.monotonic() - start)).decode(), end='', flush=True)
        m.need(time.process_time() <= 60 and time.monotonic() - start < 90,
               'aggregate resources through final stdout flush')
    except BaseException as exc:
        m.create(output / 'STOPPED.json', m.jb(dict(event=m.EVENT, complete=False,
            current_batch=current, compact_rows_completed=row_count,
            error_type=type(exc).__name__, reason=str(exc)[:2048],
            no_retry=True, source_or_results_rewritten=False,
            Actor=0, DP=0, LP=0, provider_calls=0,
            CPU_seconds_at_failure=time.process_time(), wall_seconds_at_failure=time.monotonic()-start)))
        raise


if __name__ == '__main__':
    main()
