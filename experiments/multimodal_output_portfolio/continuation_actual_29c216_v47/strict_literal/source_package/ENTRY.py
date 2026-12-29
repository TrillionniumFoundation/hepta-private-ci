"""Root-only launch: one admitted saved graph and one new Q192 value run."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
for directory in ('source', 'dependencies/saved/source', 'dependencies/saved/dependencies/inert',
                  'dependencies/kernel'):
    sys.path.insert(0, str(ROOT / directory))


def main():
    from outer_budget import Budget
    budget = Budget()  # Includes argument parsing, all imports, reads and closing.
    import argparse
    import os
    import resource
    import time
    import traceback
    import outer_contract as C
    from rm_io import Files, need, path
    from saved_point import sources_after
    from outer_records import MathRecords, canonical
    from pipeline import work
    files = records = answer = None
    state = {'before': None, 'archive': None, 'evidence': None}
    error = None; closing_errors = []; passed = False; archive_result = None
    args = None
    try:
        p = argparse.ArgumentParser()
        p.add_argument('--source-sha', required=True); p.add_argument('--binding', required=True)
        p.add_argument('--binding-sha', required=True); p.add_argument('--output', required=True)
        args = p.parse_args()
        need(ROOT == C.SOURCE and path(args.output) == C.OUTPUT, 'Fixed create-only root')
        files = Files(C.OUTPUT, budget)
        records = MathRecords(C.OUTPUT / 'math', budget)
        answer = work(args, ROOT, files, records, state)
        budget.work_check(); passed = True
    except BaseException as primary:
        passed = False
        error = {'type': type(primary).__name__, 'message': str(primary)[:4096],
                 'traceback': traceback.format_exc()[-32768:]}
    finally:
        budget.close()
        if state['evidence'] is not None:
            try: state['evidence'].close()
            except BaseException as e: closing_errors.append('evidence close: ' + repr(e))
        if state['archive'] is not None:
            try:
                scope = state['archive'].close()
                if files is not None: files.json('INCOMPLETE_SELECTION_SCOPE.json', scope)
            except BaseException as e: closing_errors.append('archive close: ' + repr(e))
        if files is not None and records is not None:
            if error is not None:
                try: files.json('FAILURE.json', error)
                except BaseException as e: closing_errors.append('failure preserve: ' + repr(e))
            try:
                if state['before'] is not None:
                    after = sources_after(files, state['before'], ROOT, args.source_sha)
                    files.json('SOURCE_AFTER.json', after)
                files.unchanged()
                usage = resource.getrusage(resource.RUSAGE_SELF)
                files.json('PROCESS.json', {'profile': C.PROFILE, 'passed_before_archive': passed,
                    'error': error, 'closing_errors': list(closing_errors), 'work_expired': budget.expired,
                    'elapsed_seconds': time.monotonic() - budget.start,
                    'cpu_user_seconds': usage.ru_utime, 'cpu_system_seconds': usage.ru_stime,
                    'source_read_bytes': files.read_bytes, 'selected_original_bytes': files.written,
                    'math_records': len(records.records), 'math_record_bytes': records.bytes,
                    'deadline_offset': budget.deadline - budget.start,
                    'absolute_hard_exit_retains_only_prior_durable_prefix': True})
                archive_result = records.archive(C.OUTPUT)
            except BaseException as e:
                passed = False; closing_errors.append('complete closing: ' + repr(e))
        passed = bool(passed and error is None and not closing_errors and archive_result is not None
                      and answer is not None and not budget.expired)
        receipt = {'schema': C.PROFILE + '.receipt', 'passed': passed, 'error': error,
            'closing_errors': closing_errors, 'archive': archive_result,
            'elapsed_seconds': time.monotonic() - budget.start,
            'new_mathematical_evaluations_completed': 1 if answer is not None else 0,
            'new_model_native_codec_target_calls': 0, 'automatic_retry': False,
            'old_result_or_gate_replaced': False}
        if records is not None:
            try: records.put(C.OUTPUT / 'RECEIPT.json', canonical(receipt))
            except BaseException as e:
                passed = False; receipt['passed'] = False
                receipt['closing_errors'].append('receipt durability: ' + repr(e))
        else:
            passed = False; receipt['passed'] = False
        budget.check()
        print(canonical(receipt).decode('ascii').rstrip('\n'), flush=True)
        budget.check()
        os._exit(0 if passed else 1)


if __name__ == '__main__':
    main()
