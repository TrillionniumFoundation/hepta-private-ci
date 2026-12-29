"""Full, bounded reads of the already-produced extraction and normal originals.

No evaluator, subprocess, network, target, model, or candidate import exists.
The admitted ZIP is copied as original evidence before metadata transformations.
"""
import hashlib
import io
import json
import os
import stat
import zipfile
from pathlib import Path, PurePosixPath

OLD_MF = '2d8856f6d9a9563472b7c3d470df23921328fbae1a994d483bd8556030ea8a6f'
ARCHIVE_SHA = '5bc800337f8894433124a50cc7606e70302184b96d187a43b985f649899018d6'
RECEIPT_SHA = 'd6e6378d69a26287f8aa205e7303bcadf3796fb6f5bd00e99eb765504ab9465f'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def unique(pairs):
        out = {}
        for k, value in pairs:
            if k in out:
                raise ValueError('duplicate JSON key')
            out[k] = value
        return out
    def bad(value):
        raise ValueError('nonfinite JSON token: ' + value)
    return json.loads(raw, object_pairs_hook=unique, parse_constant=bad)


def read(path, cap, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError('bounded regular original')
        result = bytearray()
        while len(result) < before.st_size:
            block = os.read(fd, min(1 << 20, before.st_size - len(result)))
            if not block:
                raise IOError('premature EOF')
            result.extend(block)
        if os.read(fd, 1):
            raise IOError('original grew')
        after = os.fstat(fd)
        if any(getattr(before, k) != getattr(after, k) for k in
               ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')):
            raise IOError('original changed while reading')
        raw = bytes(result)
        if expected is not None and pin(raw) != {k: expected[k] for k in ('bytes', 'sha256')}:
            raise ValueError('fixed original bytes/SHA mismatch')
        return raw
    finally:
        os.close(fd)


def safe_name(name):
    if type(name) is not str or not 0 < len(name) <= 512 or '\\' in name or '\x00' in name:
        return False
    p = PurePosixPath(name)
    return not p.is_absolute() and str(p) == name and all(x not in ('', '.', '..') for x in name.split('/'))


class SavedArchive:
    def __init__(self, raw, store, max_raw, expected_count):
        self.buffer = io.BytesIO(raw)
        self.z = zipfile.ZipFile(self.buffer, 'r')
        self.members = {}
        self.raw_pin = pin(raw)
        self.total = 0
        try:
            self._scan(store, max_raw, expected_count)
        except BaseException:
            self.z.close()
            self.buffer.close()
            raise

    def _scan(self, store, max_raw, expected_count):
        infos = self.z.infolist()
        if self.z.comment or len(infos) != expected_count:
            raise ValueError('complete saved archive member count/comment')
        for info in infos:
            store.bound()
            mode = (info.external_attr >> 16) & 0xFFFF
            if (not safe_name(info.filename) or info.filename in self.members or
                    info.is_dir() or info.flag_bits & 1 or stat.S_ISLNK(mode) or
                    info.file_size > 8 << 20):
                raise ValueError('saved archive namespace/type/bound')
            self.total += info.file_size
            if self.total > max_raw:
                raise ValueError('saved archive whole expanded-byte cap')
            h = hashlib.sha256()
            length = 0
            with self.z.open(info) as f:
                while True:
                    block = f.read(1 << 16)
                    if not block:
                        break
                    length += len(block)
                    h.update(block)
                    if length > info.file_size:
                        raise IOError('saved archive member overrun')
                if length != info.file_size or f.read(1):
                    raise IOError('complete ZIP EOF/CRC required')
            self.members[info.filename] = {'bytes': length, 'sha256': h.hexdigest()}

    def raw(self, name):
        if name not in self.members:
            raise ValueError('unknown saved member')
        data = self.z.read(name)
        if pin(data) != self.members[name]:
            raise ValueError('saved member changed')
        return data

    def obj(self, name):
        return parse(self.raw(name))

    def close(self):
        self.z.close()
        self.buffer.close()


def admitted_normal(package):
    prefix = package / 'provenance'
    req = parse(read(prefix / 'EXTRACTION_REQUEST.original.json', 1 << 20))
    start = parse(read(prefix / 'EXTRACTION_START.original.json', 1 << 20))
    status = parse(read(prefix / 'EXTRACTION_STATUS.original.json', 1 << 20))
    logs = parse(read(prefix / 'EXTRACTION_LOGS.original.json', 1 << 20))
    job = start['job']
    if job['id'] != '1a2b99378ec-49c7-1715' or status['job_id'] != job['id'] or logs['job_id'] != job['id']:
        raise ValueError('fixed actual normal job identity')
    for field in ('host', 'executable', 'args', 'cwd', 'idempotency_key'):
        if job[field] != req[field]:
            raise ValueError('actual request/START mismatch')
    if (status['state'] != 'succeeded' or type(status['exit_code']) is not int or status['exit_code'] != 0 or
            status['output_complete'] is not True or status['output_durable'] is not True or
            status['timed_out'] is not False or status['cancelled'] is not False):
        raise ValueError('saved original normal not complete success')
    streams = {}
    for stream, count in [('stdout', 392), ('stderr', 0)]:
        row = logs[stream]
        data = bytes.fromhex(row['bytes_hex'])
        if (row['offset'] != 0 or row['next_offset'] != count or row['size'] != count or
                len(data) != count or row['eof'] is not True or data.decode('utf-8') != row['text'] or
                status['log_bytes'][stream] != {'seen': count, 'stored': count} or
                status['log_errors'][stream] is not None or status['log_synced'][stream] is not True or
                status['log_truncated'][stream] is not False):
            raise ValueError('complete normal two-stream readback')
        streams[stream] = data
    stdout = parse(streams['stdout'])
    if (stdout['passed'] is not True or stdout['extraction_passed'] is not True or
            stdout['new_HIA_calls'] != 0 or stdout['late_error_count'] != 0):
        raise ValueError('saved metadata source success')
    return {'job_id': job['id'], 'stdout_bytes': 392, 'stderr_bytes': 0,
            'stdout': stdout, 'request': req}


def admit(package, binding, store, cache, progress):
    lock = parse(read(package / 'contracts/INPUT_LOCK.json', 1 << 20))
    fixed = binding['fixed_input']
    if fixed != lock['fixed_input']:
        raise ValueError('fixed saved input cannot be substituted')
    normal = admitted_normal(package)
    archive_raw = read(fixed['archive']['path'], 8 << 20, fixed['archive'])
    receipt_raw = read(fixed['receipt']['path'], 1 << 20, fixed['receipt'])
    if pin(archive_raw) != {'bytes': 4700812, 'sha256': ARCHIVE_SHA} or pin(receipt_raw)['sha256'] != RECEIPT_SHA:
        raise ValueError('fixed complete extraction originals')
    store.save('SOURCE_ARCHIVE.original.zip', archive_raw, raw=True)
    store.save('SOURCE_RECEIPT.original.json', receipt_raw, raw=True)
    receipt = parse(receipt_raw)
    if (receipt['passed'] is not True or receipt['error'] is not None or
            receipt['late_errors'] != [] or receipt['extraction_passed'] is not True or
            receipt['source_manifest_sha256'] != OLD_MF or receipt['retry'] is not False or
            any(receipt[k] != 0 for k in ('new_Core_reference_calls', 'new_HIA_calls',
                                        'new_model_codec_target_calls', 'new_quantizations')) or
            receipt['preservation']['passed'] is not True or
            receipt['preservation']['full_member_sha_eof_crc_checked'] is not True or
            receipt['preservation']['member_count'] != 2451):
        raise ValueError('complete original extraction receipt required')
    if (normal['stdout']['archive'] != receipt['preservation']['archive'] or
            {k: receipt['preservation']['archive'][k] for k in ('bytes', 'sha256')} != pin(archive_raw)):
        raise ValueError('normal receipt archive whole identity')
    arc = SavedArchive(archive_raw, store, 32 << 20, 2451)
    cache['archive'] = arc
    progress['source_members_fully_read'] = len(arc.members)
    listed = {x['path']: {k: x[k] for k in ('bytes', 'sha256')}
              for x in receipt['preservation']['members']}
    if len(listed) != 2451 or listed != arc.members:
        raise ValueError('receipt exact complete member inventory')
    before, after = arc.obj('SOURCE_BEFORE.json'), arc.obj('SOURCE_AFTER.json')
    if before['manifest']['sha256'] != OLD_MF or after != {'original': before, 'execution_copy': before}:
        raise ValueError('old source before/after exact identity')
    mfraw = arc.raw('frozen_package/SOURCE_MANIFEST.json')
    mf = parse(mfraw)
    if pin(mfraw)['sha256'] != OLD_MF or len(mf['members']) != 22:
        raise ValueError('old source manifest')
    for row in mf['members']:
        if arc.members.get('frozen_package/' + row['path']) != {k: row[k] for k in ('bytes', 'sha256')}:
            raise ValueError('old full frozen source member')
    result = arc.obj('extract/RESULT.json')
    if (result != arc.obj('EXTRACTION_RESULT.json') or result['passed'] is not True or
            result['error'] is not None or result['cleanup_errors'] != [] or
            result['counts'] != {'requests': 777, 'returns': 777, 'failed_calls': 0, 'checks': 25066}):
        raise ValueError('old original complete metadata result')
    whole_map = arc.obj('extract/COMPOSITION_MAP.json')
    if (len(whole_map['cases']) != 4512 or len(whole_map['classes']) != 752 or
            len(whole_map['workloads']) != 24 or whole_map['edges_per_class'] != 5 or
            whole_map['native_actuals_not_yet_present'] is not True):
        raise ValueError('old complete six-case composition MAP')
    inner_raw = arc.raw('extract/ORIGINAL_Q13.original.zip')
    if pin(inner_raw) != {'bytes': 4244045, 'sha256': '580776193c4545467cf309dc246f74c6b45dd965056d5d70223fb995be1ede65'}:
        raise ValueError('original pre-composition Q13 archive')
    inner = SavedArchive(inner_raw, store, 32 << 20, 2408)
    try:
        inner_inventory = {'archive': inner.raw_pin, 'members': inner.members, 'raw_bytes': inner.total}
        store.save('PRE_COMPOSITION_ARCHIVE_INVENTORY.json', inner_inventory)
    finally:
        inner.close()
    store.save('SOURCE_ARCHIVE_INVENTORY.json', {'archive': arc.raw_pin, 'members': arc.members,
                                               'raw_bytes': arc.total, 'all_members_SHA_CRC_EOF': True})
    cache['map'] = whole_map
    cache['workloads'] = {}
    cache['policy'] = parse(read(package / 'contracts/CALL_DOMAIN.json', 1 << 20))
    return {'source_archive': arc.raw_pin, 'source_receipt': pin(receipt_raw),
            'normal': normal, 'old_counts': result['counts'], 'outer_members': 2451,
            'original_members': 2408, 'old_source_manifest_sha256': OLD_MF,
            'new_Core_or_native_calls': 0, 'checks': {
                'full_source_archive_SHA_CRC_EOF': True,
                'receipt_members_exact': listed == arc.members,
                'source_22_and_manifest_exact': True,
                'source_before_after_identical': True,
                'complete_normal_392_0': True,
                'saved_metadata_result_777_25066': True,
                'original_2408_member_archive_read': True,
                'no_prior_native_success_inferred': True}}
