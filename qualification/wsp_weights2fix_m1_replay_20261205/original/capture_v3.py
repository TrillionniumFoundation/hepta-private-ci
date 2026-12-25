"""Capture pinned public author code and exact CRACK500 archive members; no model import."""
from pathlib import Path, PurePosixPath
from html.parser import HTMLParser
import hashlib
import json
import os
import resource
import shutil
import signal
import struct
import sys
import time
import traceback
import urllib.parse
import urllib.error
import http.client
import urllib.request
import zipfile
import zlib


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


class PublicForm(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            assert self.current is None
            self.current = {'action': attrs.get('action'), 'method': attrs.get('method', 'get'), 'fields': {}}
        elif tag == 'input' and self.current is not None and attrs.get('name'):
            name = attrs['name']
            assert name not in self.current['fields']
            self.current['fields'][name] = attrs.get('value', '')

    def handle_endtag(self, tag):
        if tag == 'form' and self.current is not None:
            self.forms.append(self.current)
            self.current = None


class BudgetExpired(BaseException):
    pass


def main():
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    plan_raw = (root / 'CAPTURE_V3_PLAN.json').read_bytes()
    assert len(sys.argv) == 2 and sha(plan_raw) == sys.argv[1]
    plan = json.loads(plan_raw)
    source_raw = Path(__file__).read_bytes()
    assert sha(source_raw) == plan['source_sha256']
    start = time.monotonic()
    deadline = start + plan['wall_seconds']
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(BudgetExpired('capture wall budget')))
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(BudgetExpired('capture CPU budget')))
    signal.setitimer(signal.ITIMER_REAL, plan['wall_seconds'])
    resource.setrlimit(resource.RLIMIT_CPU, (plan['cpu_seconds'], plan['cpu_seconds'] + 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    out = root / 'capture_v3'
    out.mkdir(mode=0o700, exist_ok=False)
    result = {'status': 'RUNNING', 'plan_sha256': sha(plan_raw), 'new_model_calls': 0,
              'labels_used_for_scoring': 0, 'new_gradients': 0, 'new_draws': 0,
              'http_calls': [], 'members': [], 'sources': [], 'zip_members': [], 'transport_retries': [],
              'full_outer_archive_sha256': None, 'outer_archive_etag': None}
    requests = 0
    network_read = 0

    def save(name, value):
        raw = encode(value)
        with (out / name).open('wb') as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())

    def budget(extra=0):
        assert time.monotonic() < deadline, 'wall budget exhausted'
        used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        assert used + extra <= plan['total_retained_cap_bytes'], 'total retained budget'
        data_used = sum(p.stat().st_size for p in out.rglob('*') if p.is_file())
        assert data_used + extra <= plan['data_source_evidence_cap_bytes'], 'data/source/evidence budget'
        return used

    def request(url, label, headers=None):
        nonlocal requests
        budget()
        requests += 1
        assert requests <= plan['maximum_http_requests']
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', **(headers or {})})
        response = urllib.request.urlopen(req, timeout=min(30., max(.1, deadline - time.monotonic())))
        receipt = {'ordinal': requests, 'label': label, 'status': response.status,
                   'final_host': urllib.parse.urlsplit(response.url).hostname,
                   'headers': {k.lower(): v for k, v in response.headers.items()
                               if k.lower() in ('content-range', 'content-length', 'content-type',
                                                'last-modified', 'etag', 'accept-ranges')},
                   'bytes_read': 0}
        result['http_calls'].append(receipt)
        return response, receipt

    def bounded(response, receipt, cap):
        nonlocal network_read
        raw = response.read(cap + 1)
        receipt['bytes_read'] = len(raw)
        network_read += len(raw)
        assert len(raw) <= cap, 'response exceeded declared bound'
        assert network_read <= plan['maximum_response_bytes']
        receipt['sha256'] = sha(raw)
        return raw

    def check_range(response, lo, hi):
        assert response.status == 206, 'server ignored Range'
        assert response.headers.get('Content-Range') == f'bytes {lo}-{hi}/{plan["archive_total_bytes"]}'
        assert response.headers.get('Last-Modified') == plan['archive_last_modified']
        assert response.headers.get('ETag') is None, 'archive version observation changed'

    def read_range(url, lo, hi, label):
        nonlocal network_read
        assert hi - lo + 1 <= plan['maximum_range_bytes']
        for attempt in range(plan['maximum_attempts_per_range']):
            response = receipt = None
            body = bytearray()
            try:
                response, receipt = request(url, label, {'Range': f'bytes={lo}-{hi}'})
                receipt['transport_attempt'] = attempt + 1
                with response:
                    check_range(response, lo, hi)
                    while len(body) < hi - lo + 1:
                        piece = response.read(min(65536, hi - lo + 1 - len(body)))
                        if not piece:
                            raise http.client.IncompleteRead(bytes(body), hi - lo + 1)
                        body.extend(piece)
                        receipt['bytes_read'] = len(body)
                        network_read += len(piece)
                        assert network_read <= plan['maximum_response_bytes']
                    assert response.read(1) == b''
                receipt['sha256'] = sha(body)
                return bytes(body)
            except (ConnectionResetError, TimeoutError, urllib.error.URLError, http.client.IncompleteRead) as error:
                if isinstance(error, urllib.error.HTTPError):
                    raise
                failure = {'label': label, 'range': [lo, hi], 'attempt': attempt + 1,
                           'error': repr(error), 'bytes_observed': len(body), 'partial_sha256': sha(body),
                           'will_retry_identical_uncommitted_range': attempt + 1 < plan['maximum_attempts_per_range']}
                result['transport_retries'].append(failure)
                if receipt is not None:
                    receipt.update(error=repr(error), partial_sha256=sha(body))
                save('PROGRESS.json', result)
                if attempt + 1 == plan['maximum_attempts_per_range']:
                    raise
        raise AssertionError('unreachable range transport')

    try:
        for prior in plan['prior_input_pins']:
            prior_raw = Path(prior['path']).read_bytes()
            assert len(prior_raw) == prior['bytes'] and sha(prior_raw) == prior['sha256']
        mem = {line.split(':')[0]: int(line.split()[1]) * 1024
               for line in Path('/proc/meminfo').read_text().splitlines()}
        psi_raw = Path('/proc/pressure/memory').read_text()
        full = next(line for line in psi_raw.splitlines() if line.startswith('full '))
        psi_full = float(dict(part.split('=') for part in full.split()[1:])['avg10'])
        admission = {'mem_available_bytes': mem['MemAvailable'], 'disk_free_bytes': shutil.disk_usage(root).free,
                     'memory_psi': psi_raw, 'full_psi_avg10': psi_full}
        result['resource_admission'] = admission
        assert mem['MemAvailable'] >= plan['minimum_available_memory_bytes']
        assert admission['disk_free_bytes'] >= plan['minimum_free_disk_bytes']
        assert psi_full <= plan['maximum_full_psi_avg10']
        save('STARTED.json', {'plan_sha256': sha(plan_raw), 'source_sha256': sha(source_raw),
                             'started_unix_ns': time.time_ns(), 'resource_admission': admission})
        total = plan['archive_total_bytes']
        lo, hi = total - 65536, total - 1
        url = plan['public_download_url']
        response, receipt = request(url, 'public archive suffix or public warning form', {'Range': 'bytes=-65536'})
        with response:
            raw = bounded(response, receipt, 524288)
            if response.status == 206:
                check_range(response, lo, hi)
                suffix = raw
            else:
                assert response.status == 200
                forms = PublicForm()
                forms.feed(raw.decode('utf-8'))
                assert len(forms.forms) == 1
                form = forms.forms[0]
                parts = urllib.parse.urlsplit(form['action'])
                assert parts.scheme == 'https' and parts.hostname == 'drive.usercontent.google.com'
                assert parts.path == '/download' and form['method'].lower() == 'get'
                assert set(form['fields']) <= {'id', 'export', 'confirm', 'uuid'}
                assert form['fields']['id'] == plan['archive_public_id']
                assert form['fields']['export'] == 'download'
                url = form['action'] + '?' + urllib.parse.urlencode(form['fields'])
                result['public_warning_form_followed'] = True
                result['public_warning_form_sha256'] = sha(raw)
                suffix = read_range(url, lo, hi, 'archive suffix after public warning form')
        assert len(suffix) == 65536 and sha(suffix) == plan['observed_archive_suffix_sha256']
        (out / 'archive_suffix.bin').write_bytes(suffix)
        eocd = suffix.rfind(b'PK\x05\x06')
        assert eocd >= 0
        fields = struct.unpack_from('<4s4H2LH', suffix, eocd)
        _, disk, cd_disk, disk_entries, entries, cd_size, cd_offset, comment_size = fields
        assert disk == cd_disk == 0 and disk_entries == entries == 30
        assert cd_offset + cd_size == lo + eocd and eocd + 22 + comment_size == len(suffix)
        central = []
        pos = cd_offset - lo
        for _ in range(entries):
            v = struct.unpack_from('<4s6H3L5H2L', suffix, pos)
            assert v[0] == b'PK\x01\x02'
            n, x, c = v[10:13]
            name = suffix[pos + 46:pos + 46 + n].decode('utf-8')
            central.append({'name': name, 'flags': v[3], 'compression': v[4], 'crc32': v[7],
                            'compressed_bytes': v[8], 'uncompressed_bytes': v[9], 'local_offset': v[16]})
            pos += 46 + n + x + c
        assert pos == cd_offset - lo + cd_size
        save('CENTRAL_DIRECTORY.json', {'entries': central, 'outer_total_bytes': total,
                                       'suffix_sha256': sha(suffix)})
        by_name = {entry['name']: entry for entry in central}
        assert len(by_name) == len(central)
        for expected in plan['selected_members']:
            budget(expected['uncompressed_bytes'] + 65536)
            assert by_name[expected['name']] == expected
            basename = PurePosixPath(expected['name']).name
            if basename in plan['reused_completed_lists']:
                previous = plan['reused_completed_lists'][basename]
                plain = Path(previous['path']).read_bytes()
                assert len(plain) == previous['bytes'] and sha(plain) == previous['sha256']
                assert zlib.crc32(plain) & 0xffffffff == expected['crc32']
                (out / basename).write_bytes(plain)
                result['members'].append({**expected, 'retained_name': basename, 'bytes': len(plain),
                    'sha256': sha(plain), 'compressed_sha256': previous['compressed_sha256'],
                    'transport_reused_from': previous['path']})
                continue
            start_offset = expected['local_offset']
            header = read_range(url, start_offset, start_offset + 4095, 'local header ' + expected['name'])
            values = struct.unpack_from('<4s5H3L2H', header)
            assert values[0] == b'PK\x03\x04'
            n, x = values[-2:]
            assert 30 + n + x <= len(header)
            assert header[30:30 + n].decode('utf-8') == expected['name']
            assert values[2] == expected['flags'] and values[3] == expected['compression'] == 8
            begin = start_offset + 30 + n + x
            end = begin + expected['compressed_bytes'] - 1
            compressed_hash, plain_hash = hashlib.sha256(), hashlib.sha256()
            compressed_size = plain_size = crc = 0
            dest = out / PurePosixPath(expected['name']).name
            decompressor = zlib.decompressobj(-15)
            with dest.open('xb') as handle:
                def write(plain):
                    nonlocal plain_size, crc
                    plain_size += len(plain)
                    assert plain_size <= expected['uncompressed_bytes']
                    plain_hash.update(plain)
                    crc = zlib.crc32(plain, crc)
                    handle.write(plain)
                while compressed_size < expected['compressed_bytes']:
                    chunk_start = begin + compressed_size
                    chunk_end = min(end, chunk_start + plan['maximum_range_bytes'] - 1)
                    chunk = read_range(url, chunk_start, chunk_end,
                                       'compressed member chunk ' + expected['name'])
                    compressed_size += len(chunk)
                    compressed_hash.update(chunk)
                    tail = chunk
                    while tail:
                        write(decompressor.decompress(tail, 1048576))
                        tail = decompressor.unconsumed_tail
                    handle.flush(); os.fsync(handle.fileno())
                    result['current_member'] = {'name': expected['name'], 'compressed_bytes_completed': compressed_size,
                        'decompressed_bytes_written': plain_size, 'partial_compressed_sha256': compressed_hash.hexdigest(),
                        'partial_decompressed_sha256': plain_hash.hexdigest()}
                    save('PROGRESS.json', result)
                write(decompressor.flush())
                assert decompressor.eof and not decompressor.unused_data and not decompressor.unconsumed_tail
                handle.flush(); os.fsync(handle.fileno())
            assert compressed_size == expected['compressed_bytes'] and plain_size == expected['uncompressed_bytes']
            assert crc & 0xffffffff == expected['crc32']
            result['members'].append({**expected, 'retained_name': dest.name, 'bytes': plain_size,
                                      'sha256': plain_hash.hexdigest(), 'compressed_sha256': compressed_hash.hexdigest()})
            save('PROGRESS.json', result)
        author = out / 'author'
        for pin in plan['author_sources']:
            dest = author / pin['path']
            assert not PurePosixPath(pin['path']).is_absolute() and '..' not in PurePosixPath(pin['path']).parts
            response, receipt = request(pin['url'], 'author source ' + pin['path'])
            with response:
                assert response.status == 200
                raw = bounded(response, receipt, pin['bytes'])
            assert len(raw) == pin['bytes']
            git_sha = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
            assert git_sha == pin['git_blob_sha']
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with dest.open('xb') as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            result['sources'].append({**pin, 'sha256': sha(raw)})
        splits = {}
        for split in ('train', 'val', 'test'):
            raw = (out / f'{split}.txt').read_bytes()
            rows = [line.split() for line in raw.decode('utf-8').splitlines() if line.split()]
            assert all(len(row) == 2 for row in rows)
            for row in rows:
                for name in row:
                    assert not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts
            splits[split] = rows
            assert len({row[0] for row in rows}) == len(rows), 'duplicate image in a split list'
            result.setdefault('split_lists', {})[split] = {
                'rows': len(rows), 'raw_bytes': len(raw), 'raw_sha256': sha(raw),
                'ordered_pairs_sha256': sha(encode(rows)), 'first_pair': rows[0], 'last_pair': rows[-1]}
        assert len(splits['test']) == plan['expected_test_pairs']
        assert len(splits['val']) == plan['expected_val_pairs']
        for split in ('val', 'test'):
            with zipfile.ZipFile(out / f'{split}crop.zip') as archive:
                infos = archive.infolist()
                names = {item.filename for item in infos}
                assert len(names) == len(infos), 'duplicate nested ZIP member'
                for item in infos:
                    assert not PurePosixPath(item.filename).is_absolute() and '..' not in PurePosixPath(item.filename).parts
                    if item.is_dir():
                        continue
                    assert item.file_size <= plan['maximum_individual_image_file_bytes']
                    digest = hashlib.sha256()
                    crc = length = 0
                    with archive.open(item) as handle:
                        while True:
                            assert time.monotonic() < deadline
                            chunk = handle.read(65536)
                            if not chunk:
                                break
                            length += len(chunk)
                            digest.update(chunk)
                            crc = zlib.crc32(chunk, crc)
                    assert length == item.file_size and crc & 0xffffffff == item.CRC
                    result['zip_members'].append({'split': split, 'name': item.filename,
                        'compressed_bytes': item.compress_size, 'bytes': length, 'crc32': item.CRC,
                        'sha256': digest.hexdigest()})
                for pair in splits[split]:
                    assert all(name in names for name in pair), 'split list does not map exactly into nested ZIP'
                result['split_lists'][split]['all_pairs_have_exact_zip_member_names'] = True
        assert (root / 'CAPTURE_V3_PLAN.json').read_bytes() == plan_raw
        assert Path(__file__).read_bytes() == source_raw
        for prior in plan['prior_input_pins']:
            assert sha(Path(prior['path']).read_bytes()) == prior['sha256']
        for item in result['members']:
            assert sha((out / item['retained_name']).read_bytes()) == item['sha256']
        for item in result['sources']:
            assert sha((author / item['path']).read_bytes()) == item['sha256']
        result.update(status='PASS_PUBLIC_DATA_AND_AUTHOR_BYTES_CAPTURED', inputs_unchanged=True)
    except BaseException as error:
        result.update(status='FAIL', error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        result.update(wall_seconds=time.monotonic() - start, http_requests=requests,
                      total_network_response_bytes=network_read,
                      retained_bytes_before_final=sum(p.stat().st_size for p in root.rglob('*') if p.is_file()))
        save('RESULT.json', result)
        final_used = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        assert final_used <= plan['data_source_evidence_cap_bytes']
        print(json.dumps({'status': result['status'], 'error': result.get('error'),
                          'root': str(root), 'result_sha256': sha((out / 'RESULT.json').read_bytes()),
                          'members': result['members'], 'split_lists': result.get('split_lists'),
                          'zip_members_checked': len(result['zip_members']), 'retained_bytes': final_used,
                          'http_requests': requests, 'wall_seconds': result['wall_seconds'],
                          'new_model_calls': 0}, sort_keys=True), flush=True)
    return 0 if result['status'].startswith('PASS_') else 1


if __name__ == '__main__':
    raise SystemExit(main())
