"""Once-only real static15 pipeline for the saved analytic text words.

The author only compiles this source. A separately published, explicit root
authorization and the actual original environment are required to run it.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import sys
import time
import traceback
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixed_io import compact, identity, mkdir_new, read_exact, write_new, write_json
from fixed_admission import load_manifest, environment, publication, preserve_source, loaded_numerical_files
from runtime_contract import (PROFILE, SOURCE_ROOT, OUTPUT_ROOT, LIMITS,
    EXPECTED_PHASE_CALLS, SUCCESS_NAMED_CALLS, SUCCESS_LOGICAL_CAPTURES)


def error_record(error):
    return {'type': type(error).__name__, 'message': str(error),
            'traceback': traceback.format_exc()}


def main(args):
    started = time.monotonic()
    source = Path(__file__).resolve().parent
    output = Path(args.output)
    if str(source) != SOURCE_ROOT or str(output.absolute()) != OUTPUT_ROOT + '/science':
        raise ValueError('This exact new owned source and output path')
    output = mkdir_new(output)
    resource.setrlimit(resource.RLIMIT_AS, (LIMITS['address_space_bytes_each_process'],) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, tuple(LIMITS['child_CPU_soft_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (LIMITS['archive_bytes'],) * 2)
    store = None
    recorders = {}
    report = None
    error = None
    finalization_errors = []
    body_completed = False
    source_before = env_before = None
    timings = {}

    def mark(label):
        timings[label] = {'wall_seconds': time.monotonic() - started,
                          'process_cpu_seconds': time.process_time()}
        print(json.dumps({'stage': label, **timings[label]}, sort_keys=True), flush=True)

    def deadline(signum, frame):
        raise TimeoutError('Fixed240-second whole science and readback boundary')

    try:
        job = os.environ.get('HEPTA_RUNTIME_JOB_ID')
        if (type(job) is not str or re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job) is None
                or os.environ.get('RUNTIME_PARENT_JOB_ID') != job):
            raise ValueError('Actual same normal identity inherited through the once supervisor')
        if shutil.disk_usage(output).free < LIMITS['free_disk_bytes']:
            raise ValueError('Fixed three-GiB free-space admission')
        source_before = load_manifest(source, args.source_sha256)
        env_before = environment(source)
        controls = publication(source, args.source_sha256, args.publication,
            args.publication_sha256, args.authorization, args.authorization_sha256)
        preserve_source(source, output / 'frozen_source', source_before)
        write_json(output / 'SOURCE_BEFORE.json', source_before)
        write_json(output / 'ENVIRONMENT_BEFORE.json', env_before)
        write_new(output / 'ACTUAL_PUBLICATION.original.json', controls['publication_raw'], 1 << 20)
        write_new(output / 'ACTUAL_AUTHORIZATION.original.json', controls['authorization_raw'], 1 << 20)
        data_raw = read_exact(source / 'DATA_BINDINGS.json', 1 << 20)
        data = json.loads(data_raw)
        parent = source / 'vendor_parent'
        for directory in ('vendor', 'core', 'research', 'runner'):
            sys.path.insert(0, str(parent / directory))
        sys.path.insert(0, str(source / 'vendor_direct'))
        sys.path.insert(0, str(source))
        import numpy as np
        from modal_recording import Recorder, cost
        import mm4_inputs
        import mm4_restore
        import mm4_fees
        import supervised_terminal as terminal_module
        import fixed_inputs
        import fixed_checkpoint
        import fixed_static15
        import fixed_targets
        import fixed_smooth
        from fixed_evidence import Retention
        if np.__version__ != env_before['lock']['numpy_version']:
            raise ValueError('Original exact NumPy version')
        signal.signal(signal.SIGALRM, deadline)
        remaining = LIMITS['work_wall_seconds'] - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError('Admission exhausted the whole science budget')
        signal.setitimer(signal.ITIMER_REAL, remaining)
        store = Retention(output / 'evidence', started=started,
                          seconds=LIMITS['work_wall_seconds'])
        for name, count in EXPECTED_PHASE_CALLS.items():
            work = (cost(decode=8) if name == 'public_restore' else
                    fixed_static15.expected_work() if name == 'fixed_endpoint' else cost())
            recorders[name] = Recorder(work, store.retain, max_calls=count)
        admission = recorders['admission']
        original = admission.call('fixed.complete_saved_metadata_admission', cost(),
                                   fixed_inputs.admit_metadata, str(source), data)

        def admit_public(binding, source_path):
            return mm4_inputs.admit_public_binding(binding, Path(source_path))

        admitted = admission.call('fixed.original_public_binding_admission', cost(),
            admit_public, original['meta']['public_binding'], str(parent))
        load = recorders['public_restore']
        public = mm4_inputs.load_public(admitted, load)
        base, kernel = mm4_restore.load(admitted, recorder=load)
        store.snapshot('fixed.complete_original_public_and_old23_kernel_return',
            {'admitted': admitted, 'public': public, 'base': base, 'kernel': kernel,
             'ledger': load.record()}, compare=True)
        restored = fixed_checkpoint.restore_candidate(base, kernel, source, data,
            original['old_checkpoint_source_metadata'], recorder=recorders['owner_restore_and_replace'])
        owner, control = restored['owner'], restored['control']
        fee_rec = recorders['fees']
        fee_source = hashlib.sha256(read_exact(parent / 'bindings/ORIGINAL_T_FEE_CONTRACT.txt', 65536)).hexdigest()
        price = fee_rec.call('fixed.original_fee_policy', cost(), mm4_fees.policy, fee_source)
        fees = tuple(fee_rec.call('fixed.original_row_fee', cost(), mm4_fees.per_row, packet, price)
                     for packet in public['packets'])
        store.snapshot('fixed.original_fee_policy_and_all_row_fee_words', {'price': price, 'fees': fees})
        write_json(output / 'ADMISSION.json', {
            'schema': 'ndu.direct-text.fixed-static15.actual-admission.v1',
            'profile': PROFILE, 'source_manifest_sha256': args.source_sha256,
            'data_bindings': identity(data_raw), 'publication': controls['publication_pin'],
            'authorization': controls['authorization_pin'], 'limits': LIMITS,
            'original_after': data['original_after_metadata'],
            'original_base_identity': base.identity, 'original_kernel_identity': kernel.source_id,
            'actual_new_actuator_identity': owner.identity, 'actual_new_critic_identity': control.identity,
            'only_text_parameter_words_replaced': 6392,
            'all_other_original_parameter_words_unchanged': True,
            'historically_exposed_development': True, 'new_N7_or_prospective_access': False,
            'new_encoder_native_training_FD_calls': 0,
            'expected_phase_calls': EXPECTED_PHASE_CALLS, 'expected_success_named_calls': SUCCESS_NAMED_CALLS})
        write_json(output / 'LOADED_FILES_BEFORE.json', loaded_numerical_files(source))
        mark('admitted_original_words_and_fixed_candidate')
        endpoint = recorders['fixed_endpoint']
        rows, closed = fixed_static15.generate(base, owner, public,
                                               recorder=endpoint, store=store, output=output)
        mark('new_two_bundle_eight_payload_typed_and_byte_seal')
        comparison_rec = recorders['saved_reference_comparison']
        saved = fixed_inputs.load_reference(source, data, recorder=comparison_rec)
        comparison = comparison_rec.call('fixed.compare_752_logits_and_original_payloads', cost(),
                                         fixed_inputs.compare_reference, rows, saved, original['meta'])
        comparison_json = dict(comparison)
        comparison_json['row_checks'] = [dict(row,
            actual_features=row['actual_features'].hex(),
            actual_original_selected_head=row['actual_original_selected_head'].hex())
            for row in comparison['row_checks']]
        write_json(output / 'REFERENCE_WORDS_AND_OLD_PAYLOADS.json', comparison_json)
        if comparison['passed'] is not True:
            raise ValueError('Actual original752 logits or unchanged I/A/V payload identity differs')
        exports = fixed_targets.load_after_seal(original['exposed_export_dependencies'], public,
            owner.source_manifest_sha256, rows=rows, closed=closed, store=store,
            recorder=recorders['exposed_exports'])
        cache = exports['cache']
        bindings = tuple(terminal_module.TargetBinding(**value).validate() for value in exports['binding_values'])
        terminal = terminal_module.SmoothTerminal(fixed_targets.TERMINAL_SOURCE, bindings).validate()
        if terminal.identity != exports['expected_terminal_identity']:
            raise ValueError('The unchanged original frozen supervision definition')
        for i, binding in enumerate(bindings):
            old = saved['raw_after_' + str(i)]
            if (tuple(old['labels']) != binding.text_labels
                    or tuple(old['selected_positions']) != binding.text_positions):
                raise ValueError('Reference labels must equal the unchanged exposed terminal labels')
        fixed_definition_raw = compact(terminal.definition)
        write_new(output / 'TERMINAL_DEFINITION.json', fixed_definition_raw, 2 << 20)
        write_json(output / 'EXPOSED_EXPORT_ADMISSION.json', exports['evidence'])
        hard = fixed_static15.score(base, owner, public, rows, closed, fees, cache,
                                     recorder=endpoint, store=store)
        smooth = fixed_smooth.forward(base, owner, rows, fees, terminal,
            recorder=recorders['original_smooth_forward'], store=store)
        fixed_checkpoint.require_frozen(base, kernel, owner, control, restored['frozen'])
        if compact(terminal.definition) != fixed_definition_raw:
            raise ValueError('Frozen terminal definition changed during original forward')
        report = {'schema': 'ndu.direct-text.fixed-static15.result.v1', 'profile': PROFILE,
            'execution_passed': False, 'source_manifest_sha256': args.source_sha256,
            'original_direct_archive': data['original_direct_archive'],
            'reference_result': {k: data['files']['reference_result'][k] for k in ('bytes', 'sha256')},
            'candidate_parameters': {name: {k: data['files'][name][k] for k in ('bytes', 'sha256')}
                                     for name in ('T_weight', 'T_bias')},
            'original_actuator_identity': restored['old_owner'].identity,
            'original_critic_identity': restored['old_control'].identity,
            'new_actuator_identity': owner.identity, 'new_critic_identity': control.identity,
            'base_identity': base.identity, 'kernel_identity': kernel.source_id,
            'fixed_episodes': ['P18_08', 'P31_06'], 'fixed_mask': 15,
            'bundles': 2, 'hard_payloads': 8, 'text_logits_compared_by_raw_F64_words': 752,
            'text_slots_correct': 8, 'I_A_V_payloads_same_as_old_after': 6,
            'hard_context_value': hard['value'],
            'new_hard_per_row_complete_scores': hard['scores'],
            'old_after_static15_per_row_complete_saved_scores': tuple(
                next(b for b in row['bundles'] if b['key'] == ['static', 15])
                for row in original['meta']['hard_after']['rows']),
            'hard_exact_net_fractions': hard['exact_net_fractions'],
            'smooth_context_value': smooth['returned']['value'],
            'new_original_smooth_terminal_row_values': tuple(v['value'] for v in smooth['terminals']),
            'old_after_hard_context_value': original['meta']['old_reader_result']['after_hard_static15_CE'],
            'old_after_smooth_context_value': original['meta']['old_reader_result']['after_smooth_static15_CE'],
            'fee_policy': price, 'fees': fees, 'terminal_definition_identity': terminal.identity,
            'target_cache': cache.record(), 'generation_close': closed,
            'new_private_original_target_file_reads': 0, 'exposed_export_file_reads': 3,
            'native_encoder_training_FD_parameter_reverse_calls': 0,
            'two_original_smooth_provider_output_gradients_returned': True,
            'eight_character_match_not_assumed_whole_text_or_joint_reward_gain': True,
            'no_blind_holdout_or_N7_claim': True,
            'execution_pass_does_not_require_or_claim_reward_gain': True,
            'ordinary_F64_not_IEEE_error_enclosure': True}
        store.snapshot('fixed.complete_pipeline_return_before_final_checks',
            {'report': report, 'hard': hard, 'smooth': smooth,
             'comparison': comparison, 'rows': rows}, compare=True)
        phases = {name: rec.record() for name, rec in recorders.items()}
        for name, rec in recorders.items():
            if (rec.failed or len(rec.rows) != EXPECTED_PHASE_CALLS[name]
                    or rec.reserved != rec.limits or rec.returned_work != rec.limits
                    or any(not all(row[k] is True for k in
                        ('reservation_accepted', 'request_retained', 'operator_entered', 'returned', 'return_retained'))
                           for row in rec.rows)):
                raise ValueError('Exact complete declared named calls and retained frontier: ' + name)
        if sum(len(rec.rows) for rec in recorders.values()) != SUCCESS_NAMED_CALLS:
            raise ValueError('Exactly201 named calls, distinct from snapshots and internal scalar work')
        if cache.record()['cache_reuses'] != 1 or cache.record()['failed']:
            raise ValueError('One unchanged exposed target reuse after the new eight-payload seal')
        report['actual_named_calls'] = SUCCESS_NAMED_CALLS
        report['phase_counts'] = {name: len(rec.rows) for name, rec in recorders.items()}
        store.snapshot('fixed.complete_phase_ledgers', phases)
        if len(store.entries) != SUCCESS_LOGICAL_CAPTURES:
            raise ValueError('402 request/return captures plus56 fixed extra snapshots')
        report['actual_logical_captures'] = len(store.entries)
        source_after = load_manifest(source, args.source_sha256)
        env_after = environment(source)
        if source_after != source_before or env_after != env_before:
            raise ValueError('Exact source and selected environment words changed')
        write_json(output / 'SOURCE_AFTER.json', source_after)
        write_json(output / 'ENVIRONMENT_AFTER.json', env_after)
        write_json(output / 'LOADED_FILES_AFTER.json', loaded_numerical_files(source))
        mark('all_original_hard_smooth_and_saved_word_comparisons_returned')
        close = store.close()
        report['complete_retention_close'] = close
        report['execution_passed'] = True
        write_json(output / 'RESULT.json', report)
        body_completed = True
        mark('all_typed_graphs_and_raw_blobs_fully_read_back')
    except BaseException as exc:
        error = error_record(exc)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if error is not None and store is not None:
            try:
                store.abort(error)
            except BaseException as exc:
                finalization_errors.append({'stage': 'retention_abort', **error_record(exc)})
        def final_save(name, value):
            try:
                write_json(output / name, value)
            except BaseException as exc:
                finalization_errors.append({'stage': name, **error_record(exc)})
        final_save('FINAL_CALLS.json', {name: rec.record() for name, rec in recorders.items()})
        final_save('TIMING.json', timings)
        if source_before is not None and not (output / 'SOURCE_AFTER.json').exists():
            try:
                final_save('SOURCE_AFTER.json', load_manifest(source, args.source_sha256))
            except BaseException as exc:
                finalization_errors.append({'stage': 'source_after_read', **error_record(exc)})
        if error is not None:
            final_save('FAILED_PREFIX.json', {'passed': False, 'error': error,
                'body_completed': body_completed, 'report_if_returned': report,
                'named_attempts': sum(len(rec.rows) for rec in recorders.values()),
                'source_before': source_before, 'actual_retention_ACKs': len(store.entries) if store else 0,
                'retention_pending': store.pending if store else None,
                'no_automatic_retry': True})
        usage = resource.getrusage(resource.RUSAGE_SELF)
        passed = body_completed and error is None and not finalization_errors
        process = {'schema': 'ndu.direct-text.fixed-static15.process.v1', 'passed': passed,
            'body_completed': body_completed, 'error': error, 'finalization_errors': finalization_errors,
            'wall_seconds': time.monotonic() - started, 'CPU_user_seconds': usage.ru_utime,
            'CPU_system_seconds': usage.ru_stime, 'maximum_RSS_KiB': usage.ru_maxrss,
            'actual_normal_identity_environment': {k: os.environ[k] for k in
                ('HEPTA_RUNTIME_JOB_ID', 'HEPTA_RUNTIME_PARENT_JOB_ID', 'RUNTIME_PARENT_JOB_ID') if k in os.environ},
            'actual_normal_original_controls_still_required': True, 'limits': LIMITS,
            'actual_named_calls': sum(len(rec.rows) for rec in recorders.values()),
            'actual_ACKed_captures': len(store.entries) if store else 0,
            'retention_closed': bool(store and store.closed)}
        try:
            write_json(output / 'PROCESS.json', process)
        except BaseException as exc:
            passed = False
            print(json.dumps({'process_record_failure': error_record(exc)}), file=sys.stderr, flush=True)
        print(json.dumps({'passed': passed, 'body_completed': body_completed,
                          'wall_seconds': process['wall_seconds'], 'error': error,
                          'finalization_errors': finalization_errors}, sort_keys=True), flush=True)
        return 0 if passed else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-sha256', required=True)
    parser.add_argument('--publication', required=True)
    parser.add_argument('--publication-sha256', required=True)
    parser.add_argument('--authorization', required=True)
    parser.add_argument('--authorization-sha256', required=True)
    raise SystemExit(main(parser.parse_args()))
