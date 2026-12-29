"""Bounded A or B child. Stage A success never automatically launches B."""
import time
ENTERED = time.monotonic()
import argparse
import gc
import json
import os
from pathlib import Path
import resource
import shutil
import sys
import traceback
sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SOURCE/p) for p in ('runner', 'research', 'core', 'vendor')]
from actor72_io import read, record, save, write, manifest, identity, error_row, write_all
from mm4_archive import preserve, inventory


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', choices=('B',), required=True)
    for n in ('source-manifest', 'executor-manifest', 'published-commit', 'publication-sha256', 'input-binding-sha256'):
        ap.add_argument('--'+n, required=True)
    for n in ('output', 'input-binding', 'publication'):
        ap.add_argument('--'+n, type=Path, required=True)
    ap.add_argument('--native-binding', type=Path)
    ap.add_argument('--native-binding-sha256')
    args = ap.parse_args(); out = args.output; control = SOURCE.parent
    name = 'first_training_recovery_q1'
    if (out != control.parent/'science' or control.parent.name != name
            or not out.is_absolute() or out.is_symlink()
            or any(x.is_symlink() for x in (SOURCE, control, control.parent))
            or (args.stage == 'A' and (args.native_binding is not None or args.native_binding_sha256 is not None))
            or (args.stage == 'B' and (args.native_binding is None or args.native_binding_sha256 is None))):
        raise ValueError('Exact separate create-only stage and optional-native boundary')
    os.umask(0o077); out.mkdir(parents=False, exist_ok=False); (out/'phases').mkdir(exist_ok=False)
    errors = []; failure = None; passed = False; source_files = envstate = result = live = None
    work_start = work_seconds = prior_seconds = None; archive = policy = limits_policy = None
    setup = {'source': False, 'environment': False, 'publication': False,
        'input_binding': False, 'prior_A_admitted': False, 'restored_without_replay': False,
        'native_copy': False, 'study_returned': False, 'stage_phases_closed': False,
        'complete_public_result_retained': False}
    try:
        source_files = manifest(SOURCE, 'SOURCE_MANIFEST.json', args.source_manifest); setup['source'] = True
        from mm4_contract import RESOURCES, SCIENCE_MATRIX, PROFILE
        policy = RESOURCES; limits_policy = policy['stage_'+args.stage]
        protocol = json.loads(read(SOURCE/'PROTOCOL.json', 1 << 20))
        if (protocol['schema'] != 'ndu.modal4.protocol.v2' or protocol['profile'] != PROFILE
                or protocol['resources'] != json.loads(json.dumps(policy))
                or protocol['science_matrix'] != json.loads(json.dumps(SCIENCE_MATRIX))):
            raise ValueError('Frozen complete resource and arithmetic matrix')
        requested = {'RLIMIT_AS': [policy['address_space_bytes']]*2,
            'RLIMIT_CPU': [limits_policy['cpu_seconds_soft'], limits_policy['cpu_seconds_hard']],
            'RLIMIT_FSIZE': [limits_policy['science_archive_bytes']]*2, 'RLIMIT_CORE': [0, 0]}
        for n, values in requested.items(): resource.setrlimit(getattr(resource, n), tuple(values))
        cpus = sorted(os.sched_getaffinity(0))
        if not cpus: raise ValueError('At least one allowed CPU')
        os.sched_setaffinity(0, {cpus[0]})
        actual_limits = {'requested': requested,
            'actual': {n: list(resource.getrlimit(getattr(resource, n))) for n in requested},
            'affinity_before': cpus, 'affinity_after': sorted(os.sched_getaffinity(0)),
            'native_CPU_limits_are_additional_per_process_not_aggregate': True}
        save(out/'LIMITS_RETURN_BEFORE_ASSERT.json', actual_limits)
        if actual_limits['actual'] != requested or actual_limits['affinity_after'] != [cpus[0]]:
            raise ValueError('Actual one CPU and bounded address space')
        disk = shutil.disk_usage(out)
        save(out/'DISK_RETURN_BEFORE_ASSERT.json', {'free_bytes': disk.free,
            'minimum_free_bytes': limits_policy['minimum_free_disk_bytes']})
        if disk.free < limits_policy['minimum_free_disk_bytes']:
            raise ValueError('Fixed stage disk admission, no retry or lowered gate')
        raw = read(args.publication, 131072)
        if identity(raw)['sha256'] != args.publication_sha256: raise ValueError('Exact root publication bytes')
        write(out/'PUBLICATION.original.json', raw); publication = json.loads(raw)
        required_true = ('source_full_readback_passed', 'fragmentation_qualification_actual_verified',
                         'public_input_actual_readback_verified', 'old_owner_and_kernel_originals_verified')
        if (publication.get('schema') != 'ndu.modal4.publication.v2r2' or publication.get('stage') != args.stage
                or publication.get('commit') != args.published_commit
                or publication.get('source_manifest_sha256') != args.source_manifest
                or publication.get('executor_manifest_sha256') != args.executor_manifest
                or publication.get('authorize_once') != name
                or any(publication.get(k) is not True for k in required_true)
                or publication.get('automatic_followup') is not False or publication.get('new_compile_runs') != 0):
            raise ValueError('This reviewed source and exact once-only stage authorization')
        if args.stage == 'B' and (publication.get('stage_A_normal_and_archives_verified') is not True
                or publication.get('private_transfer_after_A_verified') is not True):
            raise ValueError('No private transfer or scientific followup under Stage A authorization')
        setup['publication'] = True
        from mm4_environment import before, after, imported_source_files
        envstate = before(SOURCE, out); setup['environment'] = True
        raw = read(args.input_binding, 1 << 20)
        if identity(raw)['sha256'] != args.input_binding_sha256: raise ValueError('Actual stage input binding')
        write(out/'INPUT_BINDING.original.json', raw); binding = json.loads(raw)
        if binding.get('source_manifest_sha256') != args.source_manifest: raise ValueError('Input source mismatch')
        setup['input_binding'] = True
        from mm4_public import project
        work_start = time.monotonic()
        if args.stage == 'A':
            from mm4_stage_a import run
            prior_seconds = 0.0; allowance = limits_policy['work_seconds']
            result = run(str(SOURCE), str(out), args.source_manifest, source_files,
                binding, args.input_binding_sha256, publication, allowance)
        else:
            from mm4_recovery import admit_recovery
            bundle = admit_recovery(binding, source=SOURCE, source_sha=args.source_manifest,
                executor_sha=args.executor_manifest, source_files=source_files,
                output=out, publication=publication)
            prior, live, recovery = bundle['prior_A'], bundle['live'], bundle['restoration']
            admitted_targets, operator_release = bundle['admitted_targets'], bundle['operator_release']
            setup['prior_A_admitted'] = True; setup['restored_without_replay'] = True
            prior_seconds = prior['A_work_seconds'] + bundle['prior_failed_B']['work_seconds']
            save(out/'RECOVERY_CUMULATIVE_WORK_ADMISSION.json', {
                'actual_A_work_seconds': prior['A_work_seconds'],
                'actual_failed_B_work_seconds': bundle['prior_failed_B']['work_seconds'],
                'prior_work_seconds': prior_seconds, 'fixed_total_seconds': policy['science_seconds'],
                'failed_attempt_is_not_erased_or_called_success': True})
            raw = read(args.native_binding, 65536)
            if identity(raw)['sha256'] != args.native_binding_sha256: raise ValueError('Exact new worker binding')
            write(out/'NATIVE_BINDING.original.json', raw); native = json.loads(raw)
            origin = json.loads(read(SOURCE/'bindings/NATIVE_ORIGIN.json', 65536))
            expected = dict(origin['binding'], binary_path=str(control/'ndu-finite-law-numeric'))
            if (native != expected or record(Path(native['binary_path']), 16 << 20)
                    != {'bytes': origin['binary_bytes'], 'sha256': native['binary_sha256']}):
                raise ValueError('Known binary, fresh single-link copy, zero compile')
            setup['native_copy'] = True
            allowance = policy['science_seconds'] - prior_seconds
            remaining = allowance - (time.monotonic() - work_start)
            if remaining <= 0: raise TimeoutError('A plus B admission exhausted fixed total work')
            from mm4_stage_b import run
            result = run(live, admitted_targets, prior, output=str(out), source_sha=args.source_manifest,
                native_binding=native, publication=publication, work_seconds=remaining,
                recovery_report=recovery, operator_release=operator_release)
        result = dict(result, two_predeclared_normal_jobs_not_an_automatic_retry=False,
            recovery_profile='ndu.modal4.stage-b-recovery.v2r2',
            original_A_source_manifest_sha256=bundle['prior_A']['source_manifest_sha256'],
            original_A_executor_manifest_sha256=bundle['prior_A']['executor_manifest_sha256'],
            actual_prior_failed_B=bundle['prior_failed_B'],
            actual_named_calls_total_scope='successful_original_A_plus_this_recovery_B_only',
            cumulative_named_attempts_including_failed_B=3895,
            cumulative_scientific_descriptor_returns_if_success=4,
            cumulative_scientific_payload_returns_if_success=8,
            original_failed_B_remains_FAILED=True, automatic_retry=False)
        setup['study_returned'] = True
        public = {'schema': 'ndu.modal4.actual-stage-result.v2', 'stage': args.stage, 'passed': True,
            'published_commit': args.published_commit, 'source_manifest_sha256': args.source_manifest,
            'executor_manifest_sha256': args.executor_manifest, 'input_binding_sha256': args.input_binding_sha256,
            'study': project(result), 'matrix': SCIENCE_MATRIX,
            'public_JSON_not_identical_to_typed_graph': True,
            'complete_typed_originals_are_in_phase_references': True,
            'automatic_adoption': False, 'new_unseen_or_population_claim': False}
        save(out/'RESULT_RETURN_BEFORE_TIME_ASSERT.json', public); setup['complete_public_result_retained'] = True
        expected_phases = ({'inputs', 'baseline_generation'} if args.stage == 'A'
                           else {'targets', 'baseline_score', 'training', 'shared', 'direct', 'summary'})
        if set(result['phase_references']) != expected_phases: raise ValueError('Exact separately closed stage phases')
        setup['stage_phases_closed'] = True
        save(out/'FINAL_PHASE_REFERENCES.json', result['phase_references'])
        work_seconds = time.monotonic()-work_start
        save(out/'ACTUAL_WORK_TIME.json', {'work_seconds': work_seconds, 'stage': args.stage,
            'limit': allowance, 'prior_A_work_seconds': prior['A_work_seconds'],
            'prior_failed_B_work_seconds': bundle['prior_failed_B']['work_seconds'],
            'A_plus_failed_B_plus_recovery_work_seconds': prior_seconds+work_seconds,
            'A_plus_B_work_seconds': prior['A_work_seconds']+work_seconds,
            'includes_B_prior_readback_and_generation_training_durable_readback': True,
            'operator_waiting_not_in_scientific_work': True})
        if work_seconds >= allowance: raise TimeoutError('Fixed total A+B work budget')
        listed = inventory(out, limits_policy['raw_total_bytes'])
        save(out/'RAW_SIZE_GATE.json', {'bytes_before_gate': sum(v['bytes'] for v in listed.values()),
            'files_before_gate': len(listed), 'cap': limits_policy['raw_total_bytes']})
        save(out/'RESULT.json', public); passed = True
    except BaseException as caught:
        failure = {'type': type(caught).__name__, 'message': str(caught),
                   'traceback': traceback.format_exc(), 'setup': dict(setup)}
        try: save(out/'FAILURE.json', failure)
        except BaseException as e: error_row(errors, 'failure_retention', e)
        try: write_all(2, (failure['traceback']+'\n').encode())
        except BaseException as e: error_row(errors, 'stderr', e)
    finally:
        if envstate is not None:
            try: after(envstate, out)
            except BaseException as e: error_row(errors, 'environment_after', e)
        try:
            actual = manifest(SOURCE, 'SOURCE_MANIFEST.json', args.source_manifest)
            save(out/'SOURCE_AFTER.json', {'source_manifest_sha256': args.source_manifest,
                                         'files': actual, 'unchanged': actual == source_files})
            if actual != source_files: raise ValueError('Frozen source changed')
            from mm4_environment import imported_source_files
            save(out/'IMPORTED_SOURCES.json', imported_source_files(SOURCE, actual))
        except BaseException as e: error_row(errors, 'source_after', e)
        result = live = None
        collected = gc.collect(); usage = resource.getrusage(resource.RUSAGE_SELF)
        try: save(out/'READBACK_MEMORY_RELEASE.json', {'gc_unreachable_collected': collected,
            'max_rss_kib': usage.ru_maxrss, 'whole_endpoint_graph_not_embedded_in_summary': True,
            'OS_peak_memory_or_timely_completion_not_promised': True})
        except BaseException as e: error_row(errors, 'memory_release_record', e)
        if work_start is not None and work_seconds is None: work_seconds = time.monotonic()-work_start
        process = {'status': 'PASSED' if passed and failure is None and not errors else 'FAILED',
            'stage': args.stage, 'error': failure, 'finalization_errors': list(errors), 'setup': setup,
            'work_wall_seconds': work_seconds, 'wall_before_archive': time.monotonic()-ENTERED,
            'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime, 'max_rss_kib': usage.ru_maxrss,
            'new_encoder_compile_LP_FD_global_VJP': 0, 'all_inputs_development': True,
            'automatic_retry': False, 'automatic_adoption': False,
            'normal_complete_durable_exit0_separately_required': True}
        try: save(out/'PROCESS.json', process)
        except BaseException as e: error_row(errors, 'process', e)
        cap = (4 if args.stage == 'A' else 6) << 30
        try: archive = preserve(out, out.parent/'science.original.zip', cap)
        except BaseException as e:
            error_row(errors, 'science_archive', e); archive = {'preservation_passed': False, 'within_fixed_cap': False}
        passed = bool(passed and failure is None and not errors and archive['preservation_passed']
                      and archive['within_fixed_cap'] and archive.get('full_member_sha_and_eof_crc_checked'))
        receipt = {'passed': passed, 'stage': args.stage, 'error': failure, 'finalization_errors': list(errors),
            'archive': archive, 'total_wall_seconds': time.monotonic()-ENTERED,
            'automatic_retry': False, 'automatic_adoption': False,
            'normal_complete_durable_exit0_separately_required': True}
        try: save(control/'science.RECEIPT.json', receipt)
        except BaseException as e: error_row(errors, 'science_receipt', e); passed = False
        try: write_all(1, (json.dumps({'stage': args.stage, 'passed': passed,
            'archive': archive.get('archive_record'), 'work_seconds': work_seconds}, sort_keys=True)+'\n').encode())
        except BaseException as e: error_row(errors, 'stdout', e); passed = False
    return 0 if passed and not errors else 1

if __name__ == '__main__': sys.exit(main())
