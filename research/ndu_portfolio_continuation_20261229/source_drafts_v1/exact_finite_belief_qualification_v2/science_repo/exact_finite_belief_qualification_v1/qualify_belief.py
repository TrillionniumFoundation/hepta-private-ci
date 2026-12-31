"""Executable qualification entry. No cases execute on import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback

SOURCE_SCHEMA = 'hepta.exact-finite-belief.qualification-source-freeze.v2'


class QualificationDeadline(TimeoutError):
    pass


class Clock:
    def __init__(self):
        self.started = time.monotonic()
        self.expires = self.started + 60.0
        self.expired = False

    def check(self):
        if self.expired or time.monotonic() >= self.expires:
            self.expired = True
            raise QualificationDeadline('FINITE_BELIEF_INTERNAL_60_SECONDS')

    def alarm(self, signum, frame):
        self.expired = True
        raise QualificationDeadline('FINITE_BELIEF_INTERNAL_60_SECONDS')

    def arm(self):
        signal.signal(signal.SIGALRM, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, self.expires - time.monotonic()))

    def disarm(self):
        signal.setitimer(signal.ITIMER_REAL, 0)


def read_bytes(path, limit, secondary):
    stream = None
    primary = None
    tb = None
    result = None
    try:
        stream = path.open('rb')
        result = stream.read(limit + 1)
        if len(result) > limit:
            raise ValueError('SOURCE_READ_CAP')
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                if primary is None:
                    primary, tb = error, error.__traceback__
                else:
                    try:
                        secondary.append({'stage': 'source.close',
                            'type': type(error).__name__, 'message': str(error)[:512]})
                    except BaseException:
                        pass
    if primary is not None:
        raise primary.with_traceback(tb)
    return result


def source_snapshot(root, freeze_path, freeze_sha, clock, secondary, check_clock=True):
    if check_clock:
        clock.check()
    raw = read_bytes(freeze_path, 65536, secondary)
    if hashlib.sha256(raw).hexdigest() != freeze_sha:
        raise ValueError('SOURCE_FREEZE_SHA')
    value = json.loads(raw)
    if value['schema'] != SOURCE_SCHEMA or not 1 <= len(value['files']) <= 80:
        raise ValueError('SOURCE_FREEZE_SCHEMA')
    rows, total = {}, 0
    for row in value['files']:
        if check_clock:
            clock.check()
        relative = row['relative_path']
        if type(relative) is not str or relative.startswith('/') or '..' in Path(relative).parts:
            raise ValueError('SOURCE_RELATIVE_PATH')
        if relative in rows or not 0 <= row['bytes'] <= 2097152:
            raise ValueError('SOURCE_ROW')
        path = root / relative
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root):
            raise ValueError('SOURCE_PATH_ESCAPE')
        data = read_bytes(path, 2097152, secondary)
        total += len(data)
        if total > 8388608:
            raise ValueError('SOURCE_TOTAL_CAP')
        if len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']:
            raise ValueError('SOURCE_IDENTITY:' + relative)
        rows[relative] = {'relative_path': relative, 'bytes': len(data), 'sha256': row['sha256']}
    required = {
        'science_repo/exact_finite_belief_v1/contract.py',
        'science_repo/exact_finite_belief_v1/exact_update.py',
        'science_repo/exact_finite_belief_qualification_v1/qualify_belief.py',
        'science_repo/exact_finite_belief_qualification_v1/qb_run.py',
        'core_basis/MANUAL_CASE_PLAN_V1.json'}
    if not required.issubset(rows):
        raise ValueError('MISSING_REQUIRED_SOURCE')
    return {'source_freeze_sha256': freeze_sha, 'files': list(rows.values()),
            'files_read': len(rows), 'bytes_read': total}, rows


def bounded_error(error, tb):
    try:
        return {'type': type(error).__name__, 'message': str(error)[:1024],
            'traceback': ''.join(traceback.format_exception(type(error), error, tb))[-8192:]}
    except BaseException as diagnostic_error:
        return {'type': type(error).__name__, 'message': '<diagnostic unavailable>',
            'traceback': None, 'diagnostic_error_type': type(diagnostic_error).__name__}


def bootstrap_failure(output, record):
    raw = (json.dumps(record, sort_keys=True, ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')
    if len(raw) > 32768:
        raise ValueError('BOOTSTRAP_FAILURE_CAP')
    stream = None
    primary = None
    tb = None
    try:
        stream = (output / 'BOOTSTRAP_FAILURE.json').open('xb')
        if stream.write(raw) != len(raw):
            raise OSError('SHORT_BOOTSTRAP_WRITE')
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as error:
        primary, tb = error, error.__traceback__
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as error:
                if primary is None:
                    primary, tb = error, error.__traceback__
    if primary is not None:
        raise primary.with_traceback(tb)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-freeze', required=True)
    parser.add_argument('--freeze-sha256', required=True)
    args = parser.parse_args()
    source_root = Path(__file__).resolve(strict=True).parents[2]
    output = Path(args.output).absolute()
    freeze_path = Path(args.source_freeze).absolute()
    secondary, state = [], {'stage': 'bootstrap', 'durable_candidate_results': 0,
                             'durable_reference_results': 0}
    clock = Clock()
    primary = tb = evidence = source_before = source_after = result = environment = None
    owned = False

    def preserve(stage, error):
        nonlocal primary, tb
        if primary is None:
            primary, tb = error, error.__traceback__
            try:
                state['primary_stage'] = stage
            except BaseException:
                pass
        else:
            try:
                secondary.append({'stage': stage, 'type': type(error).__name__,
                                  'message': str(error)[:512]})
            except BaseException:
                pass

    try:
        if not Path(args.output).is_absolute() or output.exists() or output.is_symlink():
            raise ValueError('FRESH_OUTPUT_REQUIRED')
        if output.resolve().is_relative_to(source_root):
            raise ValueError('OUTPUT_MUST_BE_OUTSIDE_SOURCE')
        output.mkdir(parents=True, mode=0o700)
        owned = True
        clock.arm()
        state['stage'] = 'source_preflight'
        source_before, source_rows = source_snapshot(source_root, freeze_path,
            args.freeze_sha256, clock, secondary)
        sys.path.insert(0, str(source_root / 'science_repo'))
        from exact_finite_belief_qualification_v1.qb_io import Evidence
        from exact_finite_belief_qualification_v1.qb_admission import resources, qualify_modules
        from exact_finite_belief_qualification_v1.qb_run import run
        evidence = Evidence(output)
        evidence.json('SOURCE_BEFORE.json', source_before)
        state['stage'] = 'resource_and_module_admission'
        environment = resources()
        environment['qualification_modules'] = qualify_modules(source_root, source_rows)
        evidence.json('ENVIRONMENT.json', environment)
        result = run(source_root, source_rows, evidence, clock, state, secondary)
        clock.check()
    except BaseException as error:
        preserve(state['stage'], error)
    finally:
        if source_before is not None:
            try:
                source_after, _ = source_snapshot(source_root, freeze_path,
                    args.freeze_sha256, clock, secondary, check_clock=False)
                if source_after != source_before:
                    raise ValueError('SOURCE_CHANGED')
                if evidence is not None:
                    evidence.json('SOURCE_AFTER.json', source_after, final=True)
            except BaseException as error:
                preserve('source_after', error)
        try:
            clock.disarm()
        except BaseException as error:
            preserve('deadline_disarm', error)

    retention_failed = False
    deadline_observations = []

    def retention_deadline(stage):
        nonlocal retention_failed
        try:
            clock.check()
            deadline_observations.append({'stage': stage,
                'elapsed_seconds': time.monotonic() - clock.started,
                'expired': clock.expired})
        except BaseException as error:
            retention_failed = True
            preserve(stage, error)

    retention_deadline('before_final_report')
    report = None
    try:
        report = {'schema': 'hepta.finite-belief.qualification-run.v2',
            'passed': primary is None and result is not None and result['passed'],
            'result': result, 'source_before': source_before, 'source_after': source_after,
            'environment': environment, 'stage': state.get('stage'),
            'primary_stage': state.get('primary_stage'),
            'current_case': state.get('current_case'),
            'durable_candidate_results': state['durable_candidate_results'],
            'durable_reference_results': state['durable_reference_results'],
            'current_observation': state.get('current_observation'),
            'work_at_end': state['budget'].snapshot() if 'budget' in state else None,
            'elapsed_seconds_including_retention_before_report': time.monotonic() - clock.started,
            'deadline_expired': clock.expired, 'deadline_observations': deadline_observations,
            'primary': None if primary is None else bounded_error(primary, tb),
            'secondary': secondary, 'source_only_metadata_relabelled': False,
            'complete_acceptance_requires_exit_zero_and_terminal_gate': True}
        if evidence is not None:
            report['io_retention_errors'] = evidence.retention_errors
            evidence.json('QUALIFICATION.json', report, final=True)
        elif owned:
            bootstrap_failure(output, report)
    except BaseException as error:
        retention_failed = True
        preserve('final_report', error)
    retention_deadline('after_final_report')
    if evidence is not None:
        try:
            evidence.json('TERMINAL_GATE.json', {
                'schema': 'hepta.finite-belief.terminal-retention-gate.v2',
                'passed': primary is None and report is not None and report['passed'],
                'qualification': evidence.identities.get('QUALIFICATION.json'),
                'deadline_observations': deadline_observations,
                'deadline_expired': clock.expired,
                'elapsed_seconds_before_gate': time.monotonic() - clock.started,
                'primary_stage': state.get('primary_stage'),
                'primary': None if primary is None else bounded_error(primary, tb),
                'secondary': secondary,
                'manifest_and_post_retention_check_still_pending': True,
                'acceptance_requires_exit_zero': True}, final=True)
        except BaseException as error:
            retention_failed = True
            preserve('terminal_gate_record', error)
        retention_deadline('after_terminal_gate')
        try:
            evidence.finish_manifest()
        except BaseException as error:
            retention_failed = True
            preserve('final_manifest', error)
    retention_deadline('after_all_retention')
    if retention_failed and evidence is not None:
        try:
            evidence.json('RETENTION_FAILURE.json', {
                'primary': None if primary is None else bounded_error(primary, tb),
                'secondary': secondary, 'deadline_expired': clock.expired,
                'elapsed_seconds': time.monotonic() - clock.started,
                'artifact_manifest_complete': False,
                'earlier_reports_preserved': True,
                'primary_stage': state.get('primary_stage')}, final=True)
        except BaseException as error:
            preserve('retention_failure_record', error)
    if primary is not None:
        raise primary.with_traceback(tb)
    # No successful-path writes or candidate work follow this final monotonic gate.
    clock.check()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
