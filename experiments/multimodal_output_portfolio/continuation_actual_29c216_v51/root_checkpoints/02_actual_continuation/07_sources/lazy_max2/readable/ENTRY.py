"""Explicit root-only once runner; never invoked by author source review."""
from pathlib import Path
import argparse
import json
import os
import resource
import signal
import sys
import time
import traceback
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / 'source'))
import ld_contract as C
from ld_io import need, read, parse, pin, take


def main():
    start = time.monotonic(); close_deadline = None; expired = False

    def hard_exit(*unused):
        os._exit(124)

    def begin_close(at):
        nonlocal close_deadline
        if close_deadline is None:
            close_deadline = min(start + C.TOTAL_WALL, at + C.CLOSE_WALL)
        signal.signal(signal.SIGALRM, hard_exit); signal.signal(signal.SIGXCPU, hard_exit)
        remaining = close_deadline - time.monotonic()
        if remaining <= 0:
            hard_exit()
        signal.setitimer(signal.ITIMER_REAL, remaining)

    def timeout(*unused):
        nonlocal expired
        expired = True; begin_close(time.monotonic())
        raise RuntimeError('Lazy max2 work expired; original absolute closing deadline is already armed')

    def work_guard():
        if expired or time.monotonic() >= start + C.MATH_WALL:
            timeout()

    def closing_guard():
        if close_deadline is None or time.monotonic() >= close_deadline:
            hard_exit()

    signal.signal(signal.SIGALRM, timeout); signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, max(.000001, start + C.MATH_WALL - time.monotonic()))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, C.CPU)
    resource.setrlimit(resource.RLIMIT_AS, (C.ADDRESS_SPACE, C.ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_FSIZE, (C.ARCHIVE_CAP, C.ARCHIVE_CAP))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[name] = '1'
    args = binding = before = writer = store = journal = io = output = result = None
    error = None; closing_errors = []; retention = sampler_close = archive = None
    observed_stages = []

    def observed(label, fn):
        at = time.monotonic(); usage_before = resource.getrusage(resource.RUSAGE_SELF)
        returned = False
        try:
            value = fn(); returned = True; return value
        finally:
            usage_after = resource.getrusage(resource.RUSAGE_SELF)
            observed_stages.append({'stage': label, 'returned': returned,
                'wall_seconds': time.monotonic() - at,
                'user_cpu_seconds': usage_after.ru_utime - usage_before.ru_utime,
                'system_cpu_seconds': usage_after.ru_stime - usage_before.ru_stime})
    try:
        ap = argparse.ArgumentParser()
        for key in ('source-sha', 'binding', 'binding-sha', 'output'):
            ap.add_argument('--' + key, required=True)
        args = ap.parse_args(); root = Path(__file__).resolve().parent
        raw = read(args.binding, 8 << 20, guard=work_guard)
        need(pin(raw)['sha256'] == args.binding_sha, 'Whole root-filled actual binding')
        binding = parse(raw)
        required = {'schema', 'execution_authorized', 'unit_id', 'idempotency_key',
            'same_point_root', 'same_point_source_manifest_sha256', 'sampler_root',
            'sampler_source_manifest_sha256', 'forward_source_root', 'forward_source_manifest_sha256',
            'current_environment', 'forward', 'checkpoint', 'entropy'}
        need(type(binding) is dict and set(binding) == required
             and binding['schema'] == C.PROFILE + '.binding' and binding['execution_authorized'] is True
             and binding['unit_id'] in C.UNITS and type(binding['idempotency_key']) is str
             and binding['idempotency_key'].startswith(C.KEY_PREFIX),
             'Explicit new source execution, actual originals and unique root-owned key')
        from ld_sources import configure, preserve_sources
        before = observed('complete_source_and_runtime_admission',
                          lambda: configure(root, args.source_sha, binding, work_guard))
        import gh_io as io
        output = Path(args.output)
        need(output.is_absolute() and output.resolve() == output,
             'Canonical new output namespace; create-only and no automatic retry')
        io.directory(output, exclusive=True)
        writer = io.Writer(output / 'run', file_cap=C.FILE_CAP, count_cap=2048, total_cap=192 << 20)
        writer.raw('BINDING.original.json', raw); writer.json('REQUEST.json', vars(args))
        writer.json('SOURCE_BEFORE.json', before)
        space = os.statvfs(output); free = space.f_bavail * space.f_frsize
        writer.json('DISK_BEFORE.json', {'free_bytes': free, 'required_bytes': C.FREE_DISK})
        need(free >= C.FREE_DISK, 'Complete bounded source/evidence/archive disk allowance')
        writer.raw('input/ROOT_ENVIRONMENT.original.json',
                   take(binding['current_environment'], 8 << 20, work_guard))
        preserve_sources(before, writer, work_guard)
        from ld_retention import BoundedStore, SamplerJournal
        store = BoundedStore(writer.root / 'evidence', run_identity=args.binding_sha,
                             absolute_math_deadline=start + C.MATH_WALL)
        journal = SamplerJournal(writer, work_guard)
        from ld_origin import admit_one, restore_owners
        packet, embedding, origin = observed('actual_F_saved_readback_and_packet_decode',
                                             lambda: admit_one(binding, store, writer, work_guard))
        store.set_phase('owners', packet.identity)
        base, kernel, actuator, control, tariff = observed('original_checkpoint_restore',
                                             lambda: restore_owners(binding, store, writer, work_guard))
        store.set_phase('lazy_path', packet.identity)
        from ld_step import run_once

        def retain(label, value):
            work_guard(); answer = store.snapshot(label, value); work_guard()
            return answer

        actual = observed('one_common_prefix_at_most_two_actual_transitions_and_final_codecs', lambda: run_once(
            base, actuator, kernel, control, packet, embedding, origin,
            tariff, binding['entropy'], args.source_sha, retain=retain,
            sampler_retain=journal.retain, guard=work_guard))
        role = (actual['paid_steps'], actual['action_decisions'])
        need(len(journal.rows) == C.EXACT_SAMPLER_RECORDS[binding['entropy']['kind']][role],
             'Complete one-or-two decisions, each selected event, and exactly one terminal ASCII94 law')
        payloads = [writer.raw('generated/mode%d.raw' % m, raw)
                    for m, raw in enumerate(actual['emitted']['payloads'])]
        cash = actual['budget_and_tariff']['normative_completed_path_cash']
        result = {'schema': C.PROFILE + '.result', 'math_passed': actual['passed'],
            'source_manifest_sha256': args.source_sha, 'input_packet_identity': packet.identity,
            'forward_source_manifest_sha256': binding['forward_source_manifest_sha256'],
            'forward_provider_kind': C.FORWARD_SOURCES[binding['forward_source_manifest_sha256']],
            'forward_job': binding['forward']['job_id'],
            'forward_value_ticket_sha256': origin['value_ticket']['ticket_sha256'],
            'same_point_numeric_source_manifest_sha256': C.SAME_POINT_SHA,
            'sampler_source_manifest_sha256': C.SAMPLER_SHA,
            'terminal_reason': actual['terminal_reason'], 'last_action': actual['last_action'],
            'paid_steps': actual['paid_steps'], 'action_decisions': actual['action_decisions'],
            'selected_node_identity': actual['selected']['identity'],
            'final_snapshot_identity': actual['selected']['snapshot']['identity'],
            'events': [x['event']['value']['label'] for x in actual['decisions'] if x['event'] is not None],
            'actions': [x['action']['value']['label'] for x in actual['decisions']],
            'complete_predecessor_snapshots': actual['paid_steps'] + 1,
            'selected_transition_ack': actual['selected_transition_ack'], 'payloads': payloads,
            'physical_steps': actual['physical_q_steps'], 'common_candidates': actual['common_candidates'],
            'conditional_candidates': actual['conditional_candidates'],
            'unselected_conditional_candidates': actual['unselected_conditional_candidates'],
            'core_recorder_calls': len(actual['core_ledger']['rows']),
            'packet_recorder_calls': C.EXACT_PACKET_CALLS, 'checkpoint_restoration_calls': C.EXACT_RESTORE_CALLS,
            'codec_recorder_calls': len(actual['codec_ledger']['rows']),
            'selected_active_calls': 3 * actual['conditional_candidates'],
            'declared_primitive_work': actual['budget_and_tariff']['actual_declared_primitive_work'],
            'normative_cash_fraction': [str(cash.numerator), str(cash.denominator)],
            'entropy_mode': binding['entropy']['kind'], 'sampler_records': len(journal.rows),
            'selected_text_position': actual['selected_text_position'],
            'selected_text_character': actual['selected_text_draw']['value']['label'],
            'selected_text_adapter_ack': actual['sampled_text_adapter_ack'],
            'randomness_distribution_certified': False, 'quality_measured': False,
            'fresh_foundation_calls': 0, 'native_calls': 0, 'target_reads': 0,
            'owner_commit_performed': False, 'weight_updates': 0,
            'new_root_and_common_computation_executed': True,
            'lazy_selected_conditional_computation_executed': actual['conditional_candidates'] > 0,
            'root_initializations': actual['root_initializations'],
            'common_static_invocations': actual['common_static_invocations'],
            'intermediate_codec_calls': actual['intermediate_codec_calls'],
            'entropy_ledger': actual['entropy_ledger'],
            'unconsumed_fixed_slots': actual['unconsumed_fixed_slots'],
            'saved_branch_outputs_reused': False,
            'actual_F_return_reused_from_its_separate_normal': True}
        writer.json('RESULT.json', result)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        math_end = time.monotonic(); usage = resource.getrusage(resource.RUSAGE_SELF)
        begin_close(math_end)
        if store is not None:
            store.deadline = close_deadline
        if journal is not None:
            journal.guard = closing_guard

        def preserve(phase, fn):
            closing_guard()
            try:
                value = fn(); closing_guard(); return value
            except BaseException as exc:
                closing_errors.append({'phase': phase, 'type': type(exc).__name__, 'message': str(exc)})
                closing_guard(); return None

        if writer is not None and error is not None:
            preserve('primary_failure', lambda: writer.json('FAILED_PREFIX.json', error))
        if store is not None:
            retention = preserve('complete_typed_close', store.close)
            if retention is None:
                preserve('incomplete_typed_index', lambda: store.preserve_incomplete_index(error or closing_errors))
            elif writer is not None:
                preserve('retention_report', lambda: writer.json('RETENTION_CLOSE.json', retention))
        if journal is not None:
            sampler_close = preserve('complete_sampler_close', journal.close)
        if writer is not None and before is not None:
            from ld_sources import after
            preserve('source_after', lambda: writer.json('SOURCE_AFTER.json', after(before, closing_guard)))
        passed = (error is None and not expired and not closing_errors and result is not None
            and result['math_passed'] is True and retention is not None
            and retention['full_readback']['passed'] is True and not store.failed and sampler_close is not None)
        if writer is not None:
            process = {'schema': C.PROFILE + '.process', 'passed_before_archive': passed,
                'error': error, 'closing_errors_so_far': list(closing_errors), 'work_expired': expired,
                'work_wall_seconds': math_end - start, 'work_user_cpu_seconds': usage.ru_utime,
                'work_system_cpu_seconds': usage.ru_stime, 'max_rss_kib': usage.ru_maxrss,
                'observed_stages_including_IO_and_retention': observed_stages,
                'absolute_closing_deadline_offset': close_deadline - start,
                'no_fallback_replay_or_Agentd_commit': True}
            preserve('process', lambda: writer.json('PROCESS.json', process))
            archive = preserve('whole_archive', lambda: io.make_archive(writer.root, output / 'ORIGINALS.zip',
                file_cap=C.FILE_CAP, count_cap=C.MAX_FILES + 2048,
                total_cap=C.EVIDENCE_CAP + (192 << 20), archive_cap=C.ARCHIVE_CAP))
            if archive is not None:
                preserve('archive_report', lambda: io.write_file(output / 'ARCHIVE_REPORT.json',
                         io.json_bytes(archive), C.META_CAP))
        closing_guard()
        receipt = {'schema': C.PROFILE + '.receipt', 'passed': bool(passed and archive and not closing_errors),
            'error': error, 'closing_errors': closing_errors,
            'archive': None if archive is None else {k: archive[k] for k in ('path','bytes','sha256','member_count','passed')},
            'wall_seconds': time.monotonic() - start, 'automatic_retry': False,
            'hard_deadline_retains_only_already_durable_prefix': True,
            'new_foundation_calls': 0, 'owner_commit_performed': False}
        if output is not None and io is not None:
            preserve('receipt', lambda: io.write_file(output / 'RECEIPT.json', io.json_bytes(receipt), 2 << 20))
        closing_guard()
        print(json.dumps({'schema': C.PROFILE + '.terminal', 'passed': receipt['passed'] and not closing_errors,
                          'receipt': None if output is None else str(output / 'RECEIPT.json')}, sort_keys=True), flush=True)
        closing_guard(); os._exit(0 if receipt['passed'] and not closing_errors else 1)


if __name__ == '__main__':
    main()
