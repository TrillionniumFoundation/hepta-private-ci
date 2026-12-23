"""Pinned stdlib-only sources; the posterior owns the first core import."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

ROOT=Path(__file__).resolve().parent
POSTERIOR=ROOT.parent/'ndu_natural_posterior_20261223'
BINDING=ROOT.parent/'ndu_natural_model_law_20261223'
READER=ROOT.parent/'ndu_natural_phase_20261223'/'audit_v1'
POSTERIOR_SHA='a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889'
BINDING_SHA='3ca1686a56204e658c8b02fb107e9044e23c9510d0926e1ae153de459f163369'
CORE_SHA='5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0'
READER_SHA='b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
IO_SHA='7f2f481361e932c864e7086728c5919b686644f338c40d899d7b35f6fa201757'
OWN_FILES={'posterior_driver_sources.py','posterior_driver.py','posterior_driver_gate.py',
           'qualify_posterior_driver.py','DRIVER_PROTOCOL.json','README_ZH.md'}
POSTERIOR_FILES={'posterior_sources.py','posterior_types.py','posterior_constructor.py',
    'posterior_fixture.py','qualification_io.py','qualify_posterior.py','qualify_terminal_types.py',
    'PROTOCOL.json','README_ZH.md'}
BINDING_FILES={'law_driver.py','law_driver_io.py','qualify_law_driver.py',
               'qualify_driver_finalization.py','DRIVER_PROTOCOL.json'}
CORE_FILES={'typed_law.py','natural_tree_adapter.py','qualify_model_law.py','PROTOCOL.json'}
READER_FILES={'audit_natural.py','audit_bundle.py','audit_execution.py','audit_schedule.py',
    'audit_bank.py','audit_state.py','audit_batches.py','audit_codec.py','audit_tree.py',
    'audit_interval.py','audit_oracle.py'}


def need(condition,message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return type(value) is str and len(value)==64 and all(c in '0123456789abcdef' for c in value)


def stamp(info):
    return tuple(getattr(info,k) for k in ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))


def read_file(path,cap=262144):
    path=Path(path).absolute()
    need(path.resolve()==path,'Canonical source or original path')
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,'Bounded regular single-link file')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(before),'Opened exact original')
        raw=stream.read(cap+1)
        need(len(raw)==before.st_size and stamp(os.fstat(stream.fileno()))==stamp(before),'Stable original bytes')
    need(stamp(path.lstat())==stamp(before),'Stable original path')
    return raw,dict(bytes=len(raw),sha256=sha(raw),stat=list(stamp(before)))


def load_module(name,path,raw):
    expected=sha(raw)
    if name in sys.modules:
        module=sys.modules[name]
        need(Path(module.__file__).resolve()==path and getattr(module,'_posterior_driver_sha256',None)==expected,
             'Fresh process or exactly the same admitted stdlib module')
        return module
    module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module
    try:
        exec(compile(raw,str(path),'exec'),module.__dict__)
    except BaseException:
        del sys.modules[name]
        raise
    module._posterior_driver_sha256=expected
    return module


def bootstrap_io():
    """Admit the unchanged retainer before own-source failure can create a prefix."""
    manifest,identity=read_file(BINDING/'DRIVER_SOURCE_MANIFEST.json',65536)
    need(identity['sha256']==BINDING_SHA,'Fixed complete binding-driver manifest')
    raw,item=read_file(BINDING/'law_driver_io.py')
    need(item['sha256']==IO_SHA and json.loads(manifest)['files']['law_driver_io.py']
         ==dict(bytes=len(raw),sha256=sha(raw)),'Fixed create-only retainer source')
    module=load_module('law_driver_io',BINDING/'law_driver_io.py',raw)
    return module,{'law_driver_io.py':raw,'DRIVER_SOURCE_MANIFEST.json':manifest}


def admit(expected):
    need(digest(expected),'Externally pinned new driver manifest')
    definitions=(
        ('driver',ROOT,'SOURCE_MANIFEST.json',expected,OWN_FILES,'natural-posterior-original-driver-source-v1'),
        ('posterior',POSTERIOR,'SOURCE_MANIFEST.json',POSTERIOR_SHA,POSTERIOR_FILES,'natural-observable-posterior-source-manifest-v1'),
        ('binding',BINDING,'DRIVER_SOURCE_MANIFEST.json',BINDING_SHA,BINDING_FILES,'natural-model-law-driver-source-v1'),
        ('core',BINDING,'SOURCE_MANIFEST.json',CORE_SHA,CORE_FILES,'natural-enumerated-model-law-functional-source-v1'),
        ('reader',READER,'NATURAL_AUDIT_SOURCE_MANIFEST.json',READER_SHA,READER_FILES,'natural-phase-independent-complete-reader-source-v1'))
    words,identities,paths,manifests={},{},{},{}
    for group,root,name,wanted,names,schema in definitions:
        raw,item=read_file(root/name,65536)
        need(item['sha256']==wanted,'Exact frozen component manifest')
        value=json.loads(raw)
        need(value['schema']==schema and set(value['files'])==names,'Complete frozen component namespace')
        for child in (name,*sorted(names)):
            body,row=(raw,item) if child==name else read_file(root/child)
            if child!=name:
                need(value['files'][child]==dict(bytes=len(body),sha256=sha(body)),'Every frozen source byte')
            key=group+'/'+child;words[key],identities[key],paths[key]=body,row,root/child
        manifests[group]=value
    need(len(words)==40 and sum(map(len,words.values()))<=2*1024**2,'Bounded complete five-component source snapshot')
    return words,identities,paths,manifests


def postcheck(paths,expected):
    after={key:read_file(path)[1] for key,path in paths.items()}
    need(after==expected,'Every admitted source remains byte/stat identical')
    return after


def activate(words):
    # No binding-driver run/source-loader call: these would use another core
    # import path. The a237 loader exclusively establishes typed class identity.
    source=load_module('posterior_sources',POSTERIOR/'posterior_sources.py',words['posterior/posterior_sources.py'])
    types_module=load_module('posterior_types',POSTERIOR/'posterior_types.py',words['posterior/posterior_types.py'])
    constructor=load_module('posterior_constructor',POSTERIOR/'posterior_constructor.py',words['posterior/posterior_constructor.py'])
    io_module=load_module('law_driver_io',BINDING/'law_driver_io.py',words['binding/law_driver_io.py'])
    binding=load_module('law_driver',BINDING/'law_driver.py',words['binding/law_driver.py'])
    reader=load_module('audit_bundle',READER/'audit_bundle.py',words['reader/audit_bundle.py'])
    need(source.typed is sys.modules['typed_law'] and source.adapter is sys.modules['natural_tree_adapter']
         and constructor.typed is source.typed and types_module.typed is source.typed,'One exact admitted core type instance')
    return dict(source=source,types=types_module,constructor=constructor,io=io_module,binding=binding,reader=reader)
