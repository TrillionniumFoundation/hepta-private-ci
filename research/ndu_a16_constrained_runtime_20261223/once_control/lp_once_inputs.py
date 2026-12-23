"""Explicit static source-plan port for the one prospective constrained LP qualifier."""
import hashlib
import json
import os
from pathlib import Path
import stat

CANDIDATE = 'ndu_natural_proposal_portfolio_20261223'
A16_ADAPTER_SHA = 'bb557c6ff97394998647c44324e3f22f744a858cfcba8a8869d33d46ba778b6a'
NEW_SHA = 'b987f3119531de3bd367c521a052a15241ef7a47f3a80f96c777aecf843b2ba5'
RUNTIME = 'ndu_a16_constrained_runtime_20261223'
A16_SHA = 'a16b06ca0ba67cc910f9ecce53900856752560775a28b5c2a59d0fa63b5a1550'
B86_SHA = 'b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
BASES = {'ndu_natural_model_law_20261223':'5eb39b93ad50763872155fff4e702c4c944e817891ce225bd6c35644d48323b0',
         'ndu_natural_posterior_20261223':'a237258c11ed076f763fd7d7c4f9337f91e1bc2308d42732b33ab512caffe889',
         'ndu_natural_portfolio_solver_20261223':'6f921f0f1d170624c78c9ea7a31f205c6b83332aa85b06aafd08ac52b4ef020b'}
STAMP = ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')


def need(value,message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()


def parse(raw):
    def pairs(rows):
        result = {}
        for key,value in rows:
            need(key not in result,'Unique metadata field')
            result[key] = value
        return result
    def nonfinite(_value):
        raise ValueError('Nonfinite control metadata')
    return json.loads(raw,object_pairs_hook=pairs,parse_float=nonfinite,parse_constant=nonfinite)


def read(path,cap=262144):
    path = Path(path).absolute()
    need(path.resolve()==path,'Canonical source/original path')
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
         'Bounded single-link regular original')
    stamp = tuple(getattr(before,key) for key in STAMP)
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        need(tuple(getattr(os.fstat(stream.fileno()),key) for key in STAMP)==stamp,'Opened inode')
        raw = stream.read(cap+1)
        need(tuple(getattr(os.fstat(stream.fileno()),key) for key in STAMP)==stamp,'Unchanged opened source')
    need(len(raw)==before.st_size and tuple(getattr(path.lstat(),key) for key in STAMP)==stamp,
         'Complete source unchanged during read')
    return raw,dict(**identity(raw),stat=list(stamp))


def put(root,name,raw):
    need(type(raw) is bytes and type(name) is str and not name.startswith('/')
         and '\\' not in name and all(p not in ('','.','..') for p in name.split('/')),
         'Create-only bounded relative retained name')
    path = root/name
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    need(path.parent.resolve()==path.parent,'No output symlink parent')
    fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        need(stream.write(raw)==len(raw),'Complete original write')
        stream.flush();os.fsync(stream.fileno())
    need(read(path,max(len(raw),1))[0]==raw,'Retained original readback')
    return dict(name=name,**identity(raw))


def a16_source_plan(research):
    research = Path(research).absolute()
    need(research.resolve()==research and research.is_dir(),'Canonical original research source tree')
    words,observed = {},{}
    def add(name,expected=None):
        raw,row = read(research/name)
        need(name not in words and (expected is None or identity(raw)==expected),'Unique fixed source word')
        words[name],observed[name] = raw,row
        return raw
    def manifest(directory,filename,sha):
        raw = add(directory+'/'+filename)
        need(identity(raw)['sha256']==sha,'Externally fixed complete source manifest')
        return parse(raw)
    current = manifest(CANDIDATE,'SOURCE_MANIFEST.json',A16_ADAPTER_SHA)
    need(current['schema']=='a16-proposal-portfolio-source-v1' and len(current['files'])==29,
         'Exact new29-file candidate')
    for name,expected in current['files'].items():
        add(CANDIDATE+'/'+name,expected)
    mapping = parse(words[CANDIDATE+'/PORTING_MAP.json'])
    need(mapping['base_manifests']==BASES and len(mapping['files'])==7,'Explicit seven old/new ports')
    manifests = {d:manifest(d,'SOURCE_MANIFEST.json',sha) for d,sha in BASES.items()}
    for name,row in mapping['files'].items():
        old_path = row['old_path']
        need(old_path.startswith('research/'),'Explicit original repository relative port')
        old_path = old_path[len('research/'):]
        directory,filename = old_path.split('/',1)
        need(directory in BASES and row['old']==manifests[directory]['files'][filename],
             'Old port belongs to the fixed original source closure')
        add(old_path,row['old'])
    directory = 'ndu_natural_proposal_20261223/audit_v1'
    audit = manifest(directory,'SOURCE_MANIFEST.json',A16_SHA)
    need(audit['schema']=='natural-proposal-independent-auditor-source-v1' and len(audit['files'])==25,
         'All25 frozen a16 reader files')
    for name,expected in audit['files'].items():
        add(directory+'/'+name,expected)
    directory = 'ndu_natural_phase_20261223/audit_v1'
    base = manifest(directory,'NATURAL_AUDIT_SOURCE_MANIFEST.json',B86_SHA)
    need(len(base['files'])==11,'All11 unchanged b86 helper sources')
    for name,expected in base['files'].items():
        add(directory+'/'+name,expected)
    raw = add(directory+'/COMPLETE_READER_PROTOCOL.json')
    need(identity(raw)['sha256']==base['protocol']['sha256'],'Original complete reader protocol')
    add('ndu_natural_model_law_20261223/law_driver_io.py',
        dict(bytes=9726,sha256='7f2f481361e932c864e7086728c5919b686644f338c40d899d7b35f6fa201757'))
    add(directory+'/qualify_codec_tree.py',
        dict(bytes=14054,sha256='dfc6cce19345be9d8041cac270210daeee0910ebdeb3690e1435d90474473d2f'))
    need(len(words)==81 and sum(map(len,words.values()))<=4*1024**2,'Complete81-source fixed finite stage')
    return words,observed


def recheck(research,words,before,root):
    after,errors = {},[]
    for name,old in words.items():
        try:
            raw,after[name] = read(research/name)
            if raw!=old:
                put(root,'changed_original_sources/'+name,raw)
            need(raw==old and after[name]==before[name],'Original source words and inode observation unchanged')
        except BaseException as error:
            errors.append(error)
    try:
        put(root,'ORIGINAL_SOURCE_IDENTITIES_AFTER.json',canonical(after))
    except BaseException as error:
        errors.append(error)
    if errors:
        raise BaseExceptionGroup('All original source postcheck failures',errors)
    return after

def source_plan(research):
    research = Path(research).absolute()
    words, observed = a16_source_plan(research)
    def add(name, expected=None):
        need(type(name) is str and not name.startswith('/') and chr(92) not in name
             and all(p not in ('','.','..') for p in name.split('/')), 'Canonical source member')
        raw,row = read(research/name)
        need(expected is None or identity(raw)==expected, 'Every added source byte fixed')
        if name in words:
            need(raw==words[name] and row==observed[name], 'Shared dependency has one exact file')
        else:
            words[name],observed[name]=raw,row
        return raw
    manifest_raw=add(RUNTIME+'/SOURCE_MANIFEST.json')
    need(identity(manifest_raw)['sha256']==NEW_SHA, 'Frozen b987 runtime source')
    manifest=parse(manifest_raw)
    need(manifest['schema']=='a16-constrained-LP-runtime-source-v1'
         and len(manifest['files'])==12, 'Complete twelve-source runtime')
    for name,item in manifest['files'].items():
        add(RUNTIME+'/'+name,item)
    binding=parse(words[RUNTIME+'/SOURCE_BINDINGS.json'])
    need(binding['schema']=='a16-constrained-LP-inherited-bindings-v1'
         and binding['a16_manifest_sha256']==A16_ADAPTER_SHA
         and binding['generic_manifest_sha256']=='535294e87ee814252c3c6ad76074cb521de6e68a20dac0b017beef31d8b3e0c0'
         and binding['typed_port_manifest_sha256']=='da008411f2c5c41e954a8566be897cc1186d096d6c219878d833850b04613a0c'
         and len(binding['files'])==23, 'Exact complete inherited dependency binding')
    for name,item in binding['files'].items():
        add(name,item)
    need(len(words)==114 and sum(map(len,words.values()))==978865,
         'Complete fixed physical source workspace:114 files/978865 bytes')
    return words,observed
