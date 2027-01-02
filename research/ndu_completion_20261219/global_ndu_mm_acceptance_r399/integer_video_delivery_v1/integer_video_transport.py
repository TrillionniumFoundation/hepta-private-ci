"""Pinned exported inputs and create-only streaming output; no pixel evaluation."""
import array
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import zipfile
from fractions import Fraction

PRODUCER = 'ndu-r399-integer-video-inputs-export-v1'
INPUTS = {
    'copy.u32le': (1671168, 'f8dee12b043b03323fbca9b2cd32390ee4bb008d989b41f45a116d4b6e6bb103'),
    'final100.u32le': (1671168, 'bd4a4095d66ec0d577f93524040ff8c3c828e9c4222babf8449427b26d2a8cea'),
    'target.u32le': (1671168, '8577262d1c9b8130a120ac1725b92b38068bcc8a4181033012c6d057ba5b6343'),
    'delivered.u32le': (1671168, 'f2b70feff305f6cc35a8892fe5ae30e291932b8fae28f99d3b0f193a02c95f58'),
    'ORIGINAL_RESULT.json': (953793, '7ae9dd379b31f035b184f37b9a590a0c2d07b1aa3926dfa58d7ac51a04dccd4b'),
    'INPUT_BINDING.original.json': (21424, '26ff669998f0e56d73d84cd771da619c48ca5c6e3efdb2d94d5dd684985cfb34'),
    'CONTINUOUS.original.zip': (207727, '363cc9d4c7da4afb7dd9db38e7eded2a07d7a4e3edeab8cdeb8e01be31e35994'),
    'EXPORT_RECEIPT.json': (47834, '05a8ff9fb80800687228dbde64ea96f415f86b05e3d5c595e91bb91f9f026af1'),
    'EXPORT_PROVENANCE.json': (43374, 'f9fe5048576e94886dc23dea9c788b370d422b4f6d9c27bddecc121e487d8abe'),
    'DELIVERY_INPUTS.json': (3592, 'efa896259db75ef92448740b7ec5a71fb906925e2a050394975574a780bbf602'),
}
P, K, WORDS, WINDOW_WORDS = 6396442686814087, 54, 417792, 12288


def require(condition, message):
    if not condition:
        raise ValueError(message)


def error_record(error, phase):
    raw = str(error).encode('utf-8', 'backslashreplace')
    return {'phase': phase, 'type': type(error).__name__,
            'message_prefix': raw[:4096].decode('utf-8', 'replace'),
            'message_bytes': len(raw), 'message_sha256': hashlib.sha256(raw).hexdigest(),
            'message_complete': len(raw) <= 4096}


def identity(s):
    return {k: getattr(s, k) for k in ('st_dev', 'st_ino', 'st_size', 'st_mode',
            'st_nlink', 'st_uid', 'st_gid', 'st_mtime_ns', 'st_ctime_ns')}


def read_pinned(path, size, sha256, row, keep=True):
    row.update(path=str(path), bytes_expected=size, sha256_expected=sha256,
               bytes_read=0, status='ENTERED')
    fd, primary = None, None
    digest, data = hashlib.sha256(), bytearray() if keep else None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        s = os.fstat(fd); row['before'] = identity(s)
        require(stat.S_ISREG(s.st_mode) and s.st_size == size, 'input file shape')
        while True:
            block = os.read(fd, min(65536, size-row['bytes_read']+1))
            if not block:
                break
            digest.update(block); row['bytes_read'] += len(block)
            row['prefix_sha256'] = digest.hexdigest()
            require(row['bytes_read'] <= size, 'input grew')
            if keep:
                data.extend(block)
        row['after_fd'] = identity(os.fstat(fd))
        row['after_path'] = identity(os.stat(path, follow_symlinks=False))
        require(row['before'] == row['after_fd'] == row['after_path'], 'input changed during read')
        row['sha256'] = digest.hexdigest()
        require(row['bytes_read'] == size and (sha256 is None or row['sha256'] == sha256), 'whole input pin')
        row.update(status='COMPLETE')
        return bytes(data) if keep else None
    except BaseException as error:
        primary = error; row.update(status='FAILED', error=error_record(error, 'read'))
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except BaseException as error:
                row['close_error'] = error_record(error, 'read.close'); row['status'] = 'FAILED'
                if primary is None:
                    raise


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate object key')
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError('nonfinite JSON constant')


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)


def exact_pair(value):
    require(type(value) is list and len(value) == 2, 'exact rational pair')
    for item in value:
        require(type(item) is str and 0 < len(item) <= 1250 and
                (item.isdecimal() or (item.startswith('-') and item[1:].isdecimal())),
                'decimal rational strings')
    n, d = map(int, value)
    require(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 4096, 'rational input bound')
    return Fraction(n, d)


def plain(value):
    """Retention encoder: no mathematical bit checks, no calls to the kernel."""
    if isinstance(value, Fraction):
        return [str(value.numerator), str(value.denominator)]
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) in (tuple, list):
        return [plain(x) for x in value]
    if type(value) is dict:
        return {str(k): plain(v) for k, v in value.items()}
    raise TypeError('unsupported retained type: ' + type(value).__name__)


def encode(value):
    return (json.dumps(plain(value), sort_keys=True, separators=(',', ':'),
                       ensure_ascii=True, allow_nan=False) + '\n').encode()


class InputSet:
    def __init__(self, root, journal):
        self.journal = journal
        journal.update(before={}, after={}, continuous_members=[], stage='before', first_error=None)
        require(type(root) is str and root.isascii() and len(root) <= 256, 'bounded ASCII input path')
        self.root = Path(root)
        require(self.root.is_absolute(), 'absolute private input path')
        self.words = {}; self.selected_regret = None

    def load(self):
        require(self.root.is_dir() and not self.root.is_symlink(), 'private input directory')
        retained = {}
        for name, (size, sha) in INPUTS.items():
            row = {}; self.journal['before'][name] = row
            retained[name] = read_pinned(self.root/name, size, sha, row)
        require(sum(x[0] for x in INPUTS.values()) == 7962416 < 8388608, 'private total')
        manifest = parse(retained['DELIVERY_INPUTS.json'])
        expected = {x['name']: (x['bytes'], x['sha256']) for x in manifest['inputs']}
        require(expected == {n: p for n, p in INPUTS.items() if n != 'DELIVERY_INPUTS.json'},
                'manifest exact nine other pins')
        require(manifest['input_count'] == 10 and manifest['actual_input_bytes'] == 7962416,
                'manifest full physical input count')
        receipt = parse(retained['EXPORT_RECEIPT.json'])
        provenance = parse(retained['EXPORT_PROVENANCE.json'])
        binding = parse(retained['INPUT_BINDING.original.json'])
        require(receipt['key'] == PRODUCER and receipt['status'] == 'PASS' and
                receipt['first_error'] is None and receipt['secondary_errors'] == [], 'original export success')
        require(receipt['loader_entered'] == receipt['loader_returned'] == 1, 'one original loader')
        require(all(receipt[k] == 0 for k in ('model_calls','optimizer_calls','reducer_calls','pixel_kernel_calls')),
                'byte-only original export')
        parent = provenance['parent']; finish = provenance['child_finish']
        require(parent['status'] == finish['status'] == 'PASS' and parent['child_exit'] == 0 and
                parent['spawn_attempts'] == parent['handles_received'] == 1 and parent['child_reaped'],
                'original export lifecycle')
        require(provenance['original_outer']['terminal']['exit_code'] == 0, 'original export outer exit')
        require(provenance['receipt_pin'] == {'bytes': INPUTS['EXPORT_RECEIPT.json'][0],
                    'sha256': INPUTS['EXPORT_RECEIPT.json'][1]}, 'provenance receipt join')
        require(len(receipt['loader_journal']['tar_members']) == 28 and
                sum(len(x['members']) for x in receipt['loader_journal']['zip_members']) == 31,
                'original full archive coverage')
        with zipfile.ZipFile(io.BytesIO(retained['CONTINUOUS.original.zip'])) as archive:
            infos = archive.infolist()
            require(len(infos) == 19 and len({x.filename for x in infos}) == 19 and
                    infos[-1].filename == 'MANIFEST.json', 'continuous complete ZIP directory')
            require(sum(x.file_size for x in infos) <= 2 << 20, 'continuous expanded cap')
            manifest_rows = parse(archive.read('MANIFEST.json'))
            require(len(manifest_rows) == 18 and [x['name'] for x in manifest_rows] ==
                    [x.filename for x in infos[:-1]], 'continuous complete manifest')
            for i, info in enumerate(infos):
                row = {'name': info.filename, 'status': 'ENTERED'}
                self.journal['continuous_members'].append(row)
                require(not info.is_dir() and not (info.flag_bits & 1) and
                        0 <= info.file_size <= 4 << 20, 'continuous member bounds')
                data = archive.read(info)
                row.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                require(len(data) == info.file_size, 'continuous member complete')
                if i < 18:
                    require(row['bytes'] == manifest_rows[i]['bytes'] and
                            row['sha256'] == manifest_rows[i]['sha256'], 'continuous member whole pin')
                if info.filename == 'actual/RESULT.json':
                    require(data == retained['ORIGINAL_RESULT.json'], 'same original RESULT bytes')
                row['status'] = 'COMPLETE'
        result = parse(retained['ORIGINAL_RESULT.json'])
        require(result['status'] == 'PASS' and result['first_error'] is None, 'original optimizer result success')
        optimized = result['work']['optimizer_result']
        require(result['work']['status'] == 'COMPLETE' and result['work']['first_error'] is None and
                result['work']['reader_calls'] == result['work']['reader_returns'] == 1 and
                result['work']['optimizer_calls'] == result['work']['optimizer_returns'] == 1,
                'original reader and optimizer completed once')
        require(optimized['schema'] == 'hepta.saved-video-continuous-ndu.v2' and
                optimized['status'] == 'TARGET_GAP_REACHED' and
                optimized['beta'] == ['1','4'] and optimized['delta'] == ['1','1'],
                'same observed-window quality objective')
        require(result['work']['reader_result']['archive'] ==
                {'bytes':13596842,'sha256':'11fa4d0c31179df0ae41c4b602ba2d4be8d716fcfc7e37698e1b0d7eb9e64450'} and
                result['work']['reader_result']['member_pins'] == binding['members'],
                'same original archive and full member identities')
        require(type(optimized['best_index']) is int and optimized['best_index'] == 15 and
                optimized['history'][15]['weight'] == [str(P), str(1 << K)], 'frozen selected weight')
        require(receipt['original_selection']['selected_ideal_regret_upper'] ==
                optimized['selected_ideal_regret_upper'], 'same saved regret field')
        self.selected_regret = exact_pair(optimized['selected_ideal_regret_upper'])
        require(self.selected_regret >= 0, 'nonnegative saved ideal regret bound')
        self.captures, self.starts = binding['capture_ids'], binding['window_starts']
        require(binding['shape'] == [34,4,3,32,32] and
                binding['stride'] == [12288,3072,1024,32,1] and binding['storage_offset'] == 0,
                'original tensor layout')
        require(self.captures == [0]*17+[1]*17 and self.starts == list(range(17))*2,
                'fixed 34-window ordering')
        require(optimized['window_identities'] == [[i,self.captures[i],self.starts[i]] for i in range(34)],
                'original optimizer uses same ordered 34 windows')
        require(manifest['layout']['capture_ids'] == self.captures and
                manifest['layout']['window_starts'] == self.starts, 'export layout join')
        for role in ('copy','final100','target','delivered'):
            data = retained[role+'.u32le']; original = receipt['loader_journal']['word_arrays'][role]
            require(original['words'] == WORDS and original['bytes'] == len(data) and
                    original['sha256'] == INPUTS[role+'.u32le'][1] and
                    original['source'] == binding['sources'][role], 'original role storage identity')
            values = array.array('I'); require(values.itemsize == 4, 'native uint32 array')
            values.frombytes(data)
            if sys.byteorder != 'little':
                values.byteswap()
            require(len(values) == WORDS, 'raw words complete')
            self.words[role] = values
        self.journal.update(stage='COMPLETE', raw_word_files=4, original_tar_members=28,
                            nested_zip_members=31, continuous_zip_members=19,
                            selected_weight=[P, 1 << K], original_ideal_regret=self.selected_regret,
                            capture_ids=self.captures, window_starts=self.starts,
                            old_delivered_role='whole-byte identity only; no old numerical replay')
        return self

    def verify_after(self):
        errors = []
        for name, (size, sha) in INPUTS.items():
            row = {}; self.journal['after'][name] = row
            try:
                read_pinned(self.root/name, size, sha, row, keep=False)
            except BaseException as error:
                errors.append(error_record(error, 'input.after:'+name))
        self.journal['after_errors'] = errors
        if errors:
            raise ValueError('one or more full input after-pins failed')


class OutputSink:
    def __init__(self, path, journal):
        require(type(path) is str and path.isascii() and len(path) <= 256, 'bounded ASCII output path')
        self.path = Path(path); self.journal = journal; self.fd = None
        require(self.path.is_absolute() and self.path.parent.is_dir() and
                not self.path.parent.is_symlink(), 'absolute owned output parent')
        self.digest = hashlib.sha256(); self.failed = False
        journal.update(path=str(path), cap=WORDS*4, bytes_written=0, status='OPENING',
                       first_error=None, secondary_errors=[], writes=0, current_write=None, created=False)
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
        journal['created'] = True; journal['status'] = 'OPEN'

    def fail(self, error, phase):
        value = error_record(error, phase)
        if self.journal['first_error'] is None:
            self.journal['first_error'] = value
        else:
            self.journal['secondary_errors'].append(value)
        self.failed = True; self.journal['status'] = 'FAILED'

    def write(self, data, first_word):
        require(not self.failed, 'output sink already failed; no replay')
        require(type(data) is bytes and 0 < len(data) <= 16384, 'bounded raw output chunk')
        row = {'first_word': first_word, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
               'bytes_written': 0, 'status': 'ENTERED'}
        self.journal['current_write'] = row; self.journal['writes'] += 1
        try:
            require(self.journal['bytes_written']+len(data) <= WORDS*4, 'whole output cap')
            while row['bytes_written'] < len(data):
                part = data[row['bytes_written']:]
                count = os.write(self.fd, part)
                require(count > 0, 'nonprogress output write')
                self.digest.update(part[:count]); row['bytes_written'] += count
                self.journal['bytes_written'] += count
                self.journal['prefix_sha256'] = self.digest.hexdigest()
            row['status'] = 'COMPLETE'
        except BaseException as error:
            row['status'] = 'FAILED'; row['full_chunk_hex'] = data.hex()
            self.fail(error, 'write'); raise

    def finish(self):
        primary = None
        if self.fd is not None:
            try:
                os.fsync(self.fd); self.journal['fsynced'] = True
            except BaseException as error:
                primary = error; self.fail(error, 'fsync')
            try:
                os.close(self.fd); self.journal['closed'] = True
            except BaseException as error:
                self.fail(error, 'close')
                if primary is None: primary = error
            self.fd = None
        try:
            size = self.path.stat().st_size
            require(size <= WORDS*4, 'observed output cap')
            row = {}; self.journal['readback'] = row
            read_pinned(self.path, size, None, row, keep=False)
            self.journal.update(observed_bytes=size, observed_sha256=row['sha256'],
                                observed_complete_words=size//4, trailing_bytes=size%4)
            require(size == self.journal['bytes_written'], 'observed and returned write counts')
            require(row['sha256'] == self.digest.hexdigest(), 'observed and returned write hashes')
        except BaseException as error:
            self.fail(error, 'prefix.readback')
            if primary is None: primary = error
        fd = None
        try:
            fd = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            os.fsync(fd); self.journal['parent_fsynced'] = True
        except BaseException as error:
            self.fail(error, 'parent.fsync')
            if primary is None: primary = error
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as error:
                    self.fail(error, 'parent.close')
                    if primary is None: primary = error
        if not self.failed:
            self.journal['status'] = 'DURABLE_PREFIX'
        if primary is not None:
            raise primary
