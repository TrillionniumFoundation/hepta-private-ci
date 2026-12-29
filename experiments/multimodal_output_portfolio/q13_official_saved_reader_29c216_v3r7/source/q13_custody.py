"""Saved official paging or pinned complete Git bytes, with explicit scope."""
import hashlib
from pathlib import PurePosixPath
import zlib
from q13_io import parse, pin, require, same, service
from q13_capture_plan import CATALOG, CONTRACT, next_request


def observation_unavailable(value, operation, request_id):
    """A transient observation error is not a terminal proof or execution result."""
    error = value.get('error')
    return (value.get('status') == 'unknown' and type(error) is dict and
            type(request_id) is str and bool(request_id) and
            error.get('code') == 'HIA_OBSERVATION_UNAVAILABLE' and
            error.get('phase') == 'runtime_observation' and
            error.get('retry_action') == 'observe_original' and
            type(value.get('operation')) is dict and
            all(value['operation'].get(k) == operation.get(k) for k in
                ('job_id', 'host', 'request_sha256')) and
            value.get('request_id') == request_id)


def operation_response(audit, item, prefix, need_normal=False):
    require(item.get('custody_kind', 'started_original') == 'started_original',
            'complete original started/synchronous custody required outside workload-only port')
    request = parse(audit.original(item['request'], prefix + '/REQUEST.original.json'))
    initial_raw = audit.original(item['initial'], prefix + '/INITIAL.original.json')
    initial = service(initial_raw)
    polls = item.get('polls', [])
    require(type(polls) is list and len(polls) <= 256, 'bounded complete poll history')
    chain = [initial]
    chain_raw = [initial_raw]
    for i, entry in enumerate(polls):
        raw = audit.original(entry, prefix + '/POLL_%03d.original.json' % i)
        chain_raw.append(raw)
        chain.append(service(raw))
    require(all(obj.get('contract_version') == CONTRACT for obj in chain), 'official envelopes')
    completed = chain[-1]
    started = initial.get('status') in ('accepted', 'unknown')
    op = initial.get('operation') if started else None
    unavailable = []
    repeated_completed = []
    terminal_seen = False
    if started:
        require(type(op) is dict and type(op.get('job_id')) is str and
                type(op.get('host')) is str and type(op.get('request_sha256')) is str,
                'original accepted operation identity')
        if initial.get('status') == 'unknown':
            require(observation_unavailable(initial, op, initial.get('request_id')),
                    'initial unknown must be explicit observe-original transport state')
        for index, obj in enumerate(chain[:-1]):
            if obj.get('status') == 'completed':
                require(chain_raw[index] == chain_raw[-1] and same(obj, completed),
                        'only byte-identical completed suffix may repeat; no terminal history discarded')
                terminal_seen = True
                repeated_completed.append(index)
            else:
                require(not terminal_seen, 'no nonterminal observation after completed')
                if obj.get('status') == 'unknown':
                    require(observation_unavailable(obj, op, initial.get('request_id')),
                            'only same-operation observe-original unavailability is recoverable')
                    unavailable.append({'chain_index': index, 'operation': obj['operation'],
                                        'error': obj['error'], 'status_remains': 'unknown'})
                else:
                    require(obj.get('status') in ('accepted', 'pending'), 'no terminal history discarded')
            if obj.get('operation') is not None:
                for key in ('job_id', 'host', 'request_sha256'):
                    require(obj['operation'].get(key) == op[key], 'same accepted operation')
    else:
        require(initial.get('status') == 'completed' and not polls,
                'synchronous complete response or explicit accepted chain')
    require(completed.get('status') == 'completed' and type(completed.get('result')) is dict,
            'actual terminal completed response')
    require(type(completed.get('request_id')) is str and bool(completed['request_id']),
            'retain actual terminal request identity, distinct from runtime dispatch identity')
    terminal_operation_bound = False
    if started and completed.get('operation') is not None:
        final_op = completed['operation']
        require(type(final_op) is dict and all(final_op.get(k) == op[k] for k in
                ('job_id', 'host', 'request_sha256')), 'terminal operation must match if supplied')
        terminal_operation_bound = True
    # The deployed completed envelope omits operation and uses a backend r- id,
    # while accepted/UNKNOWN uses hia_<dispatch digest>. Never equate these ids.
    if item.get('completed') is not None:
        other_raw = audit.original(item['completed'], prefix + '/COMPLETED.original.json')
        other = service(other_raw)
        require(same(other, completed), 'saved completed and terminal poll exact object')
        if repeated_completed:
            require(other_raw == chain_raw[-1], 'separate completed original matches repeated suffix bytes')
    if repeated_completed:
        chain_pins = [item['initial']] + polls
        audit.save(prefix + '/REPEATED_COMPLETED_ORIGINALS.json', {
            'schema': 'q13.saved-completed-suffix-custody.v1',
            'completed_chain_indices': repeated_completed + [len(chain) - 1],
            'original_pins_in_same_order': [chain_pins[i] for i in repeated_completed + [len(chain) - 1]],
            'complete_raw_original_identity': pin(chain_raw[-1]),
            'all_repeated_raw_bytes_and_parsed_objects_identical': True,
            'all_request_initial_poll_completed_originals_retained': True,
            'no_nonterminal_after_first_completed': True,
            'terminal_request_id': completed['request_id'],
            'terminal_operation_present_and_matched': terminal_operation_bound,
            'proof_evaluation_normal_requirement_unchanged': need_normal,
            'duplicate_count_is_not_execution_count': True,
            'new_dispatch_performed': False})
    if need_normal:
        require(started, 'proof/evaluation original started job required')
        report = normal(audit, item['normal'], op['job_id'], prefix + '/normal')
        require(report['schema'] == 'hia-agent-worker-report-v1' and report['complete'] is True,
                'complete actual official worker report')
        require(report['request_sha256'] == op['request_sha256'] and
                report['catalog_sha256'] == CATALOG and same(report['response'], completed),
                'normal raw stdout binds exact completed response and operation')
    if unavailable:
        audit.observation_unavailability_count += len(unavailable)
        audit.save(prefix + '/OBSERVATION_UNAVAILABLE_HISTORY.json',
                   {'originals_retained_without_status_rewrite': True,
                    'intermediate_observations': unavailable,
                    'intermediate_observations_bind_original_operation': True,
                    'terminal_completed_original_retained': True,
                    'initial_request_id': initial.get('request_id'),
                    'terminal_request_id': completed['request_id'],
                    'terminal_operation_present_and_matched': terminal_operation_bound,
                    'terminal_normal_report_identity_verified': need_normal,
                    'page_terminal_job_identity_not_inferred_from_body_SHA': True,
                    'new_dispatch_performed': False})
    return request, completed

def workload_upload_response(audit, item, prefix):
    """Explicit terminal-only custody is confined to nonexecuting workload upload."""
    kind = item.get('custody_kind', 'started_original')
    if kind == 'started_original':
        return operation_response(audit, item, prefix)
    require(kind == 'terminal_only_original', 'recognized workload-upload custody')
    require('initial' in item and item['initial'] is None and item.get('polls') == []
            and 'normal' not in item, 'lost initial not reconstructed or replaced by a normal')
    require(item.get('request_retention_kind') == 'saved_original_argument',
            'terminal-only upload requires the retained original request')
    declaration = parse(audit.original(item['custody_declaration'],
                                       prefix + '/CUSTODY_DECLARATION.original.json'))
    require(declaration.get('schema') == 'q13.workload-upload-custody.terminal-only.v1' and
            declaration.get('stage') == 'WORKLOAD_ARTIFACT' and
            declaration.get('custody_kind') == 'terminal_only_original' and
            declaration.get('initial_lost') is True and
            declaration.get('initial_reconstructed') is False and
            declaration.get('scientific_execution') is False and
            same(declaration.get('request'), item['request']) and
            same(declaration.get('completed'), item['completed']),
            'explicit original request/terminal-only workload declaration')
    request = parse(audit.original(item['request'], prefix + '/REQUEST.original.json'))
    completed = service(audit.original(item['completed'], prefix + '/COMPLETED.original.json'))
    require(request.get('catalog_sha256') == CATALOG and
            completed.get('contract_version') == CONTRACT and
            completed.get('status') == 'completed' and
            type(completed.get('result')) is dict and
            type(completed.get('request_id')) is str and bool(completed['request_id']),
            'actual completed workload-upload envelope')
    audit.save(prefix + '/CUSTODY_SCOPE.json', {
        'stage': 'WORKLOAD_ARTIFACT', 'custody_kind': kind,
        'initial_lost': True, 'initial_reconstructed': False,
        'initial_operation_or_historical_poll_chain_reaudited': False,
        'terminal_request_id': completed['request_id'],
        'terminal_operation_present': completed.get('operation') is not None,
        'terminal_operation_identity_inferred': False,
        'required_stage_chain_checks': ['exact source bytes', 'whole SHA',
                                       'byte_length', 'context uses the same actual artifact ref'],
        'scientific_execution': False, 'new_dispatch_performed': False})
    return request, completed


def normal(audit, item, job, prefix):
    status = service(audit.original(item['status'], prefix + '/STATUS.original.json'))
    require(status.get('job_id') == job and status.get('state') == 'succeeded' and
            type(status.get('exit_code')) is int and status['exit_code'] == 0, 'actual normal exit zero')
    for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        require(status.get(key) is True, 'normal ' + key)
    for key in ('timed_out', 'cancelled', 'automatic_retry'):
        require(status.get(key) is False, 'normal ' + key)
    pages = item['pages']; require(type(pages) is list and 0 < len(pages) <= 256, 'normal pages')
    streams = {name: bytearray() for name in ('stdout', 'stderr')}
    totals = {}; ended = {}
    for i, page in enumerate(pages):
        obj = service(audit.original(page, prefix + '/PAGE_%03d.original.json' % i))
        require(obj.get('job_id') == job, 'normal page job')
        for name, buf in streams.items():
            row = obj[name]
            require(all(type(row.get(k)) is int and row[k] >= 0 for k in
                        ('offset', 'next_offset', 'size')), 'exact normal offsets')
            block = bytes.fromhex(row['bytes_hex'])
            require(block.hex() == row['bytes_hex'] and row['offset'] == len(buf) and
                    row['next_offset'] == len(buf) + len(block) <= row['size'], 'contiguous original bytes')
            require(type(row['eof']) is bool and row['eof'] == (row['next_offset'] == row['size']),
                    'normal EOF and size')
            require(row['text'].encode('utf8') == block, 'two representations of same normal bytes')
            if name in totals: require(totals[name] == row['size'], 'stable terminal size')
            if ended.get(name): require(not block and row['eof'], 'nothing after EOF')
            totals[name] = row['size']; ended[name] = row['eof']; buf.extend(block)
            require(len(buf) <= 4 << 20, 'bounded normal stream')
    for name, buf in streams.items():
        require(ended.get(name) and len(buf) == totals[name], 'complete normal stream')
        counts = status['log_bytes'][name]
        require(type(counts['seen']) is int and type(counts['stored']) is int and
                counts['seen'] == counts['stored'] == len(buf), 'full seen/stored bytes')
        require(status['log_truncated'][name] is False and status['log_synced'][name] is True and
                status['log_errors'][name] is None, 'durable untruncated normal')
        audit.save(prefix + '/' + name + '.original.bin', bytes(buf))
    require(not streams['stderr'], 'zero original stderr')
    return parse(bytes(streams['stdout']))


def complete_git_artifact(audit, item, expected_ref, prefix):
    require(item.get('historical_page_custody_reaudited') is False,
            'complete-body mode does not claim lost page history recovery')
    declaration = parse(audit.original(item['transport_declaration'],
                                       prefix + '/TRANSPORT_DECLARATION.original.json'))
    require(declaration.get('source_kind') == 'git_complete_original' and
            same(declaration.get('complete'), item['complete']) and
            same(declaration.get('git_original'), item['git_original']) and
            declaration.get('historical_page_custody_reaudited') is False,
            'explicit root-selected complete-body declaration')
    git = item['git_original']
    require(type(git) is dict and set(git) == {'file', 'blob_sha1', 'commit',
            'repository_full_name', 'repository_path', 'encoding'}, 'complete Git provenance shape')
    for name in ('blob_sha1', 'commit'):
        require(type(git[name]) is str and len(git[name]) == 40 and
                all(c in '0123456789abcdef' for c in git[name]), 'exact Git identity')
    require(git['repository_full_name'] == 'TrillionniumFoundation/hepta-private-ci',
            'declared project provenance')
    name = git['repository_path']
    require(type(name) is str, 'declared Git member path text')
    path = PurePosixPath(name)
    require(not path.is_absolute() and str(path) == name and '\x00' not in name and
            '\\' not in name and all(x not in ('', '.', '..') for x in name.split('/')),
            'safe declared Git member path')
    original = audit.original(git['file'], prefix + '/GIT_BLOB.original.bin')
    blob_sha = hashlib.sha1(b'blob ' + str(len(original)).encode('ascii') + b'\0' + original).hexdigest()
    require(blob_sha == git['blob_sha1'], 'whole Git blob content identity')
    if git['encoding'] == 'identity':
        raw = original
    elif git['encoding'] == 'gzip':
        decoder = zlib.decompressobj(31)
        raw = decoder.decompress(original, (8 << 20) + 1)
        require(len(raw) <= 8 << 20 and decoder.eof and not decoder.unused_data and
                not decoder.unconsumed_tail, 'one bounded complete gzip member, CRC and EOF')
        tail = decoder.flush()
        require(not tail, 'no deferred gzip bytes beyond verified complete output')
    else:
        raise ValueError('identity or exact lossless gzip Git representation required')
    complete = audit.original(item['complete'], prefix + '/COMPLETE.original.json')
    require(raw == complete and 0 < len(raw) <= 8 << 20 and
            pin(raw)['sha256'] == expected_ref['sha256'], 'complete bytes match actual official artifact ref')
    obj = parse(raw)
    audit.save(prefix + '/JOINED.original.json', raw)
    audit.artifact_paths[expected_ref['sha256']] = prefix + '/JOINED.original.json'
    audit.save(prefix + '/TRANSPORT_SCOPE.json',
               {'source_kind': 'git_complete_original', 'whole_official_SHA_verified': True,
                'whole_original_bytes_retained': True, 'git_blob_content_identity_verified': True,
                'git_path_commit_binding_supplied_by_root': True,
                'Git_network_query_performed': False, 'historical_page_custody_reaudited': False,
                'lost_wire_reconstructed': False, 'expected_values_used_as_actual': False})
    audit.check(prefix + ':complete-Git-bytes-official-sha', True)
    return raw, obj


def artifact(audit, item, expected_ref, prefix):
    kind = item.get('source_kind', 'paged_originals')
    if kind == 'git_complete_original':
        return complete_git_artifact(audit, item, expected_ref, prefix)
    require(kind == 'paged_originals', 'explicit recognized artifact custody mode')
    pages = item['pages']
    require(type(pages) is list and 0 < len(pages) <= 128, 'all bounded page records')
    expected_request = next_request(expected_ref); pieces = []; cursors = set(); total = 0
    for i, page in enumerate(pages):
        require(expected_request is not None, 'no invented pages after real EOF')
        request, returned = operation_response(audit, page, prefix + '/page_%03d' % i)
        require(same(request, expected_request), 'exact original artifact/catalog/opaque cursor request')
        result = returned['result']
        # next_request checks actual artifact, encoding, byte cap and explicit EOF.
        following = next_request(expected_ref, returned)
        raw = result['content'].encode('utf8'); pieces.append(raw); total += len(raw)
        require(total <= 8 << 20, 'whole official artifact cap')
        if following is not None:
            cursor = following['cursor']; require(cursor not in cursors, 'no repeated opaque cursor')
            cursors.add(cursor)
        expected_request = following
    require(expected_request is None, 'real last page next_cursor is null')
    raw = b''.join(pieces)
    require(pin(raw)['sha256'] == expected_ref['sha256'], 'complete official artifact whole SHA')
    if item.get('complete') is not None:
        original = audit.original(item['complete'], prefix + '/COMPLETE.original.json')
        require(original == raw, 'opaque concatenation matches separately retained whole original')
    audit.save(prefix + '/JOINED.original.json', raw)
    audit.artifact_paths[expected_ref['sha256']] = prefix + '/JOINED.original.json'
    audit.save(prefix + '/TRANSPORT_SCOPE.json',
               {'source_kind': 'paged_originals', 'historical_page_custody_reaudited': True,
                'whole_official_SHA_verified': True, 'lost_wire_reconstructed': False,
                'page_terminal_job_identity_rechecked_by_normal': False,
                'scope': 'Saved request, initial, polls, final body, cursor, EOF and whole SHA; '
                         'no invented terminal operation or equality of dispatch and backend request IDs.'})
    audit.check(prefix + ':pages-and-whole-sha', True)
    return raw, parse(raw)
