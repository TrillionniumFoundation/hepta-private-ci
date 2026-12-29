"""Root-only metadata preparation with full read-attempt history for the frozen Q13 R6 reader.

No H, Core, native, SMT, model, optimizer, or complete-reader execution.
Each batch has one explicit service source and one explicit artifact directory.
"""
from pathlib import Path
import argparse
import hashlib
import importlib
import importlib.util
import json
import os
import re
import resource
import signal
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent.parent
READER_MF = 'f1e11b87bf4ecd6310e7ef810b4519211ab19221a8177b967104dab3612bf31a'
MAX_DOCUMENT = 8 << 20
RECOVERY_ROOT = Path('/workspace/scratch/29c21622cfa1/runtime_hia_q13_page_transport_recovery_v2')
RECOVERY_SOURCE_SHA = 'c1465b0861b5679d36ffdf811852b283018fab83554f17c90aa1c449015dd21c'
RECOVERY_PLAN_SHA = '9e3006d47485b5973134d72ebd8edac26f5f0d912d9af78a21d3247c4dd22a1b'
ADDITIONAL_ROOT = Path('/dev/shm/repo_audit_q13_page_transport_recovery_v3r1')
ADDITIONAL_SOURCE_SHA = '83d5530ae16ac86ed832d8f3c6d6250e428536f6596711424771896023581a8a'
ADDITIONAL_PLAN_SHA = '8619750be473d7b3b87a4a43b08e576699f3fd7181951c3b06fee896b829c673'
SELECTION_SHA = 'b172fb2935e2e7bfd90c4fcaa42b5254be78e735607b23aa27527942faca32ce'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def jb(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False,
                       allow_nan=False, separators=(',', ':')) + '\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def unique(items):
        out = {}
        for k, v in items:
            require(k not in out, 'duplicate JSON key')
            out[k] = v
        return out
    def bad(value):
        raise ValueError('nonfinite JSON: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def read(path):
    path = Path(path)
    require(path.is_absolute() and path.is_file() and not path.is_symlink(), 'regular explicit original')
    first = path.stat()
    require(first.st_size <= MAX_DOCUMENT, 'bounded metadata original')
    raw = path.read_bytes()
    last = path.stat()
    require((first.st_size, first.st_mtime_ns, first.st_ctime_ns) ==
            (last.st_size, last.st_mtime_ns, last.st_ctime_ns) and len(raw) == first.st_size,
            'stable whole original')
    return raw


def fp(path):
    return {'path': str(Path(path)), **pin(read(path))}


def write(path, raw):
    require(len(raw) <= 16 << 20, 'bounded generated metadata')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    require(read(path) == raw, 'written metadata full readback')
    return fp(path)


def bound_source(root, expected_sha):
    path = root / 'SOURCE_MANIFEST.json'
    raw = read(path)
    require(pin(raw)['sha256'] == expected_sha, 'fixed reader manifest')
    obj = parse(raw)
    require(obj['member_count'] == len(obj['members']) == 13, 'fixed reader payload count')
    seen = set()
    for item in obj['members']:
        name = item['path']
        require(name not in seen and not Path(name).is_absolute() and '..' not in Path(name).parts,
                'manifest member name')
        seen.add(name)
        require(pin(read(root / name)) == {k: item[k] for k in ('bytes', 'sha256')}, 'frozen helper identity')
    return fp(path)


def copy_new_call_chain(row, output, helpers):
    """Only completed new 00/12 chains. Never create an accepted envelope."""
    directory = Path(row['service_source'])
    result = helpers.service(read(directory / 'RESULT.json'))
    require(result.get('status') == 'CHAIN_COMPLETE_FULL_ARTIFACT_PAGES_PENDING'
            and result.get('completed_stages') == list(helpers.STAGES), 'new source chain is not complete')
    target = output / 'normalized_new_v4' / ('batch_%02d' % row['batch'])
    copies = []

    def copy(path, destination):
        raw = read(path)
        result_pin = write(destination, raw)
        copies.append({'source': fp(path), 'copy': result_pin,
                       'representation': 'exact source bytes, not reconstructed transport'})

    for stage in helpers.STAGES:
        request_path = directory / (stage + '.REQUEST.json')
        request = parse(read(request_path))
        wanted_key = 'ndu-q13-role-completion-%02d-29c21622-v4-fresh-context-%s' % (row['batch'], stage.lower())
        require(request.get('request_key') == wanted_key, 'explicit new V4 request namespace')
        calls = sorted(p for p in directory.glob(stage + '.CALL_*.original.json')
                       if re.fullmatch(re.escape(stage) + r'\.CALL_\d{4}\.original\.json', p.name))
        require(0 < len(calls) <= 128 and [p.name for p in calls] ==
                [stage + '.CALL_%04d.original.json' % i for i in range(len(calls))], 'complete CALL sequence')
        terminal_path = directory / (stage + '.COMPLETED.original.json')
        terminal = helpers.service(read(terminal_path))
        require(terminal.get('status') == 'completed'
                and jb(terminal) == jb(helpers.service(read(calls[-1]))), 'actual terminal response')
        initial = helpers.service(read(calls[0]))
        require(initial.get('status') in ('accepted', 'unknown', 'completed'), 'actual initial response')
        if initial['status'] == 'completed':
            require(len(calls) == 1, 'no invented observation after synchronous completed initial')
        copy(request_path, target / request_path.name)
        copy(calls[0], target / (stage + '.INITIAL.original.json'))
        for i, p in enumerate(calls[1:], 1):
            copy(p, target / (stage + '.POLL_%03d.original.json' % i))
        copy(terminal_path, target / terminal_path.name)
        for p in calls:
            copy(p, output / 'original_new_v4_calls' / ('batch_%02d' % row['batch']) / p.name)
            stem = p.name.removesuffix('.original.json')
            for suffix in ('.DISPATCH_REQUEST.json', '.TOOL_RESPONSE.original.json'):
                sidecar = directory / (stem + suffix)
                copy(sidecar, output / 'original_new_v4_calls' / ('batch_%02d' % row['batch']) / sidecar.name)
        if stage in ('NATIVE_PROOF', 'EVALUATE'):
            for kind in ('STATUS', 'LOGS'):
                p = directory / (stage + '.NORMAL_' + kind + '.original.json')
                copy(p, target / p.name)
    copy(directory / 'RESULT.json', target / 'RESULT.json')
    write(output / ('batch_%02d.CALL_COPY_INDEX.json' % row['batch']), jb(copies))
    return target


def normal_complete(item, helpers, catalog):
    initial = helpers.service(read(item['initial']['path']))
    require(initial.get('status') in ('accepted', 'unknown'), 'proof/evaluate original started job')
    operation = initial['operation']
    status = helpers.service(read(item['normal']['status']['path']))
    require(status.get('job_id') == operation['job_id'] and status.get('state') == 'succeeded'
            and type(status.get('exit_code')) is int and status['exit_code'] == 0, 'terminal normal success')
    require(all(status.get(k) is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
            and all(status.get(k) is False for k in ('timed_out', 'cancelled', 'automatic_retry')), 'normal flags')
    streams = {k: bytearray() for k in ('stdout', 'stderr')}
    ended = {}
    for page in item['normal']['pages']:
        value = helpers.service(read(page['path']))
        require(value['job_id'] == operation['job_id'], 'normal original job')
        for name, buf in streams.items():
            r = value[name]
            raw = bytes.fromhex(r['bytes_hex'])
            require(raw.hex() == r['bytes_hex'] and raw == r['text'].encode()
                    and r['offset'] == len(buf) and r['next_offset'] == len(buf) + len(raw)
                    and r['next_offset'] <= r['size'] and r['eof'] == (r['next_offset'] == r['size']),
                    'complete normal original byte sequence')
            require(not ended.get(name) or (not raw and r['eof']), 'nothing after normal EOF')
            buf.extend(raw)
            ended[name] = r['eof']
            require(len(buf) <= 4 << 20, 'bounded normal stream')
    for name, buf in streams.items():
        require(ended.get(name) and status['log_bytes'][name] == {'seen': len(buf), 'stored': len(buf)}
                and status['log_synced'][name] is True and status['log_truncated'][name] is False
                and status['log_errors'][name] is None, 'whole durable normal stream')
    require(not streams['stderr'], 'zero normal stderr')
    report = parse(bytes(streams['stdout']))
    terminal = helpers.service(read(item['completed']['path']))
    require(report.get('complete') is True and report.get('schema') == 'hia-agent-worker-report-v1'
            and report['request_sha256'] == operation['request_sha256']
            and report['catalog_sha256'] == catalog and jb(report['response']) == jb(terminal),
            'normal report binds actual terminal operation')


def artifact_transport_complete(item, expected, helpers, catalog):
    if item['source_kind'] == 'git_complete_original':
        require(item['historical_page_custody_reaudited'] is False, 'no invented historical pages')
        raw = read(item['complete']['path'])
        require(pin(raw) == {k: item['complete'][k] for k in ('bytes', 'sha256')}
                and pin(raw)['sha256'] == expected['sha256'], 'whole Git original artifact bytes')
        return {'kind': 'git_complete_original', 'bytes': len(raw), 'sha256': expected['sha256'],
                'historical_page_chain_reaudited': False}
    require(item['source_kind'] == 'paged_originals', 'explicit artifact transport')
    cursor = None
    total = 0
    digest = hashlib.sha256()
    for index, page in enumerate(item['pages']):
        request = parse(read(page['request']['path']))
        require(jb(request['artifact']) == jb(expected) and request.get('catalog_sha256') == catalog
                and request.get('max_bytes') == 65536, 'same official page ref/profile')
        if index == 0:
            require('cursor' not in request, 'true first page')
        else:
            require(type(cursor) is str and request.get('cursor') == cursor, 'original opaque cursor continuity')
        terminal = helpers.service(read(page['completed']['path']))
        require(terminal.get('status') == 'completed', 'page not complete')
        value = terminal['result']
        require(jb(value['artifact']) == jb(expected) and value['encoding'] == 'utf8'
                and type(value['content']) is str and 'next_cursor' in value, 'actual artifact page')
        raw = value['content'].encode('utf8')
        require(0 < len(raw) <= 65536, 'whole bounded page content')
        digest.update(raw)
        total += len(raw)
        require(total <= MAX_DOCUMENT, 'whole artifact byte bound')
        cursor = value['next_cursor']
        require(cursor is None or (type(cursor) is str and 0 < len(cursor) <= 8192), 'opaque next cursor')
        require(cursor is not None or index == len(item['pages']) - 1, 'no extra page after EOF')
    require(cursor is None and digest.hexdigest() == expected['sha256'], 'whole artifact SHA and explicit EOF')
    return {'kind': 'paged_originals', 'pages': len(item['pages']), 'bytes': total,
            'sha256': digest.hexdigest(), 'scientific_body_not_decoded': True}


def prepare(args, output):
    selected_raw = read(ROOT / 'SELECTION.json')
    require(pin(selected_raw)['sha256'] == SELECTION_SHA, 'all original 24 service and 96 artifact selections pinned')
    selected = parse(selected_raw)
    require([r['batch'] for r in selected['batches']] == list(range(24)), 'fixed 24 unique selections')
    reader_root = Path(selected['reader_source_root'])
    source_pin = bound_source(reader_root, READER_MF)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(reader_root / 'source'))
    helpers = importlib.import_module('q13_build_binding')
    capture = importlib.import_module('q13_capture_plan')
    recovery_source = RECOVERY_ROOT / 'source/recovery.py'
    recovery_raw = read(recovery_source)
    require(pin(recovery_raw)['sha256'] == RECOVERY_SOURCE_SHA, 'fixed pure metadata recovery module')
    recovery_plan_raw = read(RECOVERY_ROOT / 'RECOVERY_PLAN.json')
    require(pin(recovery_plan_raw)['sha256'] == RECOVERY_PLAN_SHA, 'unchanged V2 three-entry plan')
    recovery_plan = parse(recovery_plan_raw)
    require(recovery_plan['schema'] == 'q13.exact-read-attempt-recovery.v1' and
            [r['batch'] for r in recovery_plan['entries']] == [13, 15, 0] and
            all(r['kind'] == 'cost_ledger' for r in recovery_plan['entries']), 'three explicit ended reads only')
    require('q13_read_recovery' not in sys.modules, 'fresh analysis module namespace')
    spec = importlib.util.spec_from_file_location('q13_read_recovery', recovery_source)
    recovery = importlib.util.module_from_spec(spec)
    sys.modules['q13_read_recovery'] = recovery
    spec.loader.exec_module(recovery)
    additional_source = ADDITIONAL_ROOT / 'source/recovery.py'
    additional_raw = read(additional_source)
    additional_plan_raw = read(ADDITIONAL_ROOT / 'RECOVERY_PLAN.json')
    require(pin(additional_raw)['sha256'] == ADDITIONAL_SOURCE_SHA and
            pin(additional_plan_raw)['sha256'] == ADDITIONAL_PLAN_SHA,
            'fixed additional-two source and plan')
    additional_plan = parse(additional_plan_raw)
    additional_pairs = ((8, 'cost_ledger'), (17, 'measurements'))
    require(additional_plan['schema'] == 'q13.exact-read-attempt-recovery.additional-two.v3r1' and
            tuple((r['batch'], r['kind']) for r in additional_plan['entries']) == additional_pairs,
            'exactly batch08 cost and batch17 measurements')
    require('q13_read_additional2' not in sys.modules, 'fresh additional analysis namespace')
    extra_spec = importlib.util.spec_from_file_location('q13_read_additional2', additional_source)
    additional = importlib.util.module_from_spec(extra_spec)
    sys.modules['q13_read_additional2'] = additional
    extra_spec.loader.exec_module(additional)
    require(tuple(helpers.KINDS) == ('native_evidence', 'measurements', 'evaluation_receipt', 'cost_ledger'),
            'unchanged exact four artifact kinds')
    records, transports, recovery_history, choices = [], [], [], []
    for row in selected['batches']:
        directory = Path(row['service_source'])
        if row['service_mode'] == 'complete_new_v4_calls':
            directory = copy_new_call_chain(row, output, helpers)
        else:
            require(row['service_mode'] == 'existing_normalized_originals', 'declared source mode')
        stages = {s: helpers.service_files(directory, s) for s in helpers.STAGES}
        for stage in ('NATIVE_PROOF', 'EVALUATE'):
            normal_complete(stages[stage], helpers, capture.CATALOG)
        proof = helpers.service(read(stages['NATIVE_PROOF']['completed']['path']))
        evaluation = helpers.service(read(stages['EVALUATE']['completed']['path']))
        refs = capture.get_refs(proof, evaluation)
        artifacts = {}
        for kind in helpers.KINDS:
            if kind == 'cost_ledger' and row['batch'] in (0, 13, 15):
                item, history_pin = recovery.normalize(row['batch'], output)
                recovery_history.append(history_pin)
                choices.append((row['batch'], kind, 'original_V2_recovery'))
            elif (row['batch'], kind) in additional_pairs:
                item, history_pin = additional.normalize(row['batch'], kind, output)
                recovery_history.append(history_pin)
                choices.append((row['batch'], kind, 'additional_two_V3_recovery'))
            else:
                item = helpers.artifact_files(Path(row['artifact_directory']) / kind)
                choices.append((row['batch'], kind, 'unchanged_original_selection'))
            require(item['source_kind'] == row['artifact_mode'], 'no fallback to another artifact root or mode')
            transports.append({'batch': row['batch'], 'artifact': kind,
                               **artifact_transport_complete(item, refs[kind], helpers, capture.CATALOG)})
            artifacts[kind] = item
        record = {'batch': row['batch'], 'stages': stages, 'artifacts': artifacts}
        write(output / ('batch_%02d.BINDING.json' % row['batch']), jb(record))
        records.append(record)
    metadata = {'container_kind': 'verified_compact_recovery_v1'}
    for name, expected in (('archive', helpers.COMPACT_PIN), ('receipt', helpers.RECEIPT_PIN)):
        metadata[name] = fp(selected['metadata'][name])
        require({k: metadata[name][k] for k in expected} == expected, 'fixed compact metadata identity')
    storage_note = ROOT / 'provenance/BATCH00_LOCAL_STORAGE_RECOVERY.original.json'
    require(pin(read(storage_note)) == {'bytes': 527,
            'sha256': '40347db75a733e46c576d32b614c52a4468a3f1cd827c8f62a7f1a7cf1cc0c6f'},
            'exact root-reported local-only batch00 cache persistence note')
    history = [fp(path) for path in selected['history']] + recovery_history + [fp(storage_note)]
    require(len(recovery_history) == 5, 'all five complete original read-attempt histories archived')
    require(len(choices) == 96 and len({(b, k) for b, k, _ in choices}) == 96 and
            {(b, k) for b, k, mode in choices if mode != 'unchanged_original_selection'} ==
            {(0, 'cost_ledger'), (13, 'cost_ledger'), (15, 'cost_ledger'), (8, 'cost_ledger'), (17, 'measurements')} and
            sum(mode == 'unchanged_original_selection' for _, _, mode in choices) == 91,
            'exact five recovery selections; other 91 unchanged')
    require(read(additional_source) == additional_raw and
            read(ADDITIONAL_ROOT / 'RECOVERY_PLAN.json') == additional_plan_raw,
            'additional source and plan unchanged')
    require(read(recovery_source) == recovery_raw and read(RECOVERY_ROOT / 'RECOVERY_PLAN.json') == recovery_plan_raw,
            'pure metadata helper and fixed recovery selection unchanged')
    require(len(history) <= 128, 'bounded explicit history')
    require(read(ROOT / 'SELECTION.json') == selected_raw, 'selection unchanged')
    require(bound_source(reader_root, READER_MF) == source_pin, 'reader source unchanged')
    imported = {name: fp(Path(module.__file__)) for name, module in sys.modules.items()
                if name in ('q13_build_binding', 'q13_capture_plan', 'q13_io', 'q13_metadata', 'role_join', 'q13_read_recovery', 'q13_read_additional2')}
    require(set(imported) == {'q13_build_binding', 'q13_capture_plan', 'q13_io', 'q13_metadata', 'role_join', 'q13_read_recovery', 'q13_read_additional2'},
            'fixed seven analysis helper imports only')
    binding = {'schema': 'q13.complete-official.saved-binding.recovery-v3r1',
               'authorized_saved_data_readback': bool(args.authorize_saved_readback),
               'new_service_native_model_execution_authorized': False,
               'source_manifest_sha256': READER_MF, 'metadata': metadata,
               'batches': records, 'history': history, 'missing': [], 'all_inputs_located': True,
               'legacy_requests_may_be_recovered_semantic': True,
               'no_claim_recovered_text_equals_lost_original_wire_bytes': True}
    binding_pin = write(output / 'ROOT_BINDING.json', jb(binding))
    write(output / 'TRANSPORT_METADATA_CHECKS.json', jb(transports))
    write(output / 'ANALYSIS_IMPORTS.json', jb(imported))
    write(output / 'ACTUAL_SELECTIONS.json', jb(choices))
    write(output / 'RESULT.json', jb({'schema': 'q13.explicit-final-binding-preparation.v5r1-five-read-histories',
          'passed_metadata_preparation': True, 'binding': binding_pin, 'batches': 24, 'artifacts': 96,
          'analysis_imports': len(imported), 'candidate_imports': 0, 'complete_reader_executions': 0,
          'new_H_Core_native_SMT_model_calls': 0, 'scientific_words_or_edges_audited': False,
          'new00_and12_selected': True, 'batch20_original_git_bodies_selected': True,
          'complete_read_attempt_histories': len(recovery_history),
          'original_unchanged_artifact_selections': 91,
          'additional_recovery_pairs': additional_pairs,
          'failed_original_read_execution_status_rewritten': False,
          'R6_reader_source_changed': False,
          'performance_claim': False}))
    return binding_pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--authorize-saved-readback', action='store_true')
    args = parser.parse_args()
    output = Path(args.output)
    require(output.is_absolute(), 'absolute create-only output')
    output.mkdir(exist_ok=False)
    start = time.monotonic()
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(90)
    resource.setrlimit(resource.RLIMIT_CPU, (60, 60))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    if hasattr(os, 'sched_getaffinity'):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    try:
        result = prepare(args, output)
    except BaseException as exc:
        write(output / 'FAILED_PREPARATION.json', jb({'schema': 'q13.binding-preparation.failure.v1',
              'passed': False, 'error_type': type(exc).__name__, 'error': str(exc),
              'traceback': traceback.format_exc(), 'elapsed_seconds': time.monotonic() - start,
              'no_retry_performed': True, 'complete_reader_executions': 0}))
        raise
    print(jb({'state': 'metadata_binding_ready', 'binding': result,
              'actual_official_reader_executed': False}).decode(), end='', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
