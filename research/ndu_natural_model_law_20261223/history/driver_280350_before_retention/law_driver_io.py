"""Bounded private original-file/source handling for the model-law driver."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import types

ROOT = Path(__file__).resolve().parent
READER = ROOT.parent/'ndu_natural_phase_20261223'/'audit_v1'
CORE_SHA = '5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0'
READER_SHA = 'b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
DRIVER_FILES = {'law_driver.py','law_driver_io.py','qualify_law_driver.py','DRIVER_PROTOCOL.json'}
CORE_FILES = {'typed_law.py','natural_tree_adapter.py','qualify_model_law.py','PROTOCOL.json'}
READER_FILES = {'audit_natural.py','audit_bundle.py','audit_execution.py','audit_schedule.py',
    'audit_bank.py','audit_state.py','audit_batches.py','audit_codec.py','audit_tree.py',
    'audit_interval.py','audit_oracle.py'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode('ascii')


def parse(raw, cap=4*1024**2):
    need(type(raw) is bytes and 0 < len(raw) <= cap, 'Bounded immutable JSON')
    def pairs(rows):
        out = {}
        for key,value in rows:
            need(key not in out, 'Duplicate JSON field')
            out[key] = value
        return out
    def number(token):
        value = float(token)
        need(math.isfinite(value), 'Finite represented JSON number')
        return value
    def nonfinite(_token):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw,object_pairs_hook=pairs,parse_float=number,parse_constant=nonfinite)


def stamp(info):
    return tuple(getattr(info,key) for key in ('st_dev','st_ino','st_mode','st_nlink',
        'st_size','st_mtime_ns','st_ctime_ns'))


def read_original(path, cap):
    path = Path(path).absolute()
    need(path.resolve() == path, 'Canonical original path without symlink parents')
    info = path.lstat()
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 <= info.st_size <= cap,
         'Bounded single-link regular original')
    fd = os.open(path,os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        need(stamp(os.fstat(stream.fileno())) == stamp(info), 'Opened original identity')
        raw = stream.read(cap+1)
        need(len(raw) == info.st_size and stamp(os.fstat(stream.fileno())) == stamp(info),
             'Original unchanged during read')
    need(stamp(path.lstat()) == stamp(info), 'Original path unchanged during read')
    return raw,dict(bytes=len(raw),sha256=sha(raw),stat=list(stamp(info)))


def source_admission(expected):
    need(digest(expected), 'Externally fixed driver source-manifest SHA')
    definitions = (
        ('driver',ROOT,'DRIVER_SOURCE_MANIFEST.json',expected,DRIVER_FILES,
         'natural-model-law-driver-source-v1'),
        ('core',ROOT,'SOURCE_MANIFEST.json',CORE_SHA,CORE_FILES,
         'natural-enumerated-model-law-functional-source-v1'),
        ('reader',READER,'NATURAL_AUDIT_SOURCE_MANIFEST.json',READER_SHA,READER_FILES,
         'natural-phase-independent-complete-reader-source-v1'))
    originals,identities,paths,manifests = {},{},{},{}
    for group,root,name,wanted,names,schema in definitions:
        raw,item = read_original(root/name,65536)
        need(item['sha256'] == wanted, 'Exact frozen source manifest')
        value = parse(raw)
        need(value['schema'] == schema and set(value['files']) == names, 'Complete frozen source namespace')
        for child in (name,*sorted(names)):
            body,row = (raw,item) if child == name else read_original(root/child,262144)
            if child != name:
                need(value['files'][child] == dict(bytes=len(body),sha256=sha(body)), 'Every frozen source byte')
            key = group+'/'+child
            originals[key],identities[key],paths[key] = body,row,root/child
        manifests[group] = value
    need(sum(map(len,originals.values())) <= 2*1024**2, 'Bounded complete source snapshots')
    return originals,identities,paths,manifests


def source_postcheck(paths, expected):
    result = {}
    for key,path in paths.items():
        _raw,row = read_original(path,262144)
        result[key] = row
    need(result == expected, 'All driver/core/reader sources unchanged throughout postprocessing')
    return result


def load_pinned(name, path, raw):
    """Execute only the already hashed stdlib reader/adapter source, never pyc."""
    if name in sys.modules:
        module = sys.modules[name]
        need(Path(module.__file__).resolve() == path.resolve(), 'No alternate module origin')
        return module
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw,str(path),'exec'),module.__dict__)
    return module


class PrivateOutput:
    """Create-only files; a failed prefix remains intact and is never resumed."""
    def __init__(self, path, inputs):
        self.root = Path(path).absolute()
        need(self.root.resolve() == self.root and not self.root.exists(), 'New canonical private output directory')
        need(not self.root.is_relative_to(ROOT) and not self.root.is_relative_to(READER),
             'Output must be outside immutable source directories')
        need(all(not Path(value).absolute().is_relative_to(self.root) for value in inputs),
             'Original inputs cannot reside under the new output')
        self.root.mkdir(parents=True,mode=0o700,exist_ok=False)
        self.files,self.total = {},0

    def write(self, name, raw, cap=1048576):
        need(type(raw) is bytes and len(raw) <= cap and type(name) is str and name.isascii()
             and len(name) <= 160 and not name.startswith('/') and '\\' not in name
             and all(part not in ('','.','..') for part in name.split('/')),
             'Bounded safe private output')
        need(self.total+len(raw) <= 128*1024**2 and len(self.files) < 192, 'Complete private output cap')
        path = self.root/name
        path.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
        need(path.parent.resolve() == path.parent, 'Private output parent identity')
        fd = os.open(path,os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        self.files[name] = dict(bytes=len(raw),sha256=sha(raw))
        self.total += len(raw)
        return dict(name=name,**self.files[name])

    def json(self, name, value, cap=1048576):
        return self.write(name,canonical(value),cap)

    def finish(self):
        for name,item in self.files.items():
            _raw,observed = read_original(self.root/name,item['bytes'])
            need({k:observed[k] for k in ('bytes','sha256')} == item, 'Every private result remains complete')
        self.json('OUTPUT_MANIFEST.json',dict(schema='natural-model-law-driver-output-files-v1',
            files=dict(self.files),bytes_before_manifest=self.total,
            create_only=True,private_originals=True))
