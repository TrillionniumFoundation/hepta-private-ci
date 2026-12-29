"""Accepted local owner, complete original normals and explicit root review.

The original archives are admitted by their independently saved reader/root
records. This module does not claim to read those large old archives again.
"""
from pathlib import Path
from hashlib import sha256
import json
import struct
import iw_contract as R


def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def identity(binding):
    return sha256(canonical({k: v for k, v in binding.items() if k != 'root_review'})).hexdigest()


def unwrap(value):
    if type(value) is not dict: raise TypeError('Complete original normal JSON object')
    if 'response' in value: return unwrap(value['response'])
    if type(value.get('structuredContent')) is dict: return value['structuredContent']
    if 'content' in value:
        if value.get('isError') is True: raise ValueError('Tool failure is not a successful normal')
        texts = [x['text'] for x in value['content'] if x.get('type') == 'text']
        if len(texts) != 1: raise ValueError('One complete JSON text result')
        from eg_sources import parse
        return parse(texts[0])
    return value


def normal(request, start, status, logs, receipt, *, kind='producer'):
    s, t, l = map(unwrap, (start, status, logs))
    job = s['job']
    if (s.get('audit_recorded') is not True or s.get('launch', {}).get('ok') is not True
            or job['id'] != t['job_id'] or job['id'] != l['job_id']
            or any(job.get(k) != request[k] for k in ('host', 'cwd', 'executable', 'args', 'idempotency_key'))
            or t.get('state') != 'succeeded' or t.get('exit_code') != 0
            or any(t.get(k) is not True for k in ('output_complete', 'output_durable', 'audit_recorded',
                                                  'terminal_publication_confirmed'))
            or t.get('timed_out') is not False or t.get('cancelled') is not False
            or l.get('audit_recorded') is not True):
        raise ValueError('Original actual launched, terminal-success, full durable normal')
    for k in ('stdout', 'stderr'):
        row = l[k]; raw = bytes.fromhex(row['bytes_hex'])
        if (row['offset'] != 0 or row['eof'] is not True
                or row['next_offset'] != len(raw) or row['size'] != len(raw)
                or t['log_bytes'][k] != {'seen': len(raw), 'stored': len(raw)}
                or t['log_errors'][k] is not None or t['log_synced'][k] is not True
                or t['log_truncated'][k] is not False):
            raise ValueError('Every original normal byte through exact EOF')
    if bytes.fromhex(l['stderr']['bytes_hex']): raise ValueError('These frozen actual normals have empty stderr')
    from eg_sources import parse
    raw = bytes.fromhex(l['stdout']['bytes_hex'])
    if kind == 'producer':
        if (canonical(parse(raw)) != canonical(receipt)
                or receipt.get('preservation_errors') != []):
            raise ValueError('Complete producer stdout is its original receipt')
    elif kind == 'reader':
        first, rest = raw.split(b'\n', 1)
        placement, summary = parse(first), parse(rest)
        if (set(placement) != {'schema', 'cpu', 'pid', 'available_count'}
                or placement['schema'] != 'ndu.reader.preexec-placement.v1'
                or placement['cpu'] != 14 or placement['available_count'] != 48
                or type(placement['pid']) is not int or placement['pid'] <= 0
                or set(summary) != {'archive', 'new_scientific_calls', 'passed', 'receipt_path'}
                or summary['passed'] is not True or summary['new_scientific_calls'] != 0
                or summary['archive'] != {k: receipt['archive'][k] for k in
                                          ('bytes', 'member_count', 'path', 'sha256')}
                or summary['receipt_path'] != str(Path(receipt['archive']['path']).parent / 'terminal/RECEIPT.json')
                or receipt.get('closing_errors') != []):
            raise ValueError('Exact two-object actual reader stdout and original receipt')
    else: raise ValueError('Only the two fixed historical normal kinds')
    if receipt.get('passed') is not True or receipt.get('error') is not None:
        raise ValueError('Actual successful receipt')
    return {'job_id': job['id'], 'request_fields': request, 'receipt': receipt,
            'request_fields_source': 'separate original request' if kind == 'producer' else 'actual START.job'}


def admit(root, binding, source_sha, output, *, retain):
    from eg_sources import descriptor, parse, read, pin
    import gc_contract as C
    fields = {'schema', 'profile', 'key', 'source_manifest_sha256', 'output_root',
        'resources', 'provider_root', 'replay_provider_root', 'root_review',
        'baseline', 'preparation', 'accepted_W', 'accepted_tickets', 'numeric_inputs'}
    if (type(binding) is not dict or set(binding) != fields
            or binding['schema'] != 'ndu.iterative-shared-W.binding.v1'
            or binding['profile'] != R.PROFILE or binding['key'] != R.KEY
            or binding['source_manifest_sha256'] != source_sha
            or binding['output_root'] != str(output) or binding['resources'] != R.resources()):
        raise ValueError('New exact fixed source/input/two-proposal/resource binding')
    raw = descriptor(binding['root_review'], R.META_CAP); review = parse(raw)
    C.keep(retain, 'iw.root_review.original', {'descriptor': binding['root_review'], 'raw': raw})
    records = review.get('actual_origin_records')
    if (review.get('schema') != 'ndu.iterative-shared-W.root-review.v1'
            or review.get('source_manifest_sha256') != source_sha
            or review.get('input_identity') != identity(binding)
            or any(review.get(k) is not True for k in R.REVIEW_FLAGS)
            or review.get('global_first_run_assertion') is not None
            or review.get('new_targets_authorized') is not False
            or review.get('external_model_adoption_authorized') is not False
            or type(records) is not list or not 1 <= len(records) <= 96
            or sum(x['bytes'] for x in records) > 64 << 20):
        raise ValueError('Root must admit actual originals/resources; no automatic flags')
    for item in records:
        C.keep(retain, 'iw.root_review.actual_original', {'descriptor': item, 'raw': descriptor(item, R.META_CAP)})
    folder = Path(root) / 'provenance/accepted_origin'
    originals = {}
    for path in sorted(folder.iterdir()):
        raw = read(path, cap=R.META_CAP)
        originals[path.name] = parse(raw)
        C.keep(retain, 'iw.accepted_origin.original', {'name': path.name, 'raw': raw})
    producer = normal(*(originals[k] for k in ('REQUEST.original.json', 'START.original.json',
        'STATUS.original.json', 'LOGS.original.json', 'RECEIPT.original.json')))
    rs = originals['READER_NDU_ONLY_START.original.json']
    request = {k: unwrap(rs)['job'][k] for k in
               ('host', 'cwd', 'executable', 'args', 'idempotency_key')}
    reader = normal(request, rs, originals['READER_NDU_ONLY_R2_STATUS_10.original.json'],
                    originals['READER_NDU_ONLY_ACTUAL_LOGS.original.json'], originals['READER_RECEIPT.json'], kind='reader')
    result = originals['RESULT.original.json']; saved = originals['READER_RESULT.json']
    if (pin(read(folder / 'RESULT.original.json')) != R.START_RESULT
            or pin(read(folder / 'READER_RESULT.json')) != R.START_READER_RESULT
            or result.get('source_manifest_sha256') != R.PARENT_SOURCE
            or result.get('passed') is not True or result.get('native_terminal_complete') is not True
            or result['selected_W_words'] != R.START_W or result['trial_W_words'] != R.START_W
            or result['decision']['decision'] != 'ACCEPT_IMPLEMENTED_WORD_ENDPOINT'
            or result['decision']['accepted_by_this_profile'] is not True
            or result['decision']['strict_J_progress'] is not True
            or result.get('external_adoption') is not False
            or result.get('installed_model_or_checkpoint_mutated') is not False
            or saved.get('passed_before_archive') is not True
            or saved.get('producer_completed_successfully') is not True
            or saved.get('all_saved_graphs_checked') is not True
            or saved.get('full_originals_and_declared_saved_causal_joins_checked') is not True
            or saved.get('endpoint_decision') != 'ACCEPT_IMPLEMENTED_WORD_ENDPOINT'
            or saved.get('original_result') != R.START_RESULT
            or saved.get('producer_source') != R.PARENT_SOURCE
            or saved.get('external_model_adoption_authorized') is not False):
        raise ValueError('Actual accepted local W with independent saved-only closure')
    old_binding = originals['BINDING.original.json']
    original_preparation = parse(read(Path(root) / 'dependencies/accepted_parent/provenance/V4_PREPARATION_BINDING.original.json'))
    if (binding['baseline'] != old_binding['baseline']
            or binding['provider_root'] != old_binding['provider_root']
            or binding['replay_provider_root'] != old_binding['replay_provider_root']
            or binding['preparation'] != original_preparation
            or binding['numeric_inputs'] != {k: v for k, v in old_binding['stage_input'].items()
                                            if k not in ('project_result', 'trial_W', 'tickets')}
            or binding['accepted_W'] != old_binding['stage_input']['trial_W']
            or binding['accepted_tickets'] != old_binding['stage_input']['tickets']):
        raise ValueError('No silently substituted observations/checkpoint/native/exports/W/tickets')
    raw_W = descriptor(binding['accepted_W'], 2 << 20)
    if pin(raw_W) != R.START_W: raise ValueError('Full accepted W words, not only a digest')
    C.keep(retain, 'iw.accepted_W.original', {'descriptor': binding['accepted_W'], 'raw': raw_W})
    project = originals['PROJECT_RESULT.original.json']; tickets = []
    if (project.get('status') != 'CANDIDATE' or project.get('passed') is not True
            or project['trial_W_file'] != binding['accepted_W']
            or project['ticket_files'] != binding['accepted_tickets']
            or project['source_manifest_sha256'] != R.PARENT_SOURCE):
        raise ValueError('Accepted W and two original cached tickets belong to the actual PROJECT')
    for row, desc in enumerate(binding['accepted_tickets']):
        raw = descriptor(desc, 1 << 20); ticket = parse(raw)
        if ticket['row'] != row or ticket['trial_W_words'] != R.START_W:
            raise ValueError('Both actual accepted cached embeddings')
        C.keep(retain, 'iw.accepted_cached_ticket.original', {'descriptor': desc, 'raw': raw})
        tickets.append(ticket)
    words = tuple(struct.pack('<d', float(x)).hex() for x in result['after_values'])
    if tuple(result['decision']['after_words']) != words:
        raise ValueError('Actual starting endpoint scalar words')
    return {'originals': originals, 'accepted_W': raw_W, 'accepted_tickets': tuple(tickets),
        'starting_values': tuple(result['after_values']), 'starting_value_words': words,
        'producer_normal': producer, 'reader_normal': reader, 'root_review': binding['root_review'],
        'large_prior_archives_read_again_here': False, 'external_adoption': False}
