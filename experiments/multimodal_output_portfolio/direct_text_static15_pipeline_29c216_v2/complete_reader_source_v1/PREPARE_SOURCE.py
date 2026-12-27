"""Create-only installation of an independent readonly reader; AST only."""
from pathlib import Path, PurePosixPath
import ast
import base64
import hashlib
import io
import json
import os
import re
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-direct-text-static15-readonly-29c21622-v1')
SOURCE_SHA = '74871c64fc660ce511e6358d6e7cd29a819c48b37294ea579c9064deaacd2c2b'
BUNDLE_PIN = {'bytes': 56083, 'sha256': '29fa2ae21dd80482a6de070544b58ac8ad708e745b47c3cdf5e9d5330a2edcf6'}
EXPECTED = {'ACTUAL_BINDING.json': {'bytes': 5170, 'sha256': '441afcc4d9f9f84ce016ed394a661675258adc19b8cea4c26e5527197ee37d79'}, 'inputs/NORMAL_LOGS.original.json': {'bytes': 2635, 'sha256': '0ff0d67687c440f9ae5d788430bb194ba0a2867dd5186cd30b68833d86454748'}, 'inputs/NORMAL_REQUEST.original.json': {'bytes': 1000, 'sha256': '40d298cf59e326ea11b248aadfcfbd1abff1f6d20f470f4ec43617b6c21b558f'}, 'inputs/NORMAL_START.original.json': {'bytes': 1982, 'sha256': '6f939fab148b43e5f00c000a253f7cc92787f7b7b1df4030b1a67a5ce838ce30'}, 'inputs/NORMAL_STATUS.original.json': {'bytes': 1010, 'sha256': '7ab261f00e7bf1b90dbc75127d7cdd4ccc2c38d32fa558b212d222e3fad5edf3'}, 'inputs/ROOT_ACTUAL_AUTHORIZATION.json': {'bytes': 1226, 'sha256': '52ac02916bf6b00ba371488f5928d8c52283670ad751e209d84ea364d30ce5d8'}, 'inputs/ROOT_ACTUAL_PUBLICATION.json': {'bytes': 394, 'sha256': '26ff292475ea0f8d5992d6ecdd137cc0b9dab43d0faa84c1ce2033c81cb86931'}, 'source/CLASS_REGISTRY.json': {'bytes': 7251, 'sha256': '15ae959df045408523aae71c30371df60cde1677215aac0ee4f5c909c4666479'}, 'source/INERT_READER_PROVENANCE.json': {'bytes': 3480, 'sha256': 'b2100060b84f93adf4c2202bb4ebe8d587164acdce7f790cc5cf81bb2dac11bb'}, 'source/ORIGINAL_COUNT_CONTRACT.json': {'bytes': 3991, 'sha256': 'df1e2eb6232442c5d0b695f698a49b3017b5cf307b19d1198f72c07120cdd5bd'}, 'source/ORIGINAL_ENVIRONMENT_LOCK.json': {'bytes': 1655, 'sha256': 'f4dad2ad7e3b1de61b7ce9aef7555621c2d16a2bc007bed6ec3e885c5a4250f1'}, 'source/ORIGINAL_SOURCE_MANIFEST.json': {'bytes': 22999, 'sha256': '833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c'}, 'source/PROTOCOL_ZH.md': {'bytes': 6132, 'sha256': '86f8c6eaf8a1ad88dcb289532fbcc93f91e73057d4099b0025bbb062906a0837'}, 'source/SOURCE_MANIFEST.json': {'bytes': 1879, 'sha256': '74871c64fc660ce511e6358d6e7cd29a819c48b37294ea579c9064deaacd2c2b'}, 'source/audit_io.py': {'bytes': 12772, 'sha256': '945decfd966e169bcf02a5d7a7905faf0d9e0269fc48886f8d50bf0d4372cb16'}, 'source/audit_once.py': {'bytes': 22935, 'sha256': '2b78a6650362467caa7654315fafa99c77b0b22c40e3908e6a2ce02bac20da79'}, 'source/cas_reader.py': {'bytes': 13025, 'sha256': '4b558be3862247879468dd05b0f8f85653d00549fe4ea86dcf2aae2b36a91d10'}, 'source/inert_graph.py': {'bytes': 16926, 'sha256': '255bcec7c654747c81f794b1556494bffbcfad75fdebc3e46c3b3a3f2442f5b8'}, 'source/saved_relations.py': {'bytes': 37093, 'sha256': 'cab0eee5097cc2d5c7b3c5aad52beac9ca5c216c5c93330efc99819ea531fbaa'}}
EXPECTED_PYTHON = 5
START = time.monotonic()


def pin(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def encode(v):
    return (json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)+'\n').encode()


def need(c,s):
    if not c:raise ValueError(s)


def parse(b):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d,'Duplicate metadata key')
            d[k]=v
        return d
    def bad(v):raise ValueError('Nonfinite JSON token')
    return json.loads(b,object_pairs_hook=pairs,parse_constant=bad)


def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def read(p,cap):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
             'Regular bounded single-link installation file')
        parts=[];remaining=before.st_size
        while remaining:
            b=os.read(fd,min(65536,remaining));need(bool(b),'Complete installation file EOF')
            parts.append(b);remaining-=len(b)
        after=os.fstat(fd)
        keys=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_nlink')
        need(not os.read(fd,1) and all(getattr(before,k)==getattr(after,k) for k in keys),
             'Stable installation original')
        return b''.join(parts)
    finally:os.close(fd)


def write(p,b):
    need(type(b)is bytes and len(b)<=4<<20,'Bounded installation output')
    with p.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    syncdir(p.parent)
    need(read(p,4<<20)==b,'Whole installation output readback')
    return pin(b)


def rel(n):
    need(type(n)is str and 0<len(n)<=512 and '\\' not in n and '\x00' not in n,'ZIP relative filename')
    p=PurePosixPath(n)
    need(not p.is_absolute() and str(p)==n and len(p.parts)<=2 and
         all(x not in ('','.','..') for x in n.split('/')),'ZIP namespace')
    need(n=='ACTUAL_BINDING.json' or (len(p.parts)==2 and p.parts[0] in ('source','inputs')),
         'Only source, original controls and fixed binding')


def boundary():
    need(time.monotonic()-START<=45,'Source-only wall boundary')


def timeout(signum,frame):
    raise TimeoutError('Source-only fixed45s boundary')


def snapshot():
    actual={}
    for n,p in EXPECTED.items():
        boundary();body=read(ROOT/n,1<<20);need(pin(body)==p,'Installed source/input changed: '+n)
        actual[n]=pin(body)
    for folder in ('source','inputs'):
        names={folder+'/'+p.name for p in (ROOT/folder).iterdir()}
        need(names=={n for n in EXPECTED if n.startswith(folder+'/')},'Exact installed namespace')
    return actual


def main():
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout)
    signal.setitimer(signal.ITIMER_REAL,45)
    output=None;written=[];checked={};archive=None;error=None;before=None;job=None
    try:
        job=os.environ.get('HEPTA_RUNTIME_JOB_ID')
        need(type(job)is str and re.fullmatch(r'[0-9a-f]+-[0-9a-f]+-[0-9a-f]+',job) is not None,
             'Actual normal identity')
        need(sys.version_info[:2]==(3,14),'Actual Python3.14 AST environment')
        need(ROOT.parent.is_dir() and ROOT.parent.stat().st_uid==os.geteuid(),'Existing owned parent')
        need(all(not p.is_symlink() for p in (ROOT,*ROOT.parents)),'No destination ancestor symlink')
        ROOT.mkdir(mode=0o700,exist_ok=False);syncdir(ROOT.parent)
        output=ROOT/'source_preparation_v1';output.mkdir(mode=0o700,exist_ok=False);syncdir(ROOT)
        wire_raw=sys.stdin.buffer.read((1<<20)+1)
        write(output/'WIRE_REQUEST.original.json',wire_raw)
        need(len(wire_raw)<=1<<20,'One bounded source-only input envelope')
        wire=parse(wire_raw)
        need(set(wire)=={'schema','bundle_base64','preparer_utf8'} and
             wire['schema']=='repo.audit.direct-text.readonly.install-wire.v1','Exact installation wire')
        write(output/'PREPARER.original.py',wire['preparer_utf8'].encode())
        packed=base64.b64decode(wire['bundle_base64'],validate=True)
        need(pin(packed)==BUNDLE_PIN,'Complete immutable source bundle')
        write(output/'SOURCE_BUNDLE.original.zip',packed)
        need(packed[-22:-18]==b'PK\x05\x06' and packed[-2:]==b'\x00\x00','Source ZIP exact EOCD/EOF')
        decoded={};total=0
        with zipfile.ZipFile(io.BytesIO(packed)) as z:
            infos=z.infolist()
            need(len(infos)==len(EXPECTED) and len(set(z.namelist()))==len(infos) and
                 set(z.namelist())==set(EXPECTED) and not z.comment,'Complete source ZIP namespace')
            offsets=set()
            for info in infos:
                boundary();rel(info.filename)
                need(not info.is_dir() and info.header_offset not in offsets and not info.flag_bits&1 and
                     stat.S_IFMT((info.external_attr>>16)&65535) in (0,stat.S_IFREG) and
                     info.compress_type in (0,8) and info.file_size==EXPECTED[info.filename]['bytes']<=1<<20,
                     'Plain complete source ZIP member')
                offsets.add(info.header_offset);total+=info.file_size
                need(total<=2<<20,'Finite complete source bundle bytes')
                with z.open(info) as f:
                    body=f.read(info.file_size+1)
                    need(not f.read(1) and pin(body)==EXPECTED[info.filename],'Member full SHA/CRC/EOF')
                decoded[info.filename]=body
        mfraw=decoded['source/SOURCE_MANIFEST.json'];mf=parse(mfraw)
        need(pin(mfraw)['sha256']==SOURCE_SHA and mf['schema']=='repo.audit.direct-text.readonly.source.v1',
             'Frozen readonly source manifest')
        need({n for n in EXPECTED if n.startswith('source/')}=={'source/SOURCE_MANIFEST.json'}|
             {'source/'+n for n in mf['files']},'Complete source MF membership')
        for n,p in mf['files'].items():need(pin(decoded['source/'+n])==p,'Complete source MF byte identity')
        write(output/'INSTALL_EXPECTED.json',encode(EXPECTED))
        for folder in ('source','inputs'):
            (ROOT/folder).mkdir(mode=0o700,exist_ok=False);syncdir(ROOT)
        for n in sorted(decoded):
            boundary();write(ROOT/n,decoded[n]);written.append(n)
        before=snapshot();write(output/'SOURCE_BEFORE.json',encode(before))
        ast_files=[]
        for n in sorted(decoded):
            boundary();body=read(ROOT/n,1<<20)
            need(pin(body)==EXPECTED[n],'Every exact installed byte')
            checked[n]=pin(body)
            if n.startswith('source/') and n.endswith('.py'):
                tree=ast.parse(body,filename=str(ROOT/n))
                compile(tree,str(ROOT/n),'exec',dont_inherit=True)
                ast_files.append(n)
        need(len(ast_files)==EXPECTED_PYTHON,'Five Python modules AST only')
        after=snapshot();need(after==before,'Original complete source/input posterior')
        write(output/'SOURCE_AFTER.json',encode(after))
        process={'schema':'repo.audit.direct-text.readonly.install-process.v1','passed_before_archive':True,
            'normal_job':job,'source_manifest_sha256':SOURCE_SHA,'bundle':BUNDLE_PIN,
            'files':len(EXPECTED),'AST_compile_only':ast_files,'candidate_imports':0,'readonly_reader_calls':0,
            'science_archives_opened':0,'model_codec_target_native_calls':0,'python':sys.version,
            'wall_seconds':time.monotonic()-START,'no_automatic_retry':True,
            'source_only_not_actual_scientific_readback':True}
        write(output/'PROCESS.json',encode(process))
        members={n:EXPECTED[n] for n in EXPECTED}
        for p in sorted(output.iterdir()):members['source_preparation_v1/'+p.name]=pin(read(p,4<<20))
        write(output/'FILE_MANIFEST.json',encode({'files':members}))
        members['source_preparation_v1/FILE_MANIFEST.json']=pin(read(output/'FILE_MANIFEST.json',1<<20))
        archive_path=ROOT/'SOURCE_PREPARATION.original.zip'
        with archive_path.open('xb') as dest:
            with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for n in sorted(members):boundary();z.write(ROOT/n,n)
            dest.flush();os.fsync(dest.fileno())
        syncdir(ROOT)
        archive=pin(read(archive_path,8<<20))
        with zipfile.ZipFile(archive_path) as z:
            need(len(z.infolist())==len(members) and set(z.namelist())==set(members),
                 'Complete static archive member list')
            for n,p in members.items():
                boundary()
                with z.open(n) as f:
                    body=f.read(p['bytes']+1)
                    need(not f.read(1) and pin(body)==p,'Static archive full SHA/CRC/EOF')
                need(pin(read(ROOT/n,4<<20))==p,'Original installed bytes after packaging')
        need(snapshot()==before,'Full installed input/source after complete archive')
        result={'schema':'repo.audit.direct-text.readonly.install-receipt.v1','passed':True,
            'source_manifest_sha256':SOURCE_SHA,'bundle':BUNDLE_PIN,'files':len(EXPECTED),
            'AST_compile_only':ast_files,'normal_job':job,'archive':archive,'archive_members':len(members),
            'all_member_SHA_CRC_EOF':True,'candidate_imports':0,'readonly_reader_calls':0,
            'model_codec_target_native_calls':0,'source_only_not_actual_readback':True,
            'external_normal_and_full_streams_required':True,'no_automatic_retry':True,
            'wall_seconds':time.monotonic()-START}
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        result={'schema':'repo.audit.direct-text.readonly.install-receipt.v1','passed':False,'normal_job':job,
            'source_manifest_sha256':SOURCE_SHA,'written':written,'checked':checked,'archive':archive,
            'error':error,'candidate_imports':0,'readonly_reader_calls':0,'no_automatic_retry':True}
        if output is not None:
            try:write(output/'FAILURE.json',encode(result))
            except BaseException as failure:result['failure_retention_error']=repr(failure)
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
    if output is not None:
        try:write(ROOT/'SOURCE_PREPARATION.RECEIPT.json',encode(result))
        except BaseException as exc:
            result=dict(result,passed=False,receipt_error=repr(exc))
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
