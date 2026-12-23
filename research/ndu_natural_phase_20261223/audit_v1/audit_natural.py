"""Independent reader for one complete private natural pilot or training bundle."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback

from audit_bundle import Bundle, canonical, digest, need, parse, sha, stamp, verify_source_binding

SOURCE_FILES = {'audit_natural.py','audit_bundle.py','audit_execution.py','audit_schedule.py',
    'audit_bank.py','audit_state.py','audit_batches.py','audit_codec.py','audit_tree.py',
    'audit_interval.py','audit_oracle.py'}


def original_file(path, cap):
    path = Path(path).absolute()
    need(path.resolve() == path, 'Canonical original metadata path')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 <= info.st_size <= cap,
         'Bounded single-link original metadata')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(info), 'Opened original metadata identity')
        raw = stream.read(cap+1)
        need(len(raw) == info.st_size and stamp(os.fstat(stream.fileno())) == stamp(info),
             'Original metadata unchanged during read')
    need(stamp(path.lstat()) == stamp(info), 'Original metadata path unchanged')
    return raw


def source_admission(expected):
    need(digest(expected), 'Externally fixed independent reader manifest SHA')
    here = Path(__file__).resolve().parent
    raw = original_file(here/'NATURAL_AUDIT_SOURCE_MANIFEST.json', 65536)
    need(sha(raw) == expected, 'Independent reader source manifest identity')
    value = parse(raw)
    need(value['schema'] == 'natural-phase-independent-complete-reader-source-v1'
         and set(value['files']) == SOURCE_FILES, 'Exact independent reader source closure')
    for name,item in value['files'].items():
        body = original_file(here/name, 262144)
        need(item == dict(bytes=len(body),sha256=sha(body)), 'Every independent reader source byte')
    return value['files']


def serial(value):
    if isinstance(value, Fraction):
        return [str(value.numerator),str(value.denominator)]
    if isinstance(value, dict):
        return {key:serial(item) for key,item in value.items()}
    if isinstance(value, (list,tuple)):
        return [serial(item) for item in value]
    return value


def run(args, progress):
    sources = source_admission(args.source_manifest_sha256)
    from audit_bank import BankAudit
    from audit_execution import verify_execution
    from audit_schedule import verify_pilot, verify_training
    from audit_oracle import verify_oracle
    config_raw = original_file(args.config, 65536)
    build_raw = original_file(args.build_receipt, 65536)
    progress['stage'] = 'whole-original-archive'
    bundle = Bundle(args.archive, args.archive_sha256)
    try:
        report = bundle.complete_manifest()
        progress['stage'] = 'frozen-source-and-execution-identity'
        config, binding = verify_source_binding(bundle, config_raw, build_raw, args.build_receipt_sha256)
        execution = verify_execution(bundle, config, report, binding)
        progress['mode'], progress['arm'] = config['mode'], config['arm']
        progress['stage'] = 'complete-private-bank-hash-admission'
        bank = BankAudit(args.bank_root, mode=config['mode'])
        progress['stage'] = 'complete-media-state-gradient-and-decision-schedule'
        method = verify_pilot if config['mode'] == 'pilot' else verify_training
        schedule = method(bundle, report, config, bank)
        if config['mode'] == 'train':
            progress['stage'] = 'fixed-generator-public-policy-relaxation'
            schedule['fixed_generator_oracle'] = verify_oracle(bundle.read, schedule['batches'][-1], prefix='eval_final')
        else:
            need('fixed_generator_oracle.json' not in bundle.files, 'No oracle in train-only zero-update pilot')
        payload_names = {name for name in bundle.files if name.startswith('objects/')}
        need(payload_names == set(schedule.pop('original_payload_names')),
             'Every actual media object is accounted for by complete original output trees')
        need(set(bundle.files) == bundle.read_names,
             'No original file is left outside the independent semantic or recorded-metadata reading scope')
        progress['stage'] = 'final-original-and-auditor-identity'
        bank.postcheck()
        need(source_admission(args.source_manifest_sha256) == sources, 'Reader unchanged throughout the audit')
        need(original_file(args.config,65536) == config_raw and original_file(args.build_receipt,65536) == build_raw,
             'External original configuration/build unchanged throughout the audit')
        bundle.close_checked()
        progress['stage'] = 'complete'
        need(not any(name in sys.modules for name in ('torch','numpy','scipy','mpmath',
             'neural_media_model','neural_media_tree','neural_media_codecs','model_bridge',
             'empirical_entropic_interval','phase_initial')), 'No scientific or producer implementation imported')
        return dict(schema='natural-phase-independent-complete-artifact-audit-v1', passed=True,
            original_archive_sha256=args.archive_sha256, original_archive_bytes=bundle.before[4],
            original_members=len(bundle.files), original_member_bytes=bundle.original_bytes,
            source_manifest_sha256=args.source_manifest_sha256, reader_sources=sources,
            source_binding=binding, execution_record_binding=execution, schedule=serial(schedule),
            actual_media_objects=len(payload_names), actual_model_training_or_reexecution=False,
            original_bytes_modified=False, private_originals_and_audit=True,
            scope='Exact stored media, finite joint laws, CE enclosures, full state/gradient layouts and retained-decision arithmetic; neural instruction execution and population quality are not replayed.')
    except BaseException:
        bundle.close()
        raise


def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


def prepare_output(args):
    args.output = args.output.absolute()
    need(args.output.resolve() == args.output, 'Canonical private output path without symlink parents')
    need(not args.output.is_relative_to(args.bank_root.resolve()),
         'Independent audit output must be outside the original private bank')
    need(not args.output.exists(), 'New private independent-audit output directory')
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('archive','bank-root','config','build-receipt','output'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('archive-sha256','build-receipt-sha256','source-manifest-sha256'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args()
    prepare_output(args)
    write_new(args.output/'REQUEST.json', canonical(dict(schema='natural-independent-audit-request-v1',
        archive_sha256=args.archive_sha256, build_receipt_sha256=args.build_receipt_sha256,
        source_manifest_sha256=args.source_manifest_sha256, scientific_reexecution=False)))
    started, progress = time.monotonic(), {}
    try:
        result = run(args, progress)
    except BaseException as error:
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format())
        write_new(args.output/'FAILURE_TRACEBACK.private.txt', full.encode())
        result = dict(schema='natural-phase-independent-complete-artifact-audit-v1',passed=False,
            original_archive_sha256=args.archive_sha256, source_manifest_sha256=args.source_manifest_sha256,
            failure_type=type(error).__name__,failure=str(error),progress=progress,
            originals_modified=False,scientific_reexecution=False,private_originals_and_audit=True)
    result['independent_reader_wall_seconds'] = time.monotonic()-started
    write_new(args.output/'AUDIT_RESULT.private.json', (json.dumps(result,sort_keys=True,indent=2,
                allow_nan=False)+'\n').encode())
    print(json.dumps(dict(passed=result['passed'], last_stage=progress.get('stage'),
        independent_reader_wall_seconds=result['independent_reader_wall_seconds'],
        original_archive_sha256=args.archive_sha256), sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
