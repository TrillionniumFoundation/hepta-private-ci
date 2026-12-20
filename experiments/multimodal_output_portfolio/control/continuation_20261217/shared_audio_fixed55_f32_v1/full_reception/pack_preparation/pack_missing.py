#!/usr/bin/env python3
"""Pack only 57 missing saved contents, preserving 60 fixed original paths; no science."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time
import zipfile

SOURCE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-missing57-pack-20261218-v1.py')
ROOT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-f32-desktop-20261218-v1')
OUT = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-audio-fixed55-missing57-preservation-20261218-v1')
RAW_CAP = ZIP_CAP = XZ_CAP = 32 << 20
ONE_CAP = 4 << 20
D = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
T0, C0 = time.monotonic(), time.process_time()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result

def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink]

def limited(kind, soft, hard):
    old = resource.getrlimit(kind)
    new = tuple(min(a, b) if b != resource.RLIM_INFINITY else a for a, b in zip((soft, hard), old))
    resource.setrlimit(kind, new)
    return list(new)

def deadline(_s, _f):
    raise TimeoutError('110 second preservation deadline')

def open_root(path):
    fd = os.open('/', D)
    try:
        for part in path.parts[1:]:
            new = os.open(part, D, dir_fd=fd)
            os.close(fd)
            fd = new
        return fd
    except BaseException:
        os.close(fd)
        raise

def parts(name):
    need(type(name) is str and 0 < len(name) <= 512, 'bounded relative name')
    row = name.split('/')
    need(len(row) <= 8 and all(re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}', s) for s in row), 'canonical relative path')
    return row

def read(rootfd, name, pin):
    path = parts(name)
    need(type(pin) is dict and type(pin['bytes']) is int and 0 <= pin['bytes'] <= ONE_CAP, 'single-file cap')
    need(re.fullmatch(r'[0-9a-f]{64}', pin['sha256']) is not None, 'SHA identity')
    fd = os.dup(rootfd)
    try:
        for component in path[:-1]:
            new = os.open(component, D, dir_fd=fd)
            os.close(fd)
            fd = new
        child = os.open(path[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        with os.fdopen(child, 'rb') as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == pin['bytes'], 'fixed regular original')
            raw = stream.read(ONE_CAP + 1)
            after = os.fstat(stream.fileno())
            current = os.stat(path[-1], dir_fd=fd, follow_symlinks=False)
        need(stamp(before) == stamp(after) == stamp(current), 'stable original')
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'complete original bytes')
        return raw, stamp(before)
    finally:
        os.close(fd)

def names(rootfd):
    result = set()
    def walk(fd, prefix):
        for name in os.listdir(fd):
            relative = prefix + name
            parts(relative)
            item = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISDIR(item.st_mode):
                child = os.open(name, D, dir_fd=fd)
                try:
                    walk(child, relative + '/')
                finally:
                    os.close(child)
            else:
                need(stat.S_ISREG(item.st_mode) and item.st_nlink == 1, 'only ordinary originals')
                result.add(relative)
                need(len(result) <= 105, 'bounded namespace')
    for scope in ('run_01', 'carrier'):
        child = os.open(scope, D, dir_fd=rootfd)
        try:
            walk(child, scope + '/')
        finally:
            os.close(child)
    return result

FILTERS = [{'id': lzma.FILTER_LZMA2, 'dict_size': 16 << 20, 'lc': 3, 'lp': 0, 'pb': 2,
            'mode': lzma.MODE_NORMAL, 'nice_len': 64, 'mf': lzma.MF_BT4, 'depth': 0}]

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def write_new(fd, name, raw, cap):
    need(len(raw) <= cap, 'own output cap')
    handle = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=fd)
    with os.fdopen(handle, 'wb') as stream:
        need(stream.write(raw) == len(raw), 'complete output write')
        stream.flush()
        os.fsync(stream.fileno())

def digest_file(path, cap):
    with open(path, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap, 'bounded own file')
        h, g, n = hashlib.sha256(), hashlib.sha1(b'blob '+str(before.st_size).encode()+b'\0'), 0
        for block in iter(lambda: stream.read(65536), b''):
            n += len(block)
            need(n <= cap, 'bounded own read')
            h.update(block)
            g.update(block)
        need(n == before.st_size and stamp(before) == stamp(os.fstat(stream.fileno())) ==
             stamp(path.stat()), 'own file stable')
        return {'bytes': n, 'sha256': h.hexdigest(), 'git_blob': g.hexdigest()}

def xz_roundtrip(archive, outfd, raw_pin):
    source_before = archive.stat()
    h, n, size = hashlib.sha256(), 0, 0
    compressor = lzma.LZMACompressor(format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC64, filters=FILTERS)
    handle = os.open('missing57.zip.xz', os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=outfd)
    with open(archive, 'rb') as original, os.fdopen(handle, 'wb') as packed:
        for block in iter(lambda: original.read(65536), b''):
            n += len(block)
            need(n <= raw_pin['bytes'], 'bounded ZIP compression input')
            h.update(block)
            value = compressor.compress(block)
            size += len(value)
            need(size <= XZ_CAP and packed.write(value) == len(value), 'bounded XZ output')
        value = compressor.flush()
        size += len(value)
        need(size <= XZ_CAP and packed.write(value) == len(value), 'bounded XZ tail')
        packed.flush()
        os.fsync(packed.fileno())
        need(n == raw_pin['bytes'] and h.hexdigest() == raw_pin['sha256'] and
             stamp(source_before) == stamp(os.fstat(original.fileno())) == stamp(archive.stat()),
             'ZIP original unchanged')
    del compressor
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 << 20)
    h, n = hashlib.sha256(), 0
    xz_path = OUT / 'missing57.zip.xz'
    with open(xz_path, 'rb') as packed:
        before = os.fstat(packed.fileno())
        for block in iter(lambda: packed.read(65536), b''):
            need(not decoder.eof, 'no second XZ stream')
            value = decoder.decompress(block, max_length=65536)
            while True:
                n += len(value)
                need(n <= raw_pin['bytes'], 'bounded restored ZIP')
                h.update(value)
                if decoder.eof:
                    need(decoder.unused_data == b'', 'no XZ suffix')
                    break
                if decoder.needs_input:
                    break
                value = decoder.decompress(b'', max_length=65536)
        need(stamp(before) == stamp(os.fstat(packed.fileno())) == stamp(xz_path.stat()), 'stable XZ')
    need(decoder.eof and decoder.check == lzma.CHECK_CRC64 and decoder.unused_data == b'' and
         n == raw_pin['bytes'] and h.hexdigest() == raw_pin['sha256'], 'complete single-stream roundtrip')
    return digest_file(xz_path, XZ_CAP)

def main():
    fd = outfd = parentfd = None
    state = {'schema': 'hepta.fixed55.missing57-preservation.v1', 'complete': False,
             'science_or_archived_code_executed': False, 'codec_rescoring_performed': False,
             'scientific_result_independently_recomputed': False, 'files': []}
    code = 1
    try:
        signal.signal(signal.SIGALRM, deadline)
        signal.setitimer(signal.ITIMER_REAL, 110)
        state['limits'] = {'as': limited(resource.RLIMIT_AS, 256 << 20, 256 << 20),
            'cpu': limited(resource.RLIMIT_CPU, 100, 101),
            'fsize': limited(resource.RLIMIT_FSIZE, ZIP_CAP, ZIP_CAP),
            'nofile': limited(resource.RLIMIT_NOFILE, 32, 32), 'core': limited(resource.RLIMIT_CORE, 0, 0)}
        affinity = sorted(os.sched_getaffinity(0))
        need(affinity, 'nonempty affinity')
        os.sched_setaffinity(0, {affinity[0]})
        need(len(os.sched_getaffinity(0)) == 1, 'one CPU affinity')
        state['affinity'] = sorted(os.sched_getaffinity(0))
        need(len(sys.argv) == 3 and Path(sys.argv[0]) == SOURCE and sys.flags.isolated and
             sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize, 'fixed -I -S -B invocation')
        sourcefd = open_root(SOURCE.parent)
        try:
            source_raw, source_stat = read(sourcefd, SOURCE.name,
                {'bytes': SOURCE.lstat().st_size, 'sha256': sys.argv[1]})
        finally:
            os.close(sourcefd)
        need(len(source_raw) <= 65536, 'source cap')
        input_raw = sys.stdin.buffer.read(131073)
        need(len(input_raw) <= 131072 and sha(input_raw) == sys.argv[2], 'complete fixed stdin')
        cfg = parse(input_raw)
        need(cfg['schema'] == 'hepta.fixed55.missing57-pack-input.v1' and
             cfg['task_root'] == str(ROOT) and cfg['output_root'] == str(OUT), 'fixed paths and schema')
        need([cfg[k] for k in ('original_file_count','original_bytes','missing_count','missing_bytes',
                              'unique_count','unique_bytes')] == [105,35181602,60,23304967,57,19994715],
             'fixed actual counts')
        state.update(source_sha256=sys.argv[1], input_sha256=sys.argv[2], original_file_count=105,
                     original_bytes=35181602, missing_count=60, missing_bytes=23304967,
                     unique_count=57, unique_bytes=19994715)
        fd = open_root(ROOT)
        anchor_names = ('run_01/ARTIFACT_MANIFEST.json', 'carrier/COLLECTION.json', 'carrier/RECEIPT.json')
        need(set(cfg['anchors']) == set(anchor_names), 'three exact anchors')
        anchors = {name: read(fd, name, cfg['anchors'][name]) for name in anchor_names}
        manifest, collection, carrier = [parse(anchors[name][0]) for name in anchor_names]
        need(manifest['schema'] == 'shared-audio-fixed55-artifact-manifest.v1' and
             manifest['complete'] is True and manifest['manifest_excludes_itself'] is True and
             manifest['expected_success_file_count_including_manifest'] == 87 and len(manifest['files']) == 86,
             'complete fixed science manifest')
        science = {e['name']: {'bytes': e['bytes'], 'sha256': e['sha256']} for e in manifest['files']}
        need(len(science) == 86 and 'ARTIFACT_MANIFEST.json' not in science, 'science unique names')
        science['ARTIFACT_MANIFEST.json'] = cfg['anchors'][anchor_names[0]]
        need(collection['schema'] == 'hepta.shared-audio-fixed55-desktop-saved-data-collection.v1' and
             collection['complete'] is True and collection['decision'] == 'COMMIT' and
             collection['committed'] is True and collection['service_client_exit'] == 0 and
             collection['unit_stopped_observed'] is True and collection['files'] == science,
             'stored collection identity, not new scientific recomputation')
        need(carrier['schema'] == 'hepta.shared-audio-fixed55-desktop-carrier.v1' and
             carrier['complete'] is True and carrier['process_exit_code'] == 0 and
             carrier['scientific_start_attempts'] == 1 and carrier['scientific_retries'] == 0 and
             carrier['unit_stopped_observed'] is True and carrier['unknown_lifecycle'] is False,
             'recorded single completed carrier')
        expected = {'run_01/'+name: pin for name, pin in science.items()}
        expected.update({'carrier/'+name: pin for name, pin in carrier['carrier_files_before_receipt'].items()})
        expected['carrier/RECEIPT.json'] = cfg['anchors'][anchor_names[2]]
        need(expected == cfg['all_files'] and len(expected) == 105 and
             sum(p['bytes'] for p in expected.values()) == 35181602 and names(fd) == set(expected),
             'exact 105-path namespace and bytes')
        need(manifest['total_before_manifest'] == sum(p['bytes'] for p in science.values()) -
             cfg['anchors'][anchor_names[0]]['bytes'], 'manifest total')
        missing = {e['name']: {'bytes': e['bytes'], 'sha256': e['sha256']} for e in cfg['missing']}
        need(len(cfg['missing']) == len(missing) == 60 and
             sum(p['bytes'] for p in missing.values()) == 23304967 and
             all(expected.get(name) == pin for name, pin in missing.items()), 'fixed missing subset')
        covered, identities = set(), set()
        need(len(cfg['objects']) == 57, '57 stored objects')
        for obj in cfg['objects']:
            pin = {'bytes': obj['bytes'], 'sha256': obj['sha256']}
            need(obj['name'] in obj['aliases'] and obj['aliases'] and
                 (obj['bytes'], obj['sha256']) not in identities, 'one representative per identity')
            identities.add((obj['bytes'], obj['sha256']))
            for name in obj['aliases']:
                parts(name)
                need(name not in covered and missing.get(name) == pin, 'exact alias identity')
                covered.add(name)
        need(covered == set(missing) and sum(o['bytes'] for o in cfg['objects']) == 19994715 <= RAW_CAP,
             'complete alias coverage')
        parentfd = open_root(OUT.parent)
        os.mkdir(OUT.name, mode=0o700, dir_fd=parentfd)
        outfd = os.open(OUT.name, D, dir_fd=parentfd)
        write_new(outfd, 'source.original.py', source_raw, 65536)
        write_new(outfd, 'INPUT.original.json', input_raw, 131072)
        index = encoded({'schema': 'hepta.fixed55.missing57-reconstruction.v1', 'task_root': str(ROOT),
            'source_sha256': sys.argv[1], 'input_sha256': sys.argv[2], 'anchors': cfg['anchors'],
            'missing': cfg['missing'], 'objects': cfg['objects'],
            'original_files_not_in_this_pack': 45, 'byte_reconstruction_only': True})
        need(len(index) <= 131072, 'reconstruction index cap')
        archive = OUT / 'missing57.zip'
        archive_pins = {o['name']: {'bytes': o['bytes'], 'sha256': o['sha256']} for o in cfg['objects']}
        archive_pins['RECEPTION_INDEX.json'] = {'bytes': len(index), 'sha256': sha(index)}
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_STORED, allowZip64=False) as z:
            for obj in cfg['objects']:
                raw, observed = read(fd, obj['name'], obj)
                for name in obj['aliases']:
                    if name == obj['name']:
                        alias_stat = observed
                    else:
                        alias_raw, alias_stat = read(fd, name, obj)
                        need(alias_raw == raw, 'full alias bytes equal representative')
                    state['files'].append({'name': name, 'bytes': obj['bytes'], 'sha256': obj['sha256'], 'stat': alias_stat})
                zi = zipfile.ZipInfo(obj['name'], (1980, 1, 1, 0, 0, 0))
                zi.compress_type, zi.external_attr = zipfile.ZIP_STORED, 0o100600 << 16
                z.writestr(zi, raw, compress_type=zipfile.ZIP_STORED)
            zi = zipfile.ZipInfo('RECEPTION_INDEX.json', (1980, 1, 1, 0, 0, 0))
            zi.compress_type, zi.external_attr = zipfile.ZIP_STORED, 0o100600 << 16
            z.writestr(zi, index, compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(archive) as z:
            infos = z.infolist()
            need(len(infos) == 58 and {i.filename for i in infos} == set(archive_pins) and not z.comment,
                 'exact 58-member ZIP')
            for info in infos:
                raw = z.read(info)
                need(info.compress_type == zipfile.ZIP_STORED and not info.extra and not info.comment and
                     len(raw) == archive_pins[info.filename]['bytes'] and sha(raw) == archive_pins[info.filename]['sha256'],
                     'complete stored member CRC and SHA')
        projection = sum(p['bytes'] for p in archive_pins.values()) + 22 + sum(76+2*len(name.encode('ascii')) for name in archive_pins)
        raw_pin = digest_file(archive, ZIP_CAP)
        need(raw_pin['bytes'] == projection, 'exact STORED ZIP projection')
        state['archive'] = {'name': 'missing57.zip', **raw_pin}
        state['xz'] = {'name': 'missing57.zip.xz', **xz_roundtrip(archive, outfd, raw_pin)}
        for row in state['files']:
            _, observed = read(fd, row['name'], row)
            need(observed == row['stat'], 'original stable on final complete read')
        need(all(read(fd, name, cfg['anchors'][name]) == anchors[name] for name in anchor_names) and
             names(fd) == set(expected), 'anchors and exact namespace unchanged')
        sourcefd = open_root(SOURCE.parent)
        try:
            need(read(sourcefd, SOURCE.name, {'bytes': len(source_raw), 'sha256': sys.argv[1]}) ==
                 (source_raw, source_stat), 'source unchanged')
        finally:
            os.close(sourcefd)
        state.update(complete=True, original_alias_bytes_rechecked=True, zip_member_count=58,
                     archive_compression='ZIP_STORED', xz_format='CRC64_single_stream',
                     xz_dict_bytes=16 << 20, decoder_memlimit_bytes=64 << 20)
        code = 0
    except BaseException as exc:
        state.update(complete=False, error_type=type(exc).__name__, error=str(exc)[:1024])
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        state.update(wall_before_receipt_seconds=time.monotonic()-T0,
                     cpu_before_receipt_seconds=time.process_time()-C0,
                     peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                     resource_snapshot_before_publication=True, atomic_snapshot_claimed=False)
        try:
            if outfd is not None:
                write_new(outfd, 'receipt.json', encoded(state), 131072)
            print(json.dumps({'complete': state['complete'], 'exit_code': code, 'archive': state.get('archive'),
                              'xz': state.get('xz'), 'error_type': state.get('error_type')}, sort_keys=True), flush=True)
        except BaseException:
            code = 2
        for handle in (outfd, parentfd, fd):
            if handle is not None:
                os.close(handle)
    return code

if __name__ == '__main__':
    sys.exit(main())
