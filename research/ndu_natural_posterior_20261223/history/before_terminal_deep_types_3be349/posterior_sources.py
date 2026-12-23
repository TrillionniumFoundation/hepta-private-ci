"""Admit the frozen standard-library occurrence-law implementation, never ML."""
import hashlib
import json
from pathlib import Path
import stat
import sys
import types

CORE_ROOT=Path(__file__).resolve().parent.parent/'ndu_natural_model_law_20261223'
CORE_MANIFEST_SHA='5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0'
CORE_FILES={'typed_law.py','natural_tree_adapter.py','qualify_model_law.py','PROTOCOL.json'}


def need(value, message):
    if not value:
        raise ValueError(message)


def read(path, cap=262144):
    before=path.lstat()
    need(path.resolve()==path and stat.S_ISREG(before.st_mode) and before.st_nlink==1
         and 0<before.st_size<=cap,'Bounded canonical regular frozen source')
    raw=path.read_bytes()
    after=path.lstat()
    fields=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
    need(len(raw)==before.st_size and tuple(getattr(before,k) for k in fields)
         ==tuple(getattr(after,k) for k in fields),'Frozen source stable throughout read')
    return raw


def source_words():
    raw=read(CORE_ROOT/'SOURCE_MANIFEST.json',65536)
    need(hashlib.sha256(raw).hexdigest()==CORE_MANIFEST_SHA,'Exact frozen occurrence-law manifest')
    manifest=json.loads(raw)
    need(set(manifest['files'])==CORE_FILES,'Complete frozen occurrence-law namespace')
    words={'SOURCE_MANIFEST.json':raw}
    for name,item in manifest['files'].items():
        body=read(CORE_ROOT/name)
        need(item==dict(bytes=len(body),sha256=hashlib.sha256(body).hexdigest()),'Frozen core source identity')
        words[name]=body
    return words


def load(name, body):
    path=CORE_ROOT/(name+'.py')
    digest=hashlib.sha256(body).hexdigest()
    if name in sys.modules:
        module=sys.modules[name]
        need(Path(module.__file__).resolve()==path and getattr(module,'_posterior_source_sha256',None)==digest,
             'Use a fresh process or the same source-admitted core module')
        return module
    module=types.ModuleType(name)
    module.__file__=str(path)
    sys.modules[name]=module
    try:
        exec(compile(body,str(path),'exec'),module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    module._posterior_source_sha256=digest
    return module


_words=source_words()
typed=load('typed_law',_words['typed_law.py'])
adapter=load('natural_tree_adapter',_words['natural_tree_adapter.py'])
CORE_IDENTITIES=tuple((name,len(raw),hashlib.sha256(raw).hexdigest()) for name,raw in sorted(_words.items()))
del _words


def core_postcheck():
    actual=tuple((name,len(raw),hashlib.sha256(raw).hexdigest()) for name,raw in sorted(source_words().items()))
    need(actual==CORE_IDENTITIES,'Frozen source words remain unchanged')
    return actual
