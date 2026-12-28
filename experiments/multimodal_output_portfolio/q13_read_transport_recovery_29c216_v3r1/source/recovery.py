"""Root-only exact saved-page recovery and metadata normalization; no H calls.

This module parses transport envelopes and joins opaque UTF-8 content. It never
parses scientific artifact content or evaluates a Core, native or model.
"""
from pathlib import Path
import argparse
import base64
import hashlib
import json
import os
import re
import resource
import signal
import sys

ROOT = Path(__file__).resolve().parent.parent
CATALOG = 'e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9'
PLAN_SHA = '8619750be473d7b3b87a4a43b08e576699f3fd7181951c3b06fee896b829c673'
PAIRS = ((8, 'cost_ledger'), (17, 'measurements'))
CONTRACT = 'hepta.hia.agent-native.v1'
CAP = 8 << 20
ERRORS = (
    b'tool call error: tool call failed for `codex_apps/h.hia_read`\n\nCaused by:\n    Mcp error: -32603: Internal error',
    b'tool call error: tool call failed for `codex_apps/h.hia_read`\n\nCaused by:\n    Mcp error: -32603: MCP request timed out',
)


def need(ok, why):
    if type(ok) is not bool or not ok:
        raise ValueError(why)


def jb(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(',', ':')) + '\n').encode('utf8')


def parse(raw):
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def bad(value):
        raise ValueError('nonfinite JSON ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, wanted=None):
    path = Path(path)
    need(path.is_absolute() and path.is_file() and not path.is_symlink(), 'explicit regular original')
    before = path.stat()
    need(before.st_size <= CAP, 'bounded original')
    raw = path.read_bytes()
    after = path.stat()
    need((before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
         (after.st_size, after.st_mtime_ns, after.st_ctime_ns) and len(raw) == before.st_size,
         'stable whole original')
    if wanted is not None:
        need(pin(raw) == {k: wanted[k] for k in ('bytes', 'sha256')}, 'saved byte identity')
    return raw


def fp(path):
    return {'path': str(path), **pin(read(path))}


def write(path, raw):
    need(type(raw) is bytes and len(raw) <= CAP, 'bounded exact bytes')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        need(read(path) == raw, 'create-only path already has different bytes')
        return fp(path)
    with path.open('xb') as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    fd = os.open(path.parent, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read(path) == raw, 'complete new byte readback')
    return fp(path)


def row_for(batch, kind):
    raw = read(ROOT / 'RECOVERY_PLAN.json')
    need(pin(raw)['sha256'] == PLAN_SHA, 'fixed additional-two recovery plan bytes')
    plan = parse(raw)
    need(plan['schema'] == 'q13.exact-read-attempt-recovery.additional-two.v3r1' and
         tuple((r['batch'], r['kind']) for r in plan['entries']) == PAIRS,
         'only two declared ended reads; no batch00/13/15 dispatch')
    need(type(batch) is int and type(kind) is str and (batch, kind) in PAIRS,
         'explicit batch and artifact kind')
    rows = [r for r in plan['entries'] if (r['batch'], r['kind']) == (batch, kind)]
    need(len(rows) == 1, 'one declared ended read')
    return rows[0]


def seed(row):
    destination = Path(row['new_output_directory'])
    need(destination.is_absolute(), 'explicit independent output')
    copies = []
    first = parse(read(row['initial_ref_source']['path'], row['initial_ref_source']))
    original = parse(read(row['source_evaluation_completed']['path'], row['source_evaluation_completed']))
    field = {'cost_ledger': 'full_cost_ledger', 'measurements': 'measurements'}[row['kind']]
    need(row['source_evaluation_field'] == field and original.get('status') == 'completed' and
         original.get('contract_version') == CONTRACT and
         jb(original['result'][field]) == jb(row['request']['artifact']) and
         jb(first['request']['artifact']) == jb(row['request']['artifact']) and
         first['request']['catalog_sha256'] == CATALOG and first['request']['max_bytes'] == 65536,
         'actual evaluate artifact field and original first request')
    for key, name in (('initial_ref_source', 'ROOT_INITIAL_REF_SOURCE.json'),
                      ('source_evaluation_completed', 'SOURCE_EVALUATE_COMPLETED.original.json')):
        item = row[key]
        copied = write(destination / name, read(item['path'], item))
        copies.append({'source': item, 'copy': copied})
    for item in row['source_files']:
        name = Path(item['path']).name
        need(re.fullmatch(r'PAGE_\d{3}\.(?:REQUEST\.json|RESPONSE\.original\.json|POLL_\d{3}\.original\.json)', name) is not None,
             'exact bounded page-original namespace')
        copied = write(destination / name, read(item['path'], item))
        copies.append({'source': item, 'copy': copied})
    write(destination / 'SEED_INDEX.json', jb({'schema': 'q13.page-recovery.seed.v1',
          'plan_entry': row, 'exact_original_copies': copies,
          'old_transport_remote_execution_status': 'UNKNOWN',
          'old_directories_modified': False, 'new_scientific_execution': False}))
    return destination


def ordered_originals(directory, page):
    stem = 'PAGE_%03d' % page
    initial = directory / (stem + '.RESPONSE.original.json')
    polls = sorted(directory.glob(stem + '.POLL_*.original.json'))
    need(all(re.fullmatch(re.escape(stem) + r'\.POLL_\d{3}\.original\.json', p.name) for p in polls),
         'exact poll filename')
    need(len(polls) <= 25, 'original fixed per-page read bound')
    # A saved argument without a whole returned text is an unresolved actual
    # invocation, not evidence that dispatch never occurred. Do not reuse it.
    for sidecar in directory.glob(stem + '.*.REQUEST_ARGUMENTS.json'):
        response = Path(str(sidecar).removesuffix('.REQUEST_ARGUMENTS.json'))
        need(response.is_file(), 'saved invocation has no whole response; explicit root recovery required')
    return ([initial] if initial.exists() else []) + polls


def official_chain(paths):
    official, unknown = [], []
    for path in paths:
        raw = read(path)
        if raw in ERRORS:
            unknown.append(path)
            continue
        value = parse(raw)
        need(type(value) is dict and value.get('contract_version') == CONTRACT, 'real official envelope')
        official.append((path, value))
    if not official:
        return official, unknown
    first = official[0][1]
    started = first.get('status') in ('accepted', 'unknown')
    if not started:
        need(first.get('status') == 'completed' and len(official) == 1, 'single synchronous original')
        return official, unknown
    operation = first.get('operation')
    need(type(operation) is dict and all(type(operation.get(k)) is str and operation[k]
         for k in ('job_id', 'host', 'request_sha256')), 'actual read operation identity')
    for i, (_, value) in enumerate(official):
        status = value.get('status')
        if status == 'completed':
            need(i == len(official) - 1, 'nothing after actual completed response')
        elif status == 'unknown':
            error = value.get('error', {})
            need(error.get('code') == 'HIA_OBSERVATION_UNAVAILABLE' and
                 error.get('phase') == 'runtime_observation' and error.get('retry_action') == 'observe_original'
                 and value.get('request_id') == first.get('request_id')
                 and type(value.get('operation')) is dict, 'only same-operation official observe-original state')
        else:
            need(status in ('accepted', 'pending'), 'no discarded official rejection')
        if value.get('operation') is not None:
            need(all(value['operation'].get(k) == operation[k] for k in
                     ('job_id', 'host', 'request_sha256')), 'same actual operation if supplied')
    return official, unknown


def page_data(request, terminal):
    need(terminal.get('status') == 'completed' and type(terminal.get('request_id')) is str
         and len(terminal['request_id']) > 0, 'real terminal read identity')
    value = terminal['result']
    need(jb(value['artifact']) == jb(request['artifact']) and value['encoding'] == 'utf8'
         and type(value['content']) is str and 'next_cursor' in value, 'actual opaque artifact page')
    raw = value['content'].encode('utf8')
    need(0 < len(raw) <= request['max_bytes'], 'original page byte cap')
    cursor = value['next_cursor']
    need(cursor is None or (type(cursor) is str and 0 < len(cursor) <= 8192), 'real cursor or EOF')
    return raw, cursor


def state(batch, kind):
    row = row_for(batch, kind)
    directory = seed(row)
    request = parse(read(directory / 'PAGE_000.REQUEST.json'))
    need(set(request) == {'artifact', 'catalog_sha256', 'max_bytes'} and
         request['catalog_sha256'] == CATALOG and type(request['max_bytes']) is int
         and request['max_bytes'] == 65536 and jb(request['artifact']) == jb(row['request']['artifact']),
         'same first artifact/catalog/max_bytes')
    pieces, cursors = [], set()
    for page in range(64):
        stem = 'PAGE_%03d' % page
        request_path = directory / (stem + '.REQUEST.json')
        if request_path.exists():
            need(jb(parse(read(request_path))) == jb(request), 'exact prior cursor request')
        else:
            write(request_path, jb(request))
        originals = ordered_originals(directory, page)
        official, unknown = official_chain(originals)
        if not official or official[-1][1].get('status') != 'completed':
            polls = [p for p in originals if '.POLL_' in p.name]
            need(len(polls) < 25, 'read observation bound reached; no implicit new budget')
            number = max([int(p.name.split('.POLL_')[1].split('.')[0]) for p in polls], default=0) + 1
            name = stem + ('.RESPONSE.original.json' if not originals else '.POLL_%03d.original.json' % number)
            save_path = directory / name
            return {'complete': False, 'batch': batch, 'kind': row['kind'], 'page': page,
                    'request': request, 'request_source': fp(request_path), 'save_path': str(save_path),
                    'request_arguments_path': str(save_path) + '.REQUEST_ARGUMENTS.json',
                    'tool_result_path': str(save_path) + '.TOOL_RESULT.json',
                    'prior_nonJSON_errors': [fp(p) for p in unknown],
                    'new_readonly_attempt': not official, 'scientific_calls': 0}
        content, cursor = page_data(request, official[-1][1])
        pieces.append(content)
        need(sum(map(len, pieces)) <= CAP, 'whole artifact cap')
        if cursor is None:
            raw = b''.join(pieces)
            need(pin(raw)['sha256'] == request['artifact']['sha256'], 'whole official artifact SHA')
            complete = write(directory / 'COMPLETE_ARTIFACT.original.json', raw)
            report = {'artifact': request['artifact'], **pin(raw), 'pages': page + 1,
                      'real_final_cursor_null': True, 'opaque_content_joined_in_python': True,
                      'new_scientific_calls': 0, 'old_transport_remote_execution_status': 'UNKNOWN'}
            write(directory / 'COMPLETE_READBACK.json', jb(report))
            return {'complete': True, 'batch': batch, 'kind': kind, 'report': report, 'complete_file': complete}
        need(cursor not in cursors, 'no repeated cursor')
        cursors.add(cursor)
        request = {'artifact': request['artifact'], 'catalog_sha256': CATALOG, 'max_bytes': 65536, 'cursor': cursor}
    raise ValueError('original fixed 64-page bound')


def persist_path(path):
    path = Path(path)
    rows = parse(read(ROOT / 'RECOVERY_PLAN.json'))['entries']
    need(path.is_absolute() and '..' not in path.parts and any(path.is_relative_to(Path(r['new_output_directory']))
         for r in rows), 'write only a declared new recovery directory')
    for parent in path.parents:
        need(not parent.is_symlink(), 'no symlink in recovery path')
    return path


def normalize(batch, kind, output):
    """Return legal frozen-R6 page pins plus a complete read-attempt history pin."""
    row = row_for(batch, kind)
    directory = Path(row['new_output_directory'])
    seed_raw = read(directory / 'SEED_INDEX.json')
    seed_index = parse(seed_raw)
    need(jb(seed_index['plan_entry']) == jb(row), 'same fixed seed inventory')
    source_copies = {item['copy']['path']: item for item in seed_index['exact_original_copies']}
    for item in source_copies.values():
        need(read(item['copy']['path'], item['copy']) == read(item['source']['path'], item['source']),
             'seed originals unchanged and exact')
    requests = sorted(directory.glob('PAGE_*.REQUEST.json'))
    need(0 < len(requests) <= 64, 'bounded complete page sequence')
    pages, entries, seen, groups = [], [], set(), []

    def retained(path, role):
        path = Path(path)
        identity = fp(path)
        if str(path) not in seen:
            seen.add(str(path))
            entries.append({'file': identity, 'role': role, 'encoding': 'base64',
                            'original_bytes_base64': base64.b64encode(read(path)).decode('ascii')})
        return identity

    retained(directory / 'SEED_INDEX.json', 'exact original copy provenance')
    retained(directory / 'ROOT_INITIAL_REF_SOURCE.json', 'actual original artifact reference source')
    retained(directory / 'SOURCE_EVALUATE_COMPLETED.original.json', 'actual original evaluation artifact field')
    for index, request_path in enumerate(requests):
        need(request_path.name == 'PAGE_%03d.REQUEST.json' % index, 'no missing page index')
        request = parse(read(request_path))
        originals = ordered_originals(directory, index)
        official, unknown = official_chain(originals)
        need(official and official[-1][1]['status'] == 'completed', 'all original pages actually complete')
        for path in originals:
            if str(path) in source_copies:
                if path in unknown:
                    retained(path, 'original non-JSON tool error; remote execution UNKNOWN')
                    retained(request_path, 'original exact read arguments for unknown attempt')
                continue
            sidecar = Path(str(path) + '.REQUEST_ARGUMENTS.json')
            sdk_path = Path(str(path) + '.TOOL_RESULT.json')
            new_request = parse(read(sidecar))
            need(jb(new_request) == jb(request), 'artifact/cursor/catalog/max_bytes unchanged for each actual new attempt')
            sdk = parse(read(sdk_path))
            need(type(sdk) is dict and type(sdk.get('content')) is list, 'complete retained MCP tool result')
            texts = [v['text'] for v in sdk['content'] if type(v) is dict and v.get('type') == 'text']
            need(texts and all(type(x) is str for x in texts) and '\n'.join(texts).encode('utf8') == read(path),
                 'raw text exactly projected from retained full tool result')
            if path not in unknown:
                need(sdk.get('isError') is not True, 'official response cannot be an MCP error')
            retained(path, 'actual new read-attempt text response')
            retained(sidecar, 'exact actual new hia_read arguments before dispatch')
            retained(sdk_path, 'complete new MCP tool result')
        groups.append({'page': index, 'request': fp(request_path),
                       'nonJSON_errors': [fp(p) for p in unknown],
                       'remote_execution_status_of_nonJSON_attempts': 'UNKNOWN' if unknown else None,
                       'selected_actual_initial': fp(official[0][0]),
                       'selected_actual_polls': [fp(p) for p, _ in official[1:]],
                       'first_official_response_after_unidentified_error_is_new_read_attempt':
                           bool(unknown and originals.index(unknown[0]) < originals.index(official[0][0])),
                       'accepted_envelope_synthesized': False})
        pages.append({'request': fp(request_path), 'initial': fp(official[0][0]),
                      'polls': [fp(p) for p, _ in official[1:]], 'completed': fp(official[-1][0])})
    history = {'schema': 'q13.complete-read-attempt-history.v1', 'batch': batch,
               'kind': row['kind'], 'old_execution_status_not_rewritten': 'UNKNOWN',
               'scientific_execution': False, 'original_errors_not_reconstructed_as_accepted': True,
               'exact_fixed_request': row['request'], 'page_groups': groups,
               'full_originals': entries, 'all_embedded_originals_full_bytes': True}
    history_pin = write(output / ('batch_%02d.%s.READ_ATTEMPT_HISTORY.json' % (batch, kind)), jb(history))
    item = {'source_kind': 'paged_originals', 'pages': pages,
            'complete': fp(directory / 'COMPLETE_ARTIFACT.original.json')}
    write(output / ('batch_%02d.%s.RECOVERED_ARTIFACT_BINDING.json' % (batch, kind)), jb(item))
    return item, history_pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    state_parser = sub.add_parser('state')
    state_parser.add_argument('batch', type=int)
    state_parser.add_argument('kind', choices=('cost_ledger', 'measurements'))
    put_parser = sub.add_parser('put')
    put_parser.add_argument('path')
    put_parser.add_argument('value')
    join_parser = sub.add_parser('join')
    join_parser.add_argument('path')
    join_parser.add_argument('count', type=int)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(30)
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    if args.command == 'state':
        result = state(args.batch, args.kind)
    elif args.command == 'put':
        result = write(persist_path(args.path), args.value.encode('utf8'))
    else:
        need(0 < args.count <= 128, 'bounded exact UTF-8 chunk count')
        path = persist_path(args.path)
        chunks = [read(Path(str(path) + '.chunks') / ('%04d.txt' % i)) for i in range(args.count)]
        result = write(path, b''.join(chunks))
    print(jb(result).decode(), end='', flush=True)


if __name__ == '__main__':
    main()
