"""Assemble only pinned JSON inputs for the unchanged B R1 saved reader.

Never opens the producer ZIP, target bodies or graph/CAS files, imports its
modules, runs a reader, or starts a service. Actual original files are required.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback

SOURCE = '0610c433831d16eb128b581d38ae58d8b969263bfae036583caecc84393f4c0f'
KEY = 'ndu-text-output-law-two-endpoints-29c21622-v1r1'
READER_KEY = 'ndu-text-output-law-saved-readback-29c21622-v1r1'
REMOTE = '/home/qian-qi/HeptaRuntimeTasks/ndu-text-output-law-29c21622-v1r1'
JOB = '1a2bdf20f82-49c7-b8c0'
ROLES = ('request', 'start', 'status', 'logs', 'run_binding', 'receipt', 'archive_report')
CAPS = {name: 4 << 20 for name in ROLES}
CAPS.update(receipt=2 << 20, archive_report=128 << 20)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            if key in out:
                raise ValueError('Duplicate JSON key')
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False) + '\n').encode('ascii')


def path(value):
    p = PurePosixPath(value)
    if type(value) is not str or not p.is_absolute() or str(p) != value or '..' in p.parts:
        raise ValueError('Explicit canonical absolute POSIX path')
    return value


def sync_dir(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(filename, cap):
    fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1 or not 0 <= a.st_size <= cap:
            raise ValueError('Bounded single-link regular original')
        chunks = []
        while True:
            chunk = os.read(fd, min(1 << 20, cap + 1))
            if not chunk:
                break
            chunks.append(chunk)
            cap -= len(chunk)
            if cap < 0:
                raise ValueError('Original byte ceiling')
        b = os.fstat(fd)
    finally:
        os.close(fd)
    raw = b''.join(chunks)
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if token(a) != token(b) or len(raw) != a.st_size:
        raise ValueError('Complete stable original and EOF')
    return raw


def write(filename, raw, cap=160 << 20):
    if type(raw) is not bytes or len(raw) > cap:
        raise ValueError('Bounded output bytes')
    fd = os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError('Short write')
            view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_dir(Path(filename).parent)
    if read(filename, len(raw)) != raw:
        raise ValueError('Whole create-only output readback')
    return pin(raw)


def unwrapped(raw, representation):
    obj = parse(raw)
    if representation == 'flat-json':
        if type(obj) is not dict or any(k in obj for k in ('content', 'isError', 'structuredContent')):
            raise ValueError('Actual flat original, not an envelope')
        return obj
    if representation != 'tool-envelope' or type(obj) is not dict or obj.get('isError') is True:
        raise ValueError('Explicit original normal representation')
    blocks = [x['text'] for x in obj.get('content', ()) if x.get('type') == 'text']
    if len(blocks) != 1:
        raise ValueError('One complete original JSON text block; no allSettled wrapper')
    return parse(blocks[0])


def assemble(spec, out):
    if set(spec) != {'schema', 'job_id', 'normal_representation', 'start_representation',
                     'originals', 'normal_files_root', 'metadata_output', 'reader_output'}:
        raise ValueError('Exact metadata spec fields')
    if spec['schema'] != 'repo-audit.text-law-success-metadata-input.v1' or spec['job_id'] != JOB:
        raise ValueError('This actual B R1 normal only, no prior failed run')
    if set(spec['originals']) != set(ROLES):
        raise ValueError('All seven complete JSON originals')
    for name in ('normal_files_root', 'metadata_output', 'reader_output'):
        p = path(spec[name])
        protected = (REMOTE + '/source', REMOTE + '/first_actual_v1r1')
        if (not p.startswith(REMOTE + '/')
                or any(p == q or p.startswith(q + '/') for q in protected)):
            raise ValueError('Independent metadata and reader output under the fixed root')
    paths = [spec[k] for k in ('normal_files_root', 'metadata_output', 'reader_output')]
    if (len(set(paths)) != 3 or any(a.startswith(b + '/')
            for a in paths for b in paths if a != b)):
        raise ValueError('Separate create-only metadata, uploaded normals and reader outputs')
    bodies = {}; records = {}; total = 0
    for role in ROLES:
        item = spec['originals'][role]
        if type(item) is not dict or set(item) != {'local_path', 'bytes', 'sha256'}:
            raise ValueError('Root supplies an exact existing original file pin')
        raw = read(item['local_path'], CAPS[role]); total += len(raw)
        write(out / 'originals' / (role + '.original.json'), raw, CAPS[role])
        if pin(raw) != {k: item[k] for k in ('bytes', 'sha256')} or total > 160 << 20:
            raise ValueError('Whole original identity or total metadata byte ceiling')
        bodies[role] = raw; records[role] = pin(raw)
    req = parse(bodies['request']); rb = parse(bodies['run_binding'])
    receipt = parse(bodies['receipt']); report = parse(bodies['archive_report'])
    status = unwrapped(bodies['status'], spec['normal_representation'])
    logs = unwrapped(bodies['logs'], spec['normal_representation'])
    start = unwrapped(bodies['start'], spec['start_representation'])
    if (status.get('job_id') != JOB or logs.get('job_id') != JOB or status.get('state') != 'succeeded'
            or status.get('exit_code') != 0 or start.get('job', {}).get('id') != JOB):
        raise ValueError('Actual terminal success required; no inferred completion')
    producer_out = REMOTE + '/first_actual_v1r1'; source_root = REMOTE + '/source'
    if (rb.get('source_manifest_sha256') != SOURCE or rb.get('normal_key') != KEY
            or rb.get('output_root') != producer_out or req.get('idempotency_key') != KEY):
        raise ValueError('Exact frozen source, original key and actual producer destination')
    args = req['args']
    if len(args) != 14 or args[:4] != ['-I', '-B', '-u', source_root + '/source/run_text_law_once.py']:
        raise ValueError('Actual original producer invocation')
    rb_path = path(args[9])
    if args[4:] != ['--root', source_root, '--source-sha', SOURCE, '--binding', rb_path,
                    '--binding-sha', records['run_binding']['sha256'], '--output', producer_out]:
        raise ValueError('Original run binding path and exact original request arguments')
    arc = {k: report[k] for k in ('path', 'bytes', 'sha256')}
    if (arc['path'] != producer_out + '/ORIGINALS.zip' or type(arc['bytes']) is not int
            or not 0 < arc['bytes'] <= 25 << 30 or type(arc['sha256']) is not str
            or len(arc['sha256']) != 64 or any(c not in '0123456789abcdef' for c in arc['sha256'])
            or report.get('passed') is not True or report.get('full_member_sha_and_eof_crc_checked') is not True
            or receipt.get('schema') != 'ndu.text-law.receipt.v1' or receipt.get('passed') is not True
            or receipt.get('error') is not None or receipt.get('preservation_errors')
            or receipt.get('source_manifest_sha256') != SOURCE
            or receipt.get('binding_sha256') != records['run_binding']['sha256']
            or receipt.get('archive') != {k: report[k] for k in ('path', 'bytes', 'sha256', 'member_count', 'passed')}):
        raise ValueError('Consistent original successful receipt/report; archive is not read here')
    normal = {k: {'path': spec['normal_files_root'] + '/' + k + '.original.json', **records[k]}
              for k in ('request', 'start', 'status', 'logs')}
    normal.update(job_id=JOB, representation=spec['normal_representation'],
                  start_representation=spec['start_representation'])
    saved = {'schema': 'ndu.text-law.saved-input.v1', 'source_manifest_sha256': SOURCE,
             'output_root': producer_out, 'normal': normal, 'archive': arc,
             'run_binding': {'path': rb_path, **records['run_binding']},
             'receipt': {'path': producer_out + '/RECEIPT.json', **records['receipt']},
             'archive_report': {'path': producer_out + '/ARCHIVE_REPORT.json', **records['archive_report']}}
    metadata = {'schema': 'ndu.text-law.reader-metadata.v1', 'source_root': source_root,
                'source_manifest_sha256': SOURCE, 'saved_input': saved, 'reader_output': spec['reader_output']}
    raw = encoded(metadata); meta_pin = write(out / 'READER_METADATA_INPUT.json', raw, 4 << 20)
    remote_spec = spec['normal_files_root'] + '/READER_METADATA_INPUT.json'
    argv = [rb['execution']['python'], '-I', '-B', source_root + '/executor/make_request.py',
            '--mode', 'reader', '--spec', remote_spec, '--spec-sha', meta_pin['sha256'],
            '--output', spec['metadata_output']]
    transfer = [{'local_path': str(out / 'originals' / (k + '.original.json')), **normal[k]}
                for k in ('request', 'start', 'status', 'logs')]
    transfer.append({'local_path': str(out / 'READER_METADATA_INPUT.json'), 'path': remote_spec, **meta_pin})
    write(out / 'UPLOAD_PLAN.json', encoded({'create_only_or_existing_exact_bytes': True, 'files': transfer}))
    write(out / 'ROOT_NEXT_METADATA_COMMAND.json', encoded({'argv': argv,
        'source_manifest_sha256': SOURCE, 'reader_key_unchanged': READER_KEY,
        'generated_request': spec['metadata_output'] + '/NORMAL_REQUEST.json',
        'service_started_here': False, 'root_review_and_service_execution_still_required': True}))
    return {'metadata_prepared': True, 'input_bytes': total, 'original_pins': records,
            'original_run_binding_path_preserved': rb_path, 'metadata_spec': meta_pin,
            'normal_full_stream_admission': 'deferred to unchanged original reader',
            'archive_or_typed_graph_read_here': False, 'reader_result': None,
            'scientific_execution_or_success_inferred': False}


def main():
    start = time.monotonic()
    signal.signal(signal.SIGALRM, lambda *a: os._exit(124))
    signal.signal(signal.SIGXCPU, lambda *a: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, 180)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 150))
    resource.setrlimit(resource.RLIMIT_AS, (1536 << 20, 1536 << 20))
    p = argparse.ArgumentParser(); p.add_argument('--input', required=True); p.add_argument('--output', required=True)
    args = p.parse_args(); out = Path(args.output); out.mkdir(mode=0o700)
    sync_dir(out); sync_dir(out.parent); (out / 'originals').mkdir(mode=0o700)
    sync_dir(out / 'originals'); sync_dir(out)
    result = None; error = None
    try:
        raw = read(args.input, 1 << 20); write(out / 'INPUT.original.json', raw, 1 << 20)
        result = assemble(parse(raw), out)
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    report = {'schema': 'repo-audit.text-law-success-metadata-result.v1',
              'passed': error is None and result is not None, 'result': result, 'error': error,
              'wall_seconds': time.monotonic() - start, 'model_reader_target_native_calls': 0,
              'hard_termination_guarantees_only_prior_durable_prefix': True}
    write(out / 'RESULT.json', encoded(report), 4 << 20)
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
    os._exit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
