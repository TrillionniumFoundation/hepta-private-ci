"""Create-only frozen source deployment. No candidate import or numerical call."""
import ast
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
import zipfile
sys.dont_write_bytecode=True
PARENT=Path('/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1/followup_actor72_hard_generation_v1')
PACKET_ZIP=PARENT/'MISSING_TEXT_COMPLETE_SOURCE_V2.original.zip'
ROOT=Path('/home/qian-qi/work/ndu-missing-text-hard-head-29c21622-20261226-v2')
PREP=ROOT.with_name(ROOT.name+'-preparation-v1')
ZIP_PIN={'bytes':262681,'sha256':'2c14b3d610c2b5643afcd588ef5b3bd328affe68296aba574294815e0aa64dfe'}
PACKET_PIN={'bytes':1045843,'sha256':'ce6aa70891c1d6be7d391d8a7444286a590038ee45022beabc899f23803d02ce'}
SOURCE_SHA='9a8a5a8c2d237d222bc414ee18f494d16e32af3012bc84a0d6a3b6bdb894e504'
EXECUTOR_SHA='3e718686b66bcd124b900b9e4266eadb92f7b0d16334c5ed6efca62db01a4be0'
START=time.monotonic()

def identity(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def encoded(x):return (json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
def put(p,b):
    if type(b) is not bytes or len(b)>8<<20 or any(x.is_symlink() for x in (p,*p.parents)):
        raise ValueError('Bounded owned nonsymlink metadata')
    p.parent.mkdir(parents=True,exist_ok=True)
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(b)
        while view:
            n=os.write(fd,view)
            if n<=0:raise OSError('Write did not progress')
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if p.stat().st_nlink!=1 or p.read_bytes()!=b:raise OSError('Source complete readback')
    fd=os.open(p.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def dump(p,x):put(p,encoded(x))
def safe_relative(n):
    p=Path(n)
    if not n or p.is_absolute() or '..' in p.parts or p.as_posix()!=n:raise ValueError('Exact relative source name')
    return p

if ROOT.exists() or ROOT.is_symlink() or PREP.exists() or PREP.is_symlink():
    raise FileExistsError('Both new source and preparation roots must be absent')
os.umask(0o077);PREP.mkdir(parents=False,exist_ok=False)
failure=None; errors=[]; passed=False; rows={}; parsed=[]
try:
    resource.setrlimit(resource.RLIMIT_CPU,(35,40))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    put(PREP/'PROGRAM.original.py',Path(__file__).read_bytes())
    rawzip=PACKET_ZIP.read_bytes()
    if identity(rawzip)!=ZIP_PIN:raise ValueError('Original mirrored packet ZIP identity')
    with zipfile.ZipFile(PACKET_ZIP) as z:
        if z.namelist()!=['SOURCE_PACKET.json']:raise ValueError('Only the canonical packet member')
        info=z.getinfo('SOURCE_PACKET.json')
        if info.file_size!=PACKET_PIN['bytes'] or info.flag_bits&1:raise ValueError('Bounded original packet')
        raw=z.read(info)
    if identity(raw)!=PACKET_PIN:raise ValueError('Complete canonical packet bytes')
    put(PREP/'INPUT_PACKET.original.json',raw)
    packet=json.loads(raw)
    if packet['root']!=str(ROOT) or packet['scientific_runs']!=0 or packet['candidate_imports']!=0:
        raise ValueError('Pure source-only packet intent')
    ROOT.mkdir(parents=False,exist_ok=False)
    put(ROOT/'SOURCE_PACKET.original.json',raw)
    for field,folder,mfname,mfsha,wanted_count in (
        ('source_files','source','SOURCE_MANIFEST.json',SOURCE_SHA,92),
        ('executor_files','execution','EXECUTOR_MANIFEST.json',EXECUTOR_SHA,5)):
        supplied=packet[field]
        if len(supplied)!=wanted_count:raise ValueError('Exact frozen file membership')
        mfraw=supplied[mfname].encode()
        if identity(mfraw)['sha256']!=mfsha:raise ValueError('Frozen manifest identity')
        mf=json.loads(mfraw)['files']
        if set(supplied)!=set(mf)|{mfname}:raise ValueError('Complete manifest membership')
        for name,text in supplied.items():
            target=ROOT/folder/safe_relative(name);b=text.encode('utf-8')
            if len(b)>1<<20 or name!=mfname and identity(b)!=mf[name]:
                raise ValueError('Frozen source member identity')
            put(target,b);rows[folder+'/'+name]=identity(b)
            if name.endswith('.py'):
                tree=ast.parse(b,filename=str(target));compile(tree,str(target),'exec',dont_inherit=True)
                parsed.append(folder+'/'+name)
    dump(PREP/'SOURCE_BEFORE.json',rows)
    for name in ('PENDING_SCIENCE_REQUEST.json','ROOT_ACTUAL_PUBLICATION.template.json'):
        put(ROOT/name,packet['extra_files'][name].encode())
    after={name:identity((ROOT/name).read_bytes()) for name in rows}
    dump(PREP/'SOURCE_AFTER.json',after)
    if after!=rows or len(parsed)!=71:raise ValueError('All97 originals and71 AST/compile checks')
    report={'passed':True,'schema':'ndu.missing-text.static-preparation.v2','root':str(ROOT),
        'packet':PACKET_PIN,'packet_zip':ZIP_PIN,'source_manifest_sha256':SOURCE_SHA,
        'executor_manifest_sha256':EXECUTOR_SHA,'files':rows,'AST_compile_only_paths':parsed,
        'files_count':len(rows),'AST_compile_count':len(parsed),'candidate_imports':0,
        'new_LP_head_codec_score_native_qualification_calls':0,'source_unchanged':True,
        'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'wall_seconds':time.monotonic()-START}
    dump(PREP/'STATIC_REPORT.json',report);passed=True
except BaseException as e:
    failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    try:dump(PREP/'FAILURE.json',failure)
    except BaseException as second:errors.append({'stage':'failure','error':str(second)})
    sys.stderr.write(failure['traceback']+'\n')
finally:
    try:dump(PREP/'PROCESS.json',{'status':'PASSED' if passed and not errors else 'FAILED',
        'error':failure,'finalization_errors':errors,'wall_seconds':time.monotonic()-START,
        'candidate_imports':0,'scientific_calls':0})
    except BaseException as e:errors.append({'stage':'process','error':str(e)})
    archive=PREP.with_name(PREP.name+'.original.zip')
    apin=None
    try:
        files={p.relative_to(PREP).as_posix():identity(p.read_bytes()) for p in sorted(PREP.rglob('*')) if p.is_file()}
        dump(PREP/'FILE_MANIFEST.json',{'files':files})
        with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in sorted(PREP.rglob('*')):
                if p.is_file():z.write(p,p.relative_to(PREP).as_posix())
        fd=os.open(archive,os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
        with zipfile.ZipFile(archive) as z:
            expected=set(files)|{'FILE_MANIFEST.json'}
            if len(z.namelist())!=len(expected) or set(z.namelist())!=expected:raise ValueError('All metadata archive members')
            for name in z.namelist():
                b=z.read(name)
                if b!=(PREP/name).read_bytes():raise ValueError('Metadata archive full CRC/SHA/EOF mismatch')
        apin=identity(archive.read_bytes())
    except BaseException as e:errors.append({'stage':'archive','error':str(e)})
    ok=bool(passed and failure is None and not errors)
    handoff={'passed':ok,'root':str(ROOT),'preparation_root':str(PREP),
        'archive':None if apin is None else {'path':str(archive),**apin},'error':failure,
        'finalization_errors':errors,'source_manifest_sha256':SOURCE_SHA,'executor_manifest_sha256':EXECUTOR_SHA,
        'candidate_imports':0,'scientific_calls':0,'normal_exit0_complete_durable_required':True}
    try:dump(PREP.with_name(PREP.name+'.HANDOFF.json'),handoff)
    except BaseException as e:ok=False;sys.stderr.write(str(e)+'\n')
    print(json.dumps({'passed':ok,'AST':len(parsed),'files':len(rows),'archive':apin,
        'candidate_imports':0,'scientific_calls':0},sort_keys=True))
sys.exit(0 if ok else 1)
