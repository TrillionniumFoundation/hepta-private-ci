"""Create-only materialization of frozen T readonly sources; AST only, no imports."""
import ast
import hashlib
import json
import os
import resource
import stat
import sys
import time
import traceback
import zipfile
import zlib
from pathlib import Path, PurePosixPath

ROOT=Path('/home/qian-qi/work/ndu-text-block-v3r2-readonly-29c21622-20261226-v1')
PACKET_PIN={'bytes':214355,'sha256':'5022becd071a2481fde39a52b049f57d37bfd8648b540f78a8460939cadf9c64'}
SOURCE_PIN={'bytes':3613,'sha256':'62ee1ec9d8d4580d08096771f5692b2b9b5b12ee6e51fc95d6c0c7d05ef2b129'}
BINDING_PIN={'bytes':3207,'sha256':'62dbd6392e37a9666f2f2f6fd5ab68ec28bce816cf5a035195dfc24355821394'}
NORMAL_PIN={'bytes':799,'sha256':'242111c18a8bf950894616ff22596c403b8f484a5d2b7742c83d57b1802395c0'}
PYTHON_PIN={'bytes':7477160,'sha256':'52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'}
INPUT_NAMES=('NORMAL_REQUEST.json','NORMAL_START.tool.json','NORMAL_STATUS.tool.json',
 'NORMAL_LOGS.tool.json','ROOT_ACTUAL_PUBLICATION.json','INITIAL_NORMAL_REQUEST.json',
 'INITIAL_NORMAL_START.tool.json','SAME_KEY_RECONCILIATION.tool.json',
 'RETIRE_UNKNOWN_REQUEST.json','RETIRE_UNKNOWN.tool.json','LAUNCH_RECOVERY_DECISION.json',
 'HISTORICAL_STATUS_ERROR.tool.json','HISTORICAL_LOGS_ERROR.tool.json',
 'HISTORICAL_ADMISSION_ERROR.tool.json','HISTORICAL_HOST_HEALTH.tool.json')
sys.dont_write_bytecode=True


def identity(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=pairs,
        parse_constant=lambda value:(_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def read(path,cap):
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('No symlink input')
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or not 0<=st.st_size<=cap:
        raise ValueError('Bounded regular single-link original')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);parts=[];size=0
        while size<=cap:
            chunk=os.read(fd,min(65536,cap+1-size))
            if not chunk:break
            parts.append(chunk);size+=len(chunk)
        after=os.fstat(fd)
        fields=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
        if (any(getattr(before,k)!=getattr(after,k) for k in fields)
            or (before.st_dev,before.st_ino)!=(st.st_dev,st.st_ino)
            or size!=before.st_size or size>cap):raise ValueError('Stable complete read')
        return b''.join(parts)
    finally:os.close(fd)


def relative(name):
    p=PurePosixPath(name)
    if (type(name) is not str or not name or p.is_absolute() or '\\' in name
        or str(p)!=name or any(x in ('','.','..') for x in p.parts)):
        raise ValueError('Canonical relative filename')
    return p


def write(path,raw):
    if type(raw) is not bytes:raise TypeError('Exact raw bytes')
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError('No symlink output')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if not 0<n<=len(view):raise OSError('Nonprogressing write')
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if read(path,len(raw))!=raw:raise OSError('Full original readback mismatch')
    return identity(raw)


def save(path,value):
    return write(path,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode())


def main():
    started=time.monotonic();out=ROOT/'preparation_v1';created=False
    failure=None;errors=[];passed=False;archive_record=None;members={};asts=[]
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    def gate():
        if time.monotonic()-started>=90:raise TimeoutError('90s source-only work boundary')
    try:
        if len(sys.argv)!=4:raise ValueError('Transport path, transport SHA, preparer SHA required')
        if (Path(__file__).absolute()!=ROOT/'PREPARE_SOURCE.py' or not ROOT.is_dir()
            or ROOT.resolve()!=ROOT or any(p.is_symlink() for p in (ROOT,*ROOT.parents))
            or ROOT.stat().st_uid!=os.getuid()):raise ValueError('Exact existing owned nonsymlink root')
        absent=('source','inputs','SOURCE_PACKET.original.json','preparation_v1',
                'preparation_v1.original.zip','STATIC_HANDOFF.json','INPUT_BINDING.json','first_readback_v1')
        if any(os.path.lexists(ROOT/name) for name in absent):
            raise FileExistsError('Create-only destinations; preserve prior execution or preparation')
        out.mkdir(mode=0o700);created=True
        save(out/'ACTUAL_INVOCATION.json',{'argv':sys.argv,'cwd':os.getcwd(),
            'python':sys.executable,'python_version':sys.version,'pid':os.getpid(),
            'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
            'reader_imports':0,'reader_executions':0,'scientific_calls':0,'target_body_reads':0})
        self_raw=read(Path(__file__).absolute(),65536)
        if hashlib.sha256(self_raw).hexdigest()!=sys.argv[3]:raise ValueError('Exact preparer source')
        if sys.executable!='/usr/bin/python3.14' or identity(read(Path(sys.executable),16<<20))!=PYTHON_PIN:
            raise ValueError('Original selected Python executable')
        transport=Path(sys.argv[1])
        if transport!=ROOT/'MATERIALIZATION_PAYLOAD.zlib':raise ValueError('Exact transport path')
        packed=read(transport,1<<20)
        if hashlib.sha256(packed).hexdigest()!=sys.argv[2]:raise ValueError('Complete transport SHA')
        decoder=zlib.decompressobj();raw=decoder.decompress(packed,(1<<20)+1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(raw)>1<<20:
            raise ValueError('Bounded complete compressed payload')
        write(out/'MATERIALIZATION_PAYLOAD.original.json',raw);payload=parse(raw)
        if set(payload)!={'schema','destination_root','source_packet_original','prepared_inputs','templates'}:
            raise ValueError('Exact materialization envelope')
        if (payload['schema']!='ndu.T.readonly-materialization-payload.v1'
            or payload['destination_root']!=str(ROOT)):raise ValueError('Frozen owned destination')
        packet_raw=payload['source_packet_original'].encode()
        if identity(packet_raw)!=PACKET_PIN:raise ValueError('Frozen reader packet unchanged')
        write(ROOT/'SOURCE_PACKET.original.json',packet_raw);packet=parse(packet_raw)
        if (packet['reader_executions']!=0 or packet['scientific_calls']!=0
            or packet['candidate_imports']!=0 or packet['root_publication_and_actual_binding_required'] is not True):
            raise ValueError('Source-only packet scope')
        files=packet['files']
        if type(files) is not dict or len(files)!=26:raise ValueError('Exact26 source members')
        source_raw=files['SOURCE_MANIFEST.json'].encode()
        if identity(source_raw)!=SOURCE_PIN:raise ValueError('Frozen complete source manifest')
        mf=parse(source_raw)['files']
        if set(files)!=set(mf)|{'SOURCE_MANIFEST.json'}:raise ValueError('Closed source inventory')
        templates=payload['templates']
        if set(templates)!={'INPUT_BINDING.template.json','NORMAL_REQUEST.template.json'}:
            raise ValueError('Exact unchanged future templates')
        binding_raw=templates['INPUT_BINDING.template.json'].encode()
        normal_raw=templates['NORMAL_REQUEST.template.json'].encode()
        if identity(binding_raw)!=BINDING_PIN or identity(normal_raw)!=NORMAL_PIN:
            raise ValueError('Frozen templates unchanged')
        binding=parse(binding_raw)
        if (binding['execution_authorized'] is not False or binding['source_manifest_sha256']!=SOURCE_PIN['sha256']
            or set(binding['inputs'])!=set(INPUT_NAMES) or set(payload['prepared_inputs'])!=set(INPUT_NAMES)):
            raise ValueError('No readonly execution authorization; exact15 original inputs')
        for name,text in sorted(files.items()):
            gate();b=text.encode();relative(name)
            if len(b)>1<<20 or (name!='SOURCE_MANIFEST.json' and identity(b)!=mf[name]):
                raise ValueError('Frozen source byte identity')
            path=ROOT/'source'/name;members['source/'+name]=write(path,b)
            if path.suffix=='.py':
                tree=ast.parse(b,filename=str(path));compile(tree,str(path),'exec',dont_inherit=True)
                asts.append({'name':name,**identity(b)})
        if len(asts)!=18:raise ValueError('Exactly18 Python sources compiled, not executed')
        for name,text in sorted(payload['prepared_inputs'].items()):
            gate();b=text.encode();relative(name)
            if identity(b)!=binding['inputs'][name]:raise ValueError('Exact original normal/history input')
            members['inputs/'+name]=write(ROOT/'inputs'/name,b)
        for name,text in sorted(templates.items()):write(out/'templates'/name,text.encode())
        after={name:identity(read(ROOT/name,1<<20)) for name in members}
        if after!=members:raise ValueError('Complete41 post-AST original readbacks')
        save(out/'SOURCE_AND_INPUT_AFTER.json',{'unchanged':True,'files':after})
        save(out/'STATIC_REPORT.json',{'schema':'ndu.T.readonly-normal-static.v1','passed':True,
            'source_manifest':SOURCE_PIN,'source_packet':PACKET_PIN,'source_members':26,'input_members':15,
            'source_and_input_files':members,'AST_compile_only':asts,'AST_count':18,
            'reader_imports':0,'reader_executions':0,'scientific_calls':0,'target_body_reads':0,
            'all_writes_create_only':True,'future_actual_binding_not_created':True})
        gate();passed=True
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        if created:
            try:save(out/'FAILURE.json',failure)
            except BaseException as other:errors.append({'stage':'failure_save','error':repr(other)})
        print(failure['traceback'],file=sys.stderr)
    finally:
        if created:
            usage=resource.getrusage(resource.RUSAGE_SELF)
            try:save(out/'PROCESS.json',{'passed_before_archive':passed,'error':failure,
                'finalization_errors':list(errors),'wall_seconds':time.monotonic()-started,
                'user_cpu_seconds':usage.ru_utime,'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,
                'reader_imports':0,'reader_executions':0,'scientific_calls':0,'target_body_reads':0})
            except BaseException as exc:errors.append({'stage':'process_save','error':repr(exc)})
            try:
                archive=ROOT/'preparation_v1.original.zip';listing={}
                candidates=[ROOT/name for name in members]+[ROOT/'SOURCE_PACKET.original.json',Path(__file__).absolute(),
                    ROOT/'MATERIALIZATION_PAYLOAD.zlib',*sorted(out.rglob('*'))]
                for path in candidates:
                    if path.is_file():listing[str(path.relative_to(ROOT))]=identity(read(path,2<<20))
                save(out/'ARCHIVE_MEMBERS.json',listing)
                listing['preparation_v1/ARCHIVE_MEMBERS.json']=identity(read(out/'ARCHIVE_MEMBERS.json',2<<20))
                with archive.open('xb') as stream:
                    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                        for name in sorted(listing):z.writestr(name,read(ROOT/name,2<<20))
                    stream.flush();os.fsync(stream.fileno())
                if archive.stat().st_size>8<<20:raise ValueError('Source-only8MiB archive cap')
                with zipfile.ZipFile(archive) as z:
                    if len(z.infolist())!=len(listing) or set(z.namelist())!=set(listing):
                        raise ValueError('Exact complete archive inventory')
                    for name,pin in listing.items():
                        if identity(z.read(name))!=pin:raise ValueError('Complete archive SHA/CRC/EOF')
                archive_record={'path':str(archive),**identity(read(archive,8<<20)),
                    'members':len(listing),'full_member_SHA_CRC_EOF_checked':True}
            except BaseException as exc:errors.append({'stage':'archive','error':repr(exc)})
            passed=bool(passed and failure is None and not errors)
            handoff={'schema':'ndu.T.readonly-normal-static-handoff.v1','passed':passed,'error':failure,
                'finalization_errors':list(errors),'source_root':str(ROOT/'source'),'input_root':str(ROOT/'inputs'),
                'source_manifest':SOURCE_PIN,'source_packet':PACKET_PIN,'source_members':26,'input_members':15,
                'AST_count':len(asts),'archive':archive_record,'wall_seconds':time.monotonic()-started,
                'reader_imports':0,'reader_executions':0,'scientific_calls':0,'target_body_reads':0,
                'normal_terminal_and_full_streams_required_separately':True}
            try:save(ROOT/'STATIC_HANDOFF.json',handoff)
            except BaseException as exc:errors.append({'stage':'handoff','error':repr(exc)});passed=False
            print(json.dumps({'passed':passed,'AST':len(asts),'archive':archive_record,
                'reader_executions':0,'scientific_calls':0},sort_keys=True))
    return 0 if passed and not errors else 1


if __name__=='__main__':sys.exit(main())
