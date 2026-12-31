"""Exactly one bounded synthetic qualification process; no actual input dispatch."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import resource
from wire_bindings import digest, require, scan, strict_json
from run_wire_operator_v2 import child_once, explicit_read, write_receipt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--freeze', type=Path, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    result = {'schema': 'hepta.compact-wire.cleanup-qualification-operator.v2',
              'status': 'running', 'freeze_expected': args.freeze_sha256,
              'file_reads_attempted': 0, 'file_reads_completed': 0,
              'instrumented_binding_read_bytes': 0,
              'child_attempted': False, 'child_started': False, 'child_terminal_received': False,
              'actual_private_JSON_reads': 0, 'actual_NPZ_reads': 0,
              'actual_instance_runs': 0, 'old_codec_test_runs': 0, 'old_ledger_test_runs': 0}
    records = None
    try:
        freeze_data = explicit_read(args.freeze)
        require(digest(freeze_data) == args.freeze_sha256, 'qualification freeze mismatch')
        frozen = strict_json(freeze_data)
        require(frozen['schema'] == 'hepta.compact-wire.cleanup-qualification-freeze.v2',
                'qualification freeze schema')
        records = frozen['files']
        before, _, errors = scan(records, result)
        result.update(source_before=before, source_errors_before=errors)
        require(not errors, 'qualification source precheck')
        script = Path(__file__).with_name('test_operator_cleanup_v2.py').resolve()
        require(str(script) in {x['path'] for x in records.values()}, 'test entry not bound')
        require(str(Path(__file__).resolve()) in {x['path'] for x in records.values()}, 'operator not bound')
        child_once([sys.executable, str(script), '--out', str(args.out / 'synthetic')],
                   args.out, result, label='QUALIFICATION')
        require(result['child_terminal_received'] and result.get('child_exit_code') == 0 and
                result['child_wait_completed_normally'] and not result.get('child_error_type') and
                not result.get('cleanup_internal_error_type') and not result.get('wall_timeout'),
                'qualification child unsuccessful or unknown')
        data = explicit_read(args.out / 'synthetic' / 'CONTROLS.json')
        proof = strict_json(data)
        require(proof['status'] == 'passed' and proof['named_cases'] == proof['named_passed'] == 6,
                'qualification cases failed')
        require(all(proof[x] == 0 for x in ('actual_private_JSON_reads', 'actual_NPZ_reads',
                'actual_runner_processes_started', 'actual_codec_calls', 'old_16_binding_cases_rerun',
                'old_codec_cases_rerun', 'old_ledger_cases_rerun')),
                'qualification scope changed')
        result['qualification_result'] = {'bytes': len(data), 'sha256': digest(data),
                                           'passed': proof['named_passed'], 'cases': proof['named_cases']}
        result['status'] = 'passed'
    except BaseException as error:
        result.update(status='failed', error_type=type(error).__name__, error=str(error))
    finally:
        if records is not None:
            try:
                after, _, errors = scan(records, result)
                result.update(source_after=after, source_errors_after=errors)
                result['sources_unchanged'] = bool(not errors and not result.get('source_errors_before', {'missing': True})
                                                    and result.get('source_before') == after)
                if not result['sources_unchanged']:
                    result['status'] = 'failed'
            except BaseException as error:
                result.update(status='failed', final_source_error_type=type(error).__name__,
                              final_source_error=str(error))
        try:
            result['freeze_unchanged'] = digest(explicit_read(args.freeze)) == args.freeze_sha256
            if not result['freeze_unchanged']:
                result['status'] = 'failed'
        except BaseException as error:
            result.update(status='failed', freeze_unchanged=False, final_freeze_error=str(error))
        if result['child_started'] and not result['child_terminal_received']:
            result['terminal_unknown'] = True
        result['operator_self_cpu_seconds'] = time.process_time() - cpu
        result['whole_operator_wall_seconds'] = time.perf_counter() - started
    receipt = write_receipt(args.out / 'OPERATOR_RECEIPT.json', result)
    print(json.dumps({'status': result['status'], 'receipt': receipt,
                      'qualification_result': result.get('qualification_result')}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
