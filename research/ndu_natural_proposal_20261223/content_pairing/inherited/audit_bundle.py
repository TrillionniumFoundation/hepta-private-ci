"""Read complete immutable natural-result ZIP bytes without producer imports."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import zipfile

RAW_CAP = 95944704
ZIP_CAP = 98041856
FILE_CAP = 4194304
MAX_FILES = 4500


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def parse(raw):
    def pairs(rows):
        out = {}
        for key, value in rows:
            need(key not in out, 'Duplicate JSON field')
            out[key] = value
        return out
    def nonfinite(_value):
        raise ValueError('Nonfinite JSON constant')
    def number(token):
        value = float(token)
        need(math.isfinite(value), 'Finite represented JSON number')
        return value
    need(type(raw) is bytes and len(raw) <= FILE_CAP, 'Bounded original JSON bytes')
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite, parse_float=number)


def relative(name):
    need(type(name) is str and name.isascii() and len(name.encode()) <= 128
         and not name.startswith('/') and '\\' not in name and '\x00' not in name
         and all(p not in ('', '.', '..') for p in name.split('/')), 'Bounded relative archive name')
    return name


def stamp(info):
    return tuple(getattr(info, field) for field in ('st_dev', 'st_ino', 'st_mode',
        'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def descriptor(value):
    need(type(value) is dict and set(value) == {'name', 'bytes', 'sha256'}
         and type(value['bytes']) is int and 0 <= value['bytes'] <= FILE_CAP
         and digest(value['sha256']), 'Exact bounded original descriptor')
    relative(value['name'])
    return value


class Bundle:
    """Complete streaming CRC/hash pass before exposing semantic member reads."""
    def __init__(self, path, expected_sha256):
        self.path = Path(path).absolute()
        need(digest(expected_sha256) and self.path.resolve() == self.path,
             'Explicit immutable archive digest and canonical original path')
        info = self.path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
             and 0 < info.st_size <= ZIP_CAP, 'Bounded single-link original ZIP')
        self.before, self.expected = stamp(info), expected_sha256
        fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW)
        self.stream = os.fdopen(fd, 'rb')
        need(stamp(os.fstat(fd)) == self.before, 'Opened archive identity')
        self._full_hash()
        self.archive = zipfile.ZipFile(self.stream)
        infos = self.archive.infolist()
        names = [relative(item.filename) for item in infos]
        need(1 <= len(infos) <= MAX_FILES and len(set(names)) == len(names)
             and self.archive.comment == b'', 'Complete unique archive namespace')
        need(all(item.compress_type == zipfile.ZIP_STORED and item.flag_bits == 8
                 and item.compress_size == item.file_size and not item.extra and not item.comment
                 and item.date_time == (1980, 1, 1, 0, 0, 0) and item.create_system == 3
                 and stat.S_ISREG(item.external_attr >> 16)
                 and 0 <= item.file_size <= FILE_CAP for item in infos),
             'Original non-seekable stored ZIP member contract')
        need(sum(item.file_size for item in infos) <= RAW_CAP, 'Complete raw byte budget')
        self.files, self.read_names = {}, set()
        for item in infos:
            hasher, size = hashlib.sha256(), 0
            with self.archive.open(item) as member:
                while block := member.read(65536):
                    size += len(block)
                    need(size <= item.file_size, 'Original member cannot grow')
                    hasher.update(block)
            need(size == item.file_size, 'Original member byte length')
            self.files[item.filename] = dict(name=item.filename, bytes=size, sha256=hasher.hexdigest())
        self.original_bytes = sum(item['bytes'] for item in self.files.values())
        need(stamp(self.path.lstat()) == self.before, 'Original archive unchanged after full CRC/hash pass')

    def _full_hash(self):
        self.stream.seek(0)
        hasher, size = hashlib.sha256(), 0
        while block := self.stream.read(65536):
            size += len(block)
            need(size <= ZIP_CAP, 'Whole archive budget')
            hasher.update(block)
        need(size == self.before[4] and hasher.hexdigest() == self.expected
             and stamp(os.fstat(self.stream.fileno())) == self.before,
             'Whole original ZIP identity')
        self.stream.seek(0)

    def read(self, name, cap=FILE_CAP):
        relative(name)
        need(name in self.files and self.files[name]['bytes'] <= cap, 'Expected bounded original member')
        raw = self.archive.read(name)
        item = self.files[name]
        need(len(raw) == item['bytes'] and sha(raw) == item['sha256'], 'Original member unchanged')
        self.read_names.add(name)
        return raw

    def json(self, name, cap=FILE_CAP):
        return parse(self.read(name, cap))

    def complete_manifest(self):
        listing = self.json('ARTIFACT_MANIFEST.json', 2*1024**2)
        need(set(listing) == {'schema', 'files', 'verification_sha256', 'bytes_before_manifest',
             'count_before_manifest', 'partial_files_require_directory_collection'}
             and listing['schema'] == 'natural-phase-artifact-manifest-v1'
             and listing['partial_files_require_directory_collection'] is True,
             'Complete successful scientific Store manifest')
        rows = listing['files']
        need(type(rows) is list and len(rows) == len(self.files)-1
             and len({descriptor(row)['name'] for row in rows}) == len(rows), 'Full manifest count')
        need({row['name'] for row in rows} == set(self.files)-{'ARTIFACT_MANIFEST.json'}
             and all(row == self.files[row['name']] for row in rows), 'Every original file is indexed exactly')
        need(type(listing['bytes_before_manifest']) is int
             and listing['bytes_before_manifest'] == sum(row['bytes'] for row in rows)
             and type(listing['count_before_manifest']) is int
             and listing['count_before_manifest'] == len(rows)
             and listing['verification_sha256'] == self.files['verification.json']['sha256'],
             'Original manifest byte/count/verification identities')
        report = self.json('verification.json', 262144)
        need(report.get('completed') is True, 'Only complete scientific outcomes are eligible for this reader')
        need(type(report['completed_file_count']) is int and report['completed_file_count'] == len(rows)-1
             and type(report['completed_file_bytes']) is int and report['completed_file_bytes']
             == sum(row['bytes'] for row in rows if row['name'] != 'verification.json'),
             'Pre-verification Store counts')
        return report

    def close_checked(self):
        self.archive.close()
        self._full_hash()
        need(stamp(self.path.lstat()) == self.before, 'Archive path identity unchanged after audit')
        self.stream.close()

    def close(self):
        self.archive.close()
        self.stream.close()


def verify_source_binding(bundle, config_raw, build_raw, expected_build_sha256):
    need(digest(expected_build_sha256) and sha(build_raw) == expected_build_sha256,
         'Externally frozen source build receipt')
    config, build = parse(config_raw), parse(build_raw)
    need(build['schema'] == 'natural-private600-source-build-v2'
         and build['config_sha256'] == sha(config_raw) and canonical(config) == config_raw
         and build['private_input_manifest_sha256'] == config['input_manifest_sha256']
         and config['schema'] == 'natural-private600-execution-v2'
         and config['mode'] in ('pilot', 'train')
         and config['arm'] in ('plain', 'phase_fixed', 'phase_trainable')
         and (config['mode'] != 'pilot' or config['arm'] == 'phase_trainable'),
         'Exact actual execution configuration')
    sources = build['sources']
    need(type(sources) is dict and 1 <= len(sources) <= 48
         and build['source_files'] == len(sources)
         and build['source_bytes'] == sum(item['bytes'] for item in sources.values()) <= 524288,
         'Bounded external source closure')
    need(bundle.json('evidence/execution_binding.json', 65536) == config
         and bundle.json('evidence/source_identities.json', 65536) == sources,
         'Retained configuration and source identity map')
    for name, item in sources.items():
        need(set(item) == {'bytes', 'sha256'} and type(item['bytes']) is int
             and 0 < item['bytes'] <= 262144 and digest(item['sha256']), 'Exact source descriptor')
        raw = bundle.read('evidence/source/'+relative(name), 262144)
        need(len(raw) == item['bytes'] and sha(raw) == item['sha256'], 'Every retained source byte')
    raw = bundle.read('evidence/source/ENTRY.py', 262144)
    need(build['entry'] == dict(bytes=len(raw), sha256=sha(raw)), 'Actual generated entry identity')
    snapshot_raw = bundle.read('evidence/source/adapter/CORE_SOURCE_SNAPSHOT.json', 65536)
    fixed_sha = 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
    need(sha(snapshot_raw) == fixed_sha == build['core_snapshot_sha256'], 'Original 21-file science snapshot')
    snapshot = parse(snapshot_raw)
    need(snapshot['files_count'] == 21 and len(snapshot['files']) == 21 and snapshot['bytes'] == 182756
         and all(sources.get('core/'+name) == item for name, item in snapshot['files'].items()),
         'Unchanged scientific core closure')
    core_raw = bundle.read('evidence/source/core/SOURCE_MANIFEST.json', 65536)
    core = parse(core_raw)
    need(sha(core_raw) == config['core_manifest_sha256'] == build['core_manifest_sha256']
         and core['schema'] == 'natural-phase-source-closure-v1'
         and core['files'] == snapshot['files']
         and core['environment'] == {k:config['environment'][k] for k in ('python', 'packages')},
         'Generated core environment manifest')
    return config, dict(source_files=len(sources), scientific_core_files=21,
        scientific_core_bytes=182756, entry_sha256=build['entry']['sha256'],
        build_receipt_sha256=expected_build_sha256, all_retained_source_bytes_checked=True,
        actual_executed_instruction_stream_independently_replayed=False)
