"""Strict recovery gate around the unchanged 27-worker study controller.

This is a separately disclosed full recovery attempt. The interrupted original
attempt is not resumed or labelled complete. No worker is retried or replaced.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from run_registered_arrays import (SOURCE, sha256_file, validate_source,
                                   validate_manifest, durable_json)

EXPECTED_ARCHIVES = {
    'case_01': 'e48a015e9e215971e58c0891df68315fabec7d0b92651ee7632ab09fd53f6f05',
    'case_02': 'eafa07ebf3ad29f28992310c158c39a22a9da73fbc7a6bdd31bff3c856b33bb5',
    'case_03': '59931c62702afa78224b23fd222dfe942c95b018daaf6294ed8b7e3536b7063a',
}


def validate_recovery_inputs(manifest_path, expected_sha, registration):
    manifest = validate_manifest(manifest_path, expected_sha, registration)
    recovery = json.loads((SOURCE/'RECOVERY_PROTOCOL.json').read_text())
    if recovery['prepared_archive_sha256'] != EXPECTED_ARCHIVES:
        raise ValueError('recovery archive constants differ from frozen protocol')
    if manifest.get('upstream_source_commit') != recovery['historical_upstream_commit']:
        raise ValueError('historical upstream commit differs')
    if manifest.get('upstream_source_freeze_sha256') != recovery['historical_upstream_source_freeze_sha256']:
        raise ValueError('historical upstream source freeze differs')
    for case_id, expected in EXPECTED_ARCHIVES.items():
        case = manifest['cases'][case_id]
        if case.get('archive_sha256') != expected:
            raise ValueError('prepared archive identity differs from original attempt: '+case_id)
        actual = (manifest_path.parent/case['archive']).resolve()
        if sha256_file(actual) != expected:
            raise ValueError('prepared archive bytes differ from original attempt: '+case_id)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--input-manifest', required=True, type=Path)
    parser.add_argument('--input-manifest-sha256', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    registration = validate_source(SOURCE, args.source_commit)
    validate_recovery_inputs(args.input_manifest, args.input_manifest_sha256, registration)
    if args.check_only:
        print(json.dumps({'schema':'pft.matched-readout-recovery-preflight.v2',
            'passed':True, 'source_commit':args.source_commit,
            'source_freeze_sha256':registration['freeze_sha256'],
            'prepared_archive_sha256':EXPECTED_ARCHIVES,
            'npz_members_opened':0, 'model_calls':0, 'workers_started':0}))
        return
    output = args.output.resolve()
    receipt = output.with_name(output.name+'_RECOVERY_EXECUTION.json')
    if output.exists() or receipt.exists():
        raise FileExistsError('recovery output or execution record already exists')
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, str(SOURCE/'run_registered_study.py'),
        '--source-commit', args.source_commit,
        '--input-manifest', str(args.input_manifest.resolve()),
        '--input-manifest-sha256', args.input_manifest_sha256,
        '--output', str(output)]
    record = {'schema':'pft.matched-readout-recovery-execution.v2',
        'source_commit':args.source_commit, 'source_freeze_sha256':registration['freeze_sha256'],
        'input_manifest_sha256':args.input_manifest_sha256,
        'prepared_archive_sha256':EXPECTED_ARCHIVES, 'argv':command,
        'original_attempt_resumed':False, 'new_full_plan_registered':True,
        'original_attempt_terminal_status':'unavailable_after_executor_key_change',
        'wall_limit_seconds':3600, 'timed_out':False, 'returncode':None,
        'integrity_errors':[], 'error':None, 'complete':False,
        'study_complete':False, 'scientific_success':False,
        'actual_model_calls':0, 'automatic_retries':0}
    durable_json(receipt, record)
    started = time.perf_counter()
    child = None
    try:
        child = subprocess.Popen(command, start_new_session=True)
        try:
            record['returncode'] = child.wait(timeout=3600)
        except subprocess.TimeoutExpired:
            record['timed_out'] = True
            os.killpg(child.pid, signal.SIGKILL)
            record['returncode'] = child.wait()
    except BaseException as exc:
        record['error'] = type(exc).__name__+': '+str(exc)
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            record['returncode'] = child.wait()
    finally:
        for name, action in (
            ('sources_after', lambda: validate_source(SOURCE, args.source_commit)),
            ('inputs_after', lambda: validate_recovery_inputs(args.input_manifest, args.input_manifest_sha256, registration))):
            try:
                action()
            except BaseException as exc:
                record['integrity_errors'].append(name+': '+type(exc).__name__+': '+str(exc))
        study_path = output/'STUDY_RESULTS.json'
        try:
            study = json.loads(study_path.read_text())
            if (study.get('source_commit') != args.source_commit
                    or study.get('source_freeze_sha256') != registration['freeze_sha256']
                    or study.get('input_manifest_sha256') != args.input_manifest_sha256):
                raise ValueError('terminal study identities differ')
            record['study_sha256'] = sha256_file(study_path)
            record['study_record_count'] = len(study.get('records', []))
            record['study_complete'] = (study.get('complete') is True
                and record['study_record_count']==27 and study.get('integrity_errors')==[])
            record['scientific_success'] = (record['study_complete']
                and study.get('summary', {}).get('all_primary_pairs_matched') is True)
        except BaseException as exc:
            record['integrity_errors'].append('terminal_study: '+type(exc).__name__+': '+str(exc))
        record['controller_wall_seconds'] = time.perf_counter()-started
        record['complete'] = (record['returncode'] in (0, 2) and not record['timed_out']
            and record['study_complete'] and record['error'] is None and not record['integrity_errors'])
        record['scientific_success'] = record['complete'] and record['scientific_success']
        durable_json(receipt, record)
        print(json.dumps(record, ensure_ascii=False, allow_nan=False), flush=True)
    if not record['complete']:
        raise SystemExit(1)
    if not record['scientific_success']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
