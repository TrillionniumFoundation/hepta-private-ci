"""Pinned stdlib-only loader for the NEW fixed-checkpoint eval reader."""
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import types

ROOT=Path(__file__).resolve().parent
DEPENDENCY_BINDINGS_SHA='3fa8546f780ebb8f242eb09ca73c77d360c657709c9e0c08d922b75d113f254c'
OLD_READER_SHA='b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
IO_SHA='7f2f481361e932c864e7086728c5919b686644f338c40d899d7b35f6fa201757'
FORBIDDEN=('torch','numpy','scipy','mpmath','neural_media_model','neural_media_tree','neural_media_codecs')


def need(ok,message):
    if not ok:raise ValueError(message)


def sha(raw):return hashlib.sha256(raw).hexdigest()


def digest(value):
    return type(value) is str and len(value)==64 and all(c in '0123456789abcdef' for c in value)


def parse(raw):
    def pairs(values):
        out={}
        for key,value in values:
            need(key not in out,'Duplicate JSON key');out[key]=value
        return out
    def number(token):
        value=float(token);need(math.isfinite(value),'Finite JSON number');return value
    def invalid(_):raise ValueError('Nonfinite JSON constant')
    need(type(raw) is bytes and len(raw)<=4*1024**2,'Bounded JSON original')
    return json.loads(raw,object_pairs_hook=pairs,parse_float=number,parse_constant=invalid)


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def stamp(value):
    return [getattr(value,k) for k in ('st_dev','st_ino','st_mode','st_nlink',
            'st_size','st_mtime_ns','st_ctime_ns')]


def read(path,cap):
    path=Path(path).absolute()
    need(path.resolve()==path,'Canonical immutable original path')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
         'Bounded single-link regular original')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        need(stamp(os.fstat(fd))==stamp(before),'Opened original identity')
        raw=f.read(cap+1)
        need(len(raw)==before.st_size and stamp(os.fstat(fd))==stamp(before),'Original changed during read')
    need(stamp(path.lstat())==stamp(before),'Original path changed during read')
    return raw,dict(bytes=len(raw),sha256=sha(raw),stat=stamp(before))


def safe_relative(name):
    need(type(name) is str and name.isascii() and 0<len(name)<=128
         and not name.startswith('/') and '\\' not in name
         and all(p not in ('','.','..') for p in name.split('/')),'Bounded relative source name')
    return name


def no_ml():
    need(not any(n==p or n.startswith(p+'.') for n in sys.modules for p in FORBIDDEN),
         'No ML or producer modules in this independent reader')


def admit(expected):
    no_ml();need(digest(expected),'Externally fixed new reader manifest SHA')
    manifest_raw,manifest_item=read(ROOT/'SOURCE_MANIFEST.json',65536)
    need(sha(manifest_raw)==expected,'Exact new reader source-manifest bytes')
    manifest=parse(manifest_raw)
    need(set(manifest)=={'schema','files','protocol_sha256','frozen_dependency_bindings_sha256'}
         and manifest['schema']=='fixed-checkpoint-eval-independent-reader-source-v1'
         and manifest['frozen_dependency_bindings_sha256']==DEPENDENCY_BINDINGS_SHA,
         'New reader source contract, not an old b86/a16 completion')
    rows=manifest['files']
    need(type(rows) is dict and 20<=len(rows)<=64,'Complete bounded source set')
    originals={'SOURCE_MANIFEST.json':manifest_raw}
    identities={'SOURCE_MANIFEST.json':manifest_item}
    paths={'SOURCE_MANIFEST.json':ROOT/'SOURCE_MANIFEST.json'}
    for name,row in sorted(rows.items()):
        safe_relative(name)
        need(type(row) is dict and set(row)=={'bytes','sha256'} and type(row['bytes']) is int
             and 0<row['bytes']<=262144 and digest(row['sha256']),'Complete source descriptor')
        raw,item=read(ROOT/name,262144)
        need({k:item[k] for k in ('bytes','sha256')}==row,'Every pinned source byte')
        if name.endswith('.py'):ast.parse(raw,filename=name)
        originals[name],identities[name],paths[name]=raw,item,ROOT/name
    need(sum(map(len,originals.values()))<=2*1024**2,'Complete source copy budget')
    need(sha(originals['PROTOCOL.json'])==manifest['protocol_sha256']
         and sha(originals['FROZEN_SOURCE_BINDINGS.json'])==DEPENDENCY_BINDINGS_SHA,
         'Frozen new protocol and dependency-copy receipt')
    bindings=parse(originals['FROZEN_SOURCE_BINDINGS.json'])
    need(bindings['schema']=='fixed-eval-reader-frozen-dependency-copy-v1'
         and bindings['source_files']==17 and len(bindings['files'])==17,'Complete17 frozen dependencies')
    for name,row in bindings['files'].items():
        need(name in originals and row['bytes']==len(originals[name])
             and row['sha256']==sha(originals[name]),'Unchanged dependency bytes')
    need(sha(originals['frozen/b86/NATURAL_AUDIT_SOURCE_MANIFEST.json'])==OLD_READER_SHA
         and sha(originals['frozen/io/law_driver_io.py'])==IO_SHA,'Exact reusable pure helpers')
    return dict(manifest=manifest,manifest_sha256=expected,originals=originals,
                identities=identities,paths=paths)


def load_one(name,key,admission):
    raw,path=admission['originals'][key],admission['paths'][key]
    existing=sys.modules.get(name)
    if existing is not None:
        need(getattr(existing,'__file__',None)==str(path)
             and getattr(existing,'__frozen_source_sha256__',None)==sha(raw),
             'No alternate or mutated module instance: '+name)
        return existing
    module=types.ModuleType(name);module.__file__=str(path)
    module.__frozen_source_sha256__=sha(raw);sys.modules[name]=module
    exec(compile(raw,str(path),'exec'),module.__dict__)
    no_ml()
    return module


def activate(admission):
    no_ml()
    modules={}
    for name in ('audit_bundle','audit_codec','audit_interval','audit_tree','audit_batches',
                 'audit_bank','audit_state','audit_execution'):
        modules[name]=load_one(name,'frozen/b86/'+name+'.py',admission)
    modules['io']=load_one('_fixed_eval_private_io','frozen/io/law_driver_io.py',admission)
    for name in ('eval_common','eval_bank','eval_binding','eval_checkpoints','eval_execution',
                 'eval_metrics','eval_pairing','eval_schedule','eval_inputs','eval_output','eval_audit','eval_gate'):
        modules[name]=load_one(name,name+'.py',admission)
    return modules


def postcheck(admission,observed=None):
    observed={} if observed is None else observed
    for name,path in admission['paths'].items():
        _raw,observed[name]=read(path,262144)
    need(observed==admission['identities'],'Every source original and stat unchanged')
    no_ml()
    return observed
