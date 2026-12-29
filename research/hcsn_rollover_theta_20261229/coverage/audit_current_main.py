"""Verify and scan eligible fixed-tree text, with resumable metadata only.

Local reads use bounded communicate-style batches; remote reads stream from the
fixed commit and verify the Git blob identity before any content classification.
No source bytes, checkout, or fetched Git objects are written to disk.
"""
import argparse
import collections
import concurrent.futures
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent / 'hepta-private-ci'
COMMIT = '26b5b860643ba82f8ce475b364257d4a92e355b2'
CA_BUNDLE = '/opt/codex/browser-runtime/acs-proxy-ca-bundle.pem'
MAX_BYTES = 2_000_000
EXTENSIONS = {'.py', '.rs', '.md', '.toml', '.json', '.ts', '.tsx', '.js', '.jsx',
              '.yaml', '.yml', '.sh', '.c', '.cpp', '.h', '.tex', '.bib', '.hia',
              '.hepta', '.txt', '.bzl'}
PATTERNS = {
    'hcsn': re.compile(r'HCSN|Hepta Continuous Spiking|He[-– ]Xiong|rollover|free.boundary', re.I),
    'parameter_field': re.compile(r'parameter.field|\bFBSDE\b|\bPFT\b', re.I),
    'weight_editing': re.compile(r'weight.space|weight.edit|\bWSP\b|AtomicEditor|preserved.edit', re.I),
    'cell_system': re.compile(r'hepta.cell|hepta-cell|SharedEncoderOwner|CellHead|StemCell', re.I),
    'hia': re.compile(r'\bHIA\b|hia-agent|hia_slot_status'),
}
PROFILE = hashlib.sha256(json.dumps({
    'maximum_bytes': MAX_BYTES, 'extensions': sorted(EXTENSIONS),
    'patterns': {name: [p.pattern, p.flags] for name, p in PATTERNS.items()},
    'text_encoding': 'strict UTF-8 without NUL',
}, sort_keys=True).encode()).hexdigest()
CACHE_PATH = ROOT / 'CURRENT_SCAN_CACHE.jsonl'


def identify(data, expected):
    size = len(data)
    identity = hashlib.sha1(b'blob ' + str(size).encode() + b'\0' + data).hexdigest()
    if size != expected['size'] or identity != expected['sha']:
        raise ValueError('Git blob identity or declared length mismatch')
    result = {'git_blob': identity, 'bytes': size,
              'sha256': hashlib.sha256(data).hexdigest(), 'verified': True}
    try:
        text = data.decode('utf-8')
        if '\x00' in text:
            raise UnicodeError('NUL byte in nominal text')
    except UnicodeError as exc:
        return dict(result, status='nontext', error=type(exc).__name__, detail=str(exc)[:200])
    return dict(result, status='ok', lines=len(text.splitlines()),
                topics=[name for name, pattern in PATTERNS.items() if pattern.search(text)])


def remote_read(expected, context, timeout, retries):
    path = urllib.parse.quote(expected['path'], safe='/')
    url = ('https://raw.githubusercontent.com/TrillionniumFoundation/'
           'hepta-private-ci/' + COMMIT + '/' + path)
    errors = []
    for attempt in range(1, retries + 1):
        try:
            request = urllib.request.Request(url, headers={
                'User-Agent': 'Hepta-fixed-tree-census/2', 'Accept-Encoding': 'identity'})
            data = bytearray()
            with urllib.request.urlopen(request, context=context, timeout=timeout) as response:
                status = response.status
                if status != 200:
                    raise ValueError('unexpected HTTP status ' + str(status))
                while True:
                    block = response.read(65536)
                    if not block:
                        break
                    data.extend(block)
                    if len(data) > expected['size'] or len(data) > MAX_BYTES:
                        raise ValueError('remote body exceeds fixed-tree size')
            result = identify(data, expected)
            return dict(result, source='raw_https', representative_path=expected['path'],
                        attempts=attempt, attempt_errors=errors)
        except Exception as exc:
            errors.append({'attempt': attempt, 'error': type(exc).__name__,
                           'detail': str(exc)[:400]})
            if attempt < retries:
                time.sleep(min(2 ** (attempt - 1), 8))
    return {'git_blob': expected['sha'], 'status': 'error', 'verified': False,
            'source': 'raw_https', 'representative_path': expected['path'],
            'attempts': retries, 'attempt_errors': errors}


def write_json_gzip(destination, value):
    temporary = destination.with_name(destination.name + '.tmp')
    with temporary.open('wb') as raw:
        with gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding='utf-8') as stream:
                json.dump(value, stream, ensure_ascii=False, indent=2)
                stream.write('\n')
    os.replace(temporary, destination)


def run(workers=16, batch_size=500, timeout=60, retries=3, maximum_remote_objects=0):
    started = time.monotonic()
    source_path = ROOT / 'remote_tree_sizes.json.gz'
    metadata_path = ROOT / 'blob_metadata.txt.gz'
    with gzip.open(source_path, 'rt') as stream:
        source = json.load(stream)
    if source.get('truncated') is not False:
        raise ValueError('complete fixed tree is required')
    rows = source['tree']
    files = [r for r in rows if r['type'] != 'tree']
    eligible = [r for r in files if r['type'] == 'blob'
                and Path(r['path']).suffix.lower() in EXTENSIONS
                and r['size'] <= MAX_BYTES]
    by_sha = {}
    for row in eligible:
        by_sha.setdefault(row['sha'], row)
    known = {}
    with gzip.open(metadata_path, 'rt') as stream:
        for line in stream:
            words = line.split()
            if len(words) == 3 and words[1] == 'blob':
                known[words[0]] = int(words[2])
    cache, errors = {}, []
    resumed_records = 0
    cache_inputs = [path for path in (CACHE_PATH.with_suffix('.jsonl.gz'), CACHE_PATH)
                    if path.exists()]
    for cache_input in cache_inputs:
        opener = gzip.open if cache_input.suffix == '.gz' else open
        with opener(cache_input, 'rt') as stream:
            for number, line in enumerate(stream, 1):
                try:
                    row = json.loads(line)
                    if row.get('commit') != COMMIT or row.get('profile') != PROFILE:
                        continue
                    sha = row['git_blob']
                    if sha not in by_sha:
                        continue
                    if row.get('status') in ('ok', 'nontext') and row.get('verified'):
                        if row.get('bytes') != by_sha[sha]['size']:
                            raise ValueError('cached length does not match fixed tree')
                        cache[sha] = row
                        resumed_records += 1
                    if row.get('status') == 'error' or row.get('attempt_errors'):
                        errors.append(dict(row, cache_line=number, cache_file=cache_input.name))
                except Exception as exc:
                    errors.append({'source': 'cache', 'line': number, 'file': cache_input.name,
                                   'error': type(exc).__name__, 'detail': str(exc)[:300]})
    local_ids = [sha for sha, row in by_sha.items()
                 if sha not in cache and known.get(sha) == row['size']]
    local_attempted = local_read = 0
    env = os.environ.copy()
    env['GIT_NO_LAZY_FETCH'] = '1'
    env['GIT_TERMINAL_PROMPT'] = '0'
    with CACHE_PATH.open('a', buffering=1) as journal:
        def record(value):
            value = dict(value, commit=COMMIT, profile=PROFILE)
            journal.write(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n')
            if value.get('status') in ('ok', 'nontext') and value.get('verified'):
                cache[value['git_blob']] = value
            if value.get('status') == 'error' or value.get('attempt_errors'):
                errors.append(value)

        for offset in range(0, len(local_ids), batch_size):
            batch = local_ids[offset:offset + batch_size]
            local_attempted += len(batch)
            failure = None
            try:
                process = subprocess.run(
                    ['git', '-C', str(REPO), 'cat-file', '--batch'],
                    input=('\n'.join(batch) + '\n').encode(), capture_output=True,
                    timeout=timeout, env=env, check=False)
                output = process.stdout
                if process.returncode != 0:
                    failure = {'error': 'GitBatchExit', 'returncode': process.returncode,
                               'detail': process.stderr.decode(errors='replace')[-800:]}
            except subprocess.TimeoutExpired as exc:
                output = exc.stdout or b''
                failure = {'error': 'GitBatchTimeout', 'detail': 'batch exceeded timeout'}
            except Exception as exc:
                output = b''
                failure = {'error': type(exc).__name__, 'detail': str(exc)[:400]}
            stream = io.BytesIO(output)
            for wanted in batch:
                try:
                    header = stream.readline().decode('ascii').strip().split()
                    if header == [wanted, 'missing']:
                        raise ValueError('metadata-known Git object is missing')
                    if len(header) != 3 or header[0] != wanted or header[1] != 'blob':
                        raise ValueError('invalid or incomplete Git batch header')
                    size = int(header[2])
                    if size != by_sha[wanted]['size']:
                        raise ValueError('Git header size differs from fixed tree')
                    data = stream.read(size)
                    if len(data) != size or stream.read(1) != b'\n':
                        raise ValueError('incomplete Git batch body')
                    record(dict(identify(data, by_sha[wanted]), source='git_batch'))
                    local_read += 1
                except Exception as exc:
                    record({'git_blob': wanted, 'status': 'error', 'verified': False,
                            'source': 'git_batch', 'error': type(exc).__name__,
                            'detail': str(exc)[:400], 'batch_failure': failure})
            if failure:
                errors.append(dict(failure, source='git_batch_process', batch_offset=offset))
            journal.flush()
            print(json.dumps({'phase': 'local', 'processed': min(offset + batch_size, len(local_ids)),
                              'total': len(local_ids), 'verified_unique': len(cache)}), flush=True)
        pending = [row for sha, row in by_sha.items() if sha not in cache]
        remaining = pending[:maximum_remote_objects] if maximum_remote_objects else pending
        print(json.dumps({'phase': 'remote_start', 'unique_objects': len(remaining),
                          'expected_bytes': sum(row['size'] for row in remaining),
                          'workers': workers, 'tls_verification': True}), flush=True)
        context = ssl.create_default_context(cafile=CA_BUNDLE)
        completed = 0
        last_progress = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            future_rows = {pool.submit(remote_read, row, context, timeout, retries): row
                           for row in remaining}
            for future in concurrent.futures.as_completed(future_rows):
                expected = future_rows[future]
                try:
                    value = future.result()
                except Exception as exc:
                    value = {'git_blob': expected['sha'], 'status': 'error', 'verified': False,
                             'source': 'remote_worker', 'error': type(exc).__name__,
                             'detail': str(exc)[:400]}
                record(value)
                completed += 1
                now = time.monotonic()
                if completed % 500 == 0 or now - last_progress >= 30 or completed == len(remaining):
                    journal.flush()
                    print(json.dumps({'phase': 'remote', 'processed': completed,
                                      'total': len(remaining), 'verified_unique': len(cache),
                                      'elapsed_seconds': round(now - started, 3)}), flush=True)
                    last_progress = now
    read_files = [{'path': row['path'], 'git_blob': row['sha'],
                   **{key: cache[row['sha']][key] for key in ('bytes', 'sha256', 'lines', 'topics')}}
                  for row in eligible if row['sha'] in cache and cache[row['sha']]['status'] == 'ok']
    indexed = [row for row in read_files if row['topics']]
    nontext = [dict(cache[sha], representative_path=by_sha[sha]['path'])
               for sha in by_sha if sha in cache and cache[sha]['status'] == 'nontext']
    unresolved = [{'git_blob': sha, 'representative_path': row['path'], 'bytes': row['size']}
                  for sha, row in by_sha.items() if sha not in cache]
    suffix_excluded = [row for row in files if row['type'] == 'blob'
                       and Path(row['path']).suffix.lower() not in EXTENSIONS]
    oversize = [row for row in files if row['type'] == 'blob'
                and Path(row['path']).suffix.lower() in EXTENSIONS and row['size'] > MAX_BYTES]
    report = {
        'schema': 'hepta.hcsn.repository-census.20261229.v2', 'commit': COMMIT,
        'tree': source['sha'], 'recursive_tree_truncated': False,
        'tracked_entries': len(files), 'git_trees': len(rows) - len(files),
        'eligible_extensions': sorted(EXTENSIONS), 'maximum_eligible_bytes': MAX_BYTES,
        'eligible_paths': len(eligible), 'unique_eligible_blobs': len(by_sha),
        'verified_eligible_unique_blobs': len(cache),
        'verified_eligible_paths': sum(row['sha'] in cache for row in eligible),
        'text_paths_read': len(read_files),
        'unique_text_blobs_read': sum(row['status'] == 'ok' for row in cache.values()),
        'text_bytes_read_including_duplicate_paths': sum(row['bytes'] for row in read_files),
        'unique_text_bytes_read': sum(row['bytes'] for row in cache.values() if row['status'] == 'ok'),
        'unread_or_nontext_objects': unresolved + nontext,
        'unresolved_object_count': len(unresolved), 'nontext_object_count': len(nontext),
        'all_eligible_objects_verified': not unresolved,
        'all_eligible_objects_are_verified_text': not unresolved and not nontext,
        'attempt_errors_including_recovered': errors,
        'attempt_error_record_count': len(errors),
        'excluded_by_suffix_paths': len(suffix_excluded),
        'excluded_by_suffix_counts': dict(sorted(collections.Counter(
            Path(row['path']).suffix.lower() or '<no suffix>' for row in suffix_excluded).items())),
        'excluded_by_size': oversize,
        'non_blob_file_entries': [row for row in files if row['type'] != 'blob'],
        'topic_indexed_paths': len(indexed),
        'topic_counts': {name: sum(name in row['topics'] for row in read_files) for name in PATTERNS},
        'root_directory_counts': dict(collections.Counter(row['path'].split('/')[0] for row in files)),
        'largest_files': sorted(files, key=lambda row: row.get('size', 0), reverse=True)[:15],
        'execution': {'resumed_verified_records': resumed_records,
                      'resumed_cache_files': [path.name for path in cache_inputs],
                      'known_metadata_unique_blobs': len(known),
                      'local_batch_attempted_objects': local_attempted,
                      'local_batch_verified_objects': local_read,
                      'remote_attempted_unique_objects': len(remaining),
                      'remote_pending_before_stage': len(pending),
                      'maximum_remote_objects_this_stage': maximum_remote_objects,
                      'verified_source_counts_cumulative': dict(collections.Counter(
                          row['source'] for row in cache.values())),
                      'remote_workers': workers, 'local_batch_size': batch_size,
                      'request_and_batch_timeout_seconds': timeout,
                      'remote_maximum_attempts': retries, 'tls_ca_bundle': CA_BUNDLE,
                      'tls_verification_enabled': True, 'source_contents_persisted': False,
                      'git_lazy_fetch_disabled': True},
        'prior_process_interruptions': [json.loads(path.read_text()) for path in sorted(
            ROOT.glob('CURRENT_SCAN_INTERRUPTION_*.json'))],
        'scan_profile_sha256': PROFILE,
        'input_sha256': {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in (source_path, metadata_path, Path(__file__))},
        'elapsed_seconds': time.monotonic() - started,
        'scope': ('Complete fixed-tree census and eligible UTF-8 text-byte scan within the declared '
                  'suffix/size profile. Git blob identity is checked. Keyword matches are an index, '
                  'not a line-by-line semantic review, a correctness proof, or proof that all blockers '
                  'are closed. Noneligible paths remain inventoried, not content-scanned.'),
    }
    write_json_gzip(ROOT / 'CURRENT_SOURCE_INDEX.json.gz', indexed)
    write_json_gzip(ROOT / 'CURRENT_TEXT_MANIFEST.json.gz', read_files)
    report['artifact_sha256'] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                                for name in ('CURRENT_SOURCE_INDEX.json.gz', 'CURRENT_TEXT_MANIFEST.json.gz')}
    temporary = ROOT / 'CURRENT_CENSUS.json.tmp'
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    os.replace(temporary, ROOT / 'CURRENT_CENSUS.json')
    stage = {'commit': COMMIT, 'script_sha256': report['input_sha256'][Path(__file__).name],
             'elapsed_seconds': report['elapsed_seconds'],
             'resumed_verified_records': resumed_records,
             'local_batch_verified_objects': local_read,
             'remote_attempted_unique_objects': len(remaining),
             'verified_eligible_unique_blobs': len(cache),
             'unresolved_object_count': len(unresolved),
             'attempt_error_record_count': len(errors)}
    with (ROOT / 'CURRENT_SCAN_STAGES.jsonl').open('a') as stream:
        stream.write(json.dumps(stage, separators=(',', ':')) + '\n')
    print(json.dumps({key: report[key] for key in (
        'tracked_entries', 'eligible_paths', 'unique_eligible_blobs', 'text_paths_read',
        'topic_indexed_paths', 'unresolved_object_count', 'nontext_object_count',
        'attempt_error_record_count', 'elapsed_seconds')}, indent=2), flush=True)
    return 0 if not unresolved else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--workers', type=int, default=16)
    parser.add_argument('--batch-size', type=int, default=500)
    parser.add_argument('--timeout', type=float, default=60)
    parser.add_argument('--retries', type=int, default=3)
    parser.add_argument('--maximum-remote-objects', type=int, default=0)
    args = parser.parse_args()
    if not 1 <= args.workers <= 16 or not 1 <= args.batch_size <= 500 or args.timeout <= 0 or args.retries < 1 or args.maximum_remote_objects < 0:
        parser.error('invalid concurrency, batch, timeout, or retry bound')
    raise SystemExit(run(args.workers, args.batch_size, args.timeout, args.retries,
                         args.maximum_remote_objects))
