"""Approved metadata preparation only. Never imports a candidate module."""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
import zipfile

ROOT=Path('/home/qian-qi/work/ndu-retained-reference-rational-29c21622-20261226-v1')
PACKET_BYTES=98158
PACKET_SHA='54fa4f0675aa62308f0534567159a58c7c03c9a37e1857739bfc3f2528b4e43c'
SOURCE_SHA='08308fb22d0577ce081135e5f7ffbcd0c1340f9ec64de521edc9942833a627cb'
PYTHON_SHA='52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'
CAP=4<<20

def require(ok,message):
    if not ok: raise ValueError(message)

def identity(raw):
    return {'bytes':len(raw),'sha256':sha256(raw).hexdigest()}

def dump(x):
    return (json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()

def read(path,cap=CAP):
    require(not path.is_symlink(),'No file symlink')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        require(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,'Bounded single-link regular file')
        chunks=[];size=0
        while size<=cap:
            part=os.read(fd,min(65536,cap+1-size))
            if not part:break
            chunks.append(part);size+=len(part)
        b=os.fstat(fd)
    finally:os.close(fd)
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    raw=b''.join(chunks)
    require(token(a)==token(b) and len(raw)==a.st_size,'Stable whole read')
    return raw

def put(path,raw):
    require(len(raw)<=CAP,'Bounded metadata/source write')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        pos=0
        while pos<len(raw):
            n=os.write(fd,raw[pos:])
            if n<=0:raise OSError('Nonprogressing metadata write')
            pos+=n
        os.fsync(fd)
    finally:os.close(fd)
    require(read(path)==raw,'Complete exact write readback')
    return {'path':str(path),**identity(raw)}

def check():
    require(time.monotonic()<deadline,'Fixed45s source-only cooperative deadline')

require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,'-I -S -B')
raw=_input['packet_raw'].encode('utf-8')
require(len(raw)==PACKET_BYTES and sha256(raw).hexdigest()==PACKET_SHA,'Exact frozen packet bytes')
packet=json.loads(raw)
require(packet['root']==str(ROOT) and packet['source_directory']=='source' and
        packet['source_manifest_sha256']==SOURCE_SHA,'Frozen target and source identity')
files={name:text.encode('utf-8') for name,text in packet['source_files'].items()}
require(len(files)==12 and all('/' not in n and n not in ('.','..') for n in files),'Exactly12 flat source members')
require(sha256(files['SOURCE_MANIFEST.json']).hexdigest()==SOURCE_SHA,'Actual source manifest')
mf=json.loads(files['SOURCE_MANIFEST.json'])
expected={x['path']:{'bytes':x['bytes'],'sha256':x['sha256']} for x in mf['members']}
require(len(expected)==11 and set(expected)==set(files)-{'SOURCE_MANIFEST.json'},'Complete12-member closure')
require(all(identity(files[n])==pin for n,pin in expected.items()),'Every packet source byte identity')
python=Path(sys.executable).resolve()
require(identity(read(python,32<<20))['sha256']==PYTHON_SHA,'Existing frozen ROG interpreter')
require(ROOT.parent.is_dir() and not ROOT.parent.is_symlink() and not ROOT.exists(),'New root must be absent; no overwrite')
resource.setrlimit(resource.RLIMIT_CPU,(45,50))
resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(CAP,CAP))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.umask(0o077)
ROOT.mkdir(mode=0o700)
source=ROOT/'source';source.mkdir(mode=0o700)
prep=ROOT/'preparation_v1';prep.mkdir(mode=0o700)
deadline=time.monotonic()+45
primary=None;errors=[];report=None
written={};compiled=[];archive=None
try:
    put(ROOT/'SOURCE_PACKET.original.json',raw)
    put(prep/'INPUT.original.json',_raw_input)
    put(prep/'PROGRAM.original.py',_input['program'].encode('utf-8'))
    put(prep/'REQUEST_METADATA.json',dump(_input['request_metadata']))
    put(prep/'SOURCE_BEFORE.json',dump({'source_manifest_sha256':SOURCE_SHA,
        'members':{n:identity(r) for n,r in files.items()},'all_target_members_absent':True}))
    for name,body in sorted(files.items()):
        check();written[name]=put(source/name,body)
    for name,body in sorted(files.items()):
        check()
        if name.endswith('.py'):
            tree=ast.parse(body,filename=str(source/name))
            compile(tree,str(source/name),'exec',dont_inherit=True)
            compiled.append(name)
        elif name.endswith('.json'):
            json.loads(body)
    require(len(compiled)==7,'Exactly7 Python AST/compile-only')
    require({p.name for p in source.iterdir()}==set(files),'Exact host source membership')
    after={name:identity(read(source/name)) for name in files}
    require(after=={name:identity(body) for name,body in files.items()},'All12 source-after bytes unchanged')
    put(prep/'SOURCE_AFTER.json',dump({'passed':True,'source_manifest_sha256':SOURCE_SHA,'members':after}))
    check()
    report={'schema':'ndu.saved-reference.rational-rog-static.v1','passed':True,
        'packet':{'path':str(ROOT/'SOURCE_PACKET.original.json'),**identity(raw)},
        'source_manifest_sha256':SOURCE_SHA,'source_members':written,
        'ast_compile_only':compiled,'source_after_all_equal':True,
        'python':{'path':str(python),'sha256':PYTHON_SHA,'version':sys.version},
        'candidate_imports':0,'pure18_runs':0,'four_tree_runs':0,'new_scalar_checks':0,
        'native_model_encoder_codec_targets':0}
    put(prep/'STATIC_REPORT.json',dump(report))
except BaseException as error:
    primary={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    try:put(prep/'FAILURE.json',dump(primary))
    except BaseException as second:errors.append({'stage':'failure_record','error':repr(second)})
finally:
    process={'passed':primary is None and report is not None,'error':primary,'finalization_errors':list(errors),
        'written_member_count':len(written),'AST_compile_only_count':len(compiled),
        'source_manifest_sha256':SOURCE_SHA,'scientific_execution_count':0,'automatic_retry':False}
    try:
        put(prep/'PROCESS.json',dump(process))
        rows={p.relative_to(ROOT).as_posix():identity(read(p)) for p in sorted(ROOT.rglob('*')) if p.is_file()}
        put(prep/'FILE_MANIFEST.json',dump({'members':rows,'inventory_errors':[]}))
        rows['preparation_v1/FILE_MANIFEST.json']=identity(read(prep/'FILE_MANIFEST.json'))
        target=ROOT/'SOURCE_PREPARATION.original.zip'
        with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_STORED) as z:
            for name in sorted(rows):z.write(ROOT/name,name)
        with target.open('rb') as h:os.fsync(h.fileno())
        body=read(target)
        with zipfile.ZipFile(target) as z:
            require(len(z.infolist())==len(rows) and set(z.namelist())==set(rows),'Exact full static archive membership')
            for name,pin in rows.items():require(identity(z.read(name))==pin,'Every archive member SHA/CRC/EOF')
        archive={'path':str(target),**identity(body),'members':len(rows),'full_member_SHA_CRC_EOF':True}
    except BaseException as error:errors.append({'stage':'archive','error':repr(error)})
    handoff={'passed':primary is None and report is not None and not errors,'source_manifest_sha256':SOURCE_SHA,
        'source_packet':{'path':str(ROOT/'SOURCE_PACKET.original.json'),**identity(raw)},
        'static_report':str(prep/'STATIC_REPORT.json'),'process':process,
        'archive':archive,'source_files':written,'finalization_errors':errors,
        'normal_controls':'Authoritative process START/status/fullstreams are retained separately by the caller',
        'scientific_execution_count':0}
    try:put(ROOT/'STATIC_HANDOFF.json',dump(handoff))
    except BaseException as error:errors.append({'stage':'handoff','error':repr(error)})
    print(json.dumps({'passed':handoff['passed'] and not errors,'root':str(ROOT),'archive':archive,
                      'AST_compile_only':len(compiled),'scientific_execution_count':0,'errors':errors},sort_keys=True),flush=True)
raise SystemExit(0 if handoff['passed'] and not errors else 1)
