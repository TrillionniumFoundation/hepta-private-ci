"""Create-only source materialization and AST/compile; no candidate imports."""
import ast,hashlib,json,os,stat,sys,time,traceback,zipfile,zlib
from pathlib import Path,PurePosixPath

ROOT=Path('/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v3')
PACKET_BYTES=867112
PACKET_SHA='7d5d65accf55f5e38fa6bd95c95d4023b663de5f92abd00011796bb1f5dd4b36'
SOURCE_SHA='e9fd22fe2af606191f0cb5327479a088d47d8b3ce6125bdc0704e6782dc77059'
EXECUTOR_SHA='35302653c6662235db3ebdc2fc12f44552eb5039187a964bf18ac6d38b3d1a22'
sys.dont_write_bytecode=True

def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(path,cap):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>cap:raise ValueError('Regular single-link bounded original')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);raw=b''
        while len(raw)<=cap:
            b=os.read(fd,min(65536,cap+1-len(raw)))
            if not b:break
            raw+=b
        after=os.fstat(fd)
        fields=('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns')
        if (any(getattr(before,k)!=getattr(after,k) for k in fields) or len(raw)!=before.st_size
            or len(raw)>cap or before.st_ino!=st.st_ino):raise ValueError('Stable full read')
        return raw
    finally:os.close(fd)
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    for p in [path.parent,*path.parent.parents]:
        if p.is_symlink():raise ValueError('No symlink parent')
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        done=0
        while done<len(raw):
            n=os.write(fd,raw[done:])
            if n<=0:raise OSError('Short write')
            done+=n
        os.fsync(fd)
    finally:os.close(fd)
    if read(path,len(raw))!=raw:raise ValueError('Create-only complete readback')
    return identity(raw)
def save(path,value):return write(path,(json.dumps(value,sort_keys=True,indent=2)+'\n').encode())
def rel(name):
    p=PurePosixPath(name)
    if not name or p.is_absolute() or any(x in ('','..','.') for x in p.parts) or '\\' in name or str(p)!=name:raise ValueError('Bounded relative member')
    return p

def main():
    start=time.monotonic();out=ROOT/'preparation_v3';created=False;passed=False;failure=None;errors=[];products=[]
    try:
        if len(sys.argv)!=3:raise ValueError('transport path and compressed SHA required')
        transport=Path(sys.argv[1]);expected=sys.argv[2]
        if ROOT.is_symlink() or not ROOT.is_dir() or any((ROOT/x).exists() for x in ('source','execution','SOURCE_PACKET.original.json','preparation_v3')):
            raise ValueError('All new materialized destinations absent; preserve prior attempts')
        out.mkdir();created=True
        save(out/'ACTUAL_INVOCATION.json',{'argv':sys.argv,'cwd':os.getcwd(),'python':sys.executable,
            'python_version':sys.version,'pid':os.getpid(),'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
            'candidate_imports':0,'scientific_calls':0})
        packed=read(transport,1<<20)
        if hashlib.sha256(packed).hexdigest()!=expected:raise ValueError('Compressed transport original SHA')
        dec=zlib.decompressobj();raw=dec.decompress(packed,(1<<20)+1)
        if not dec.eof or dec.unused_data or dec.unconsumed_tail or len(raw)!=PACKET_BYTES or hashlib.sha256(raw).hexdigest()!=PACKET_SHA:
            raise ValueError('Complete exact bounded packet original')
        write(ROOT/'SOURCE_PACKET.original.json',raw);packet=json.loads(raw)
        if (packet['profile_root']!=str(ROOT) or packet['source_manifest']['sha256']!=SOURCE_SHA
            or packet['executor_manifest']['sha256']!=EXECUTOR_SHA or packet['source_only'] is not True
            or packet['scientific_calls']!=0):raise ValueError('Frozen source-only profile identity')
        asts=[];allfiles={}
        for folder,key,mfname,mfsha,expected_count in (
                ('source','source_files','SOURCE_MANIFEST.json',SOURCE_SHA,62),
                ('execution','executor_files','EXECUTOR_MANIFEST.json',EXECUTOR_SHA,7)):
            files=packet[key]
            if type(files) is not dict or len(files)!=expected_count:raise ValueError('Complete frozen member inventory')
            mfraw=files[mfname].encode()
            if hashlib.sha256(mfraw).hexdigest()!=mfsha:raise ValueError('Manifest original words')
            mf=json.loads(mfraw)['files']
            if set(files)!=set(mf)|{mfname}:raise ValueError('Exact manifest closed set')
            for name,text in sorted(files.items()):
                p=ROOT/folder/rel(name);b=text.encode()
                if len(b)>1<<20 or (name!=mfname and identity(b)!=mf[name]):raise ValueError('Exact member byte identity')
                pin=write(p,b);allfiles[folder+'/'+name]=pin;products.append(p)
                if p.suffix=='.py':
                    ast.parse(b,filename=str(p));compile(b,str(p),'exec',dont_inherit=True)
                    asts.append({'path':folder+'/'+name,**pin})
        if len(asts)!=54:raise ValueError('All54 Python sources parsed, not imported')
        for name,pin in allfiles.items():
            if identity(read(ROOT/name,1<<20))!=pin:raise ValueError('All source words after')
        save(out/'SOURCE_AFTER.json',{'files':allfiles,'unchanged':True})
        save(out/'STATIC_REPORT.json',{'schema':'ndu.text-block.normal-static.v3r2','passed':True,
            'packet':identity(raw),'source_manifest':packet['source_manifest'],'executor_manifest':packet['executor_manifest'],
            'source_files':allfiles,'AST_compile_only':asts,'AST_count':54,'candidate_imports':0,'scientific_calls':0,
            'target_body_reads':0,'LP_calls':0,'native_calls':0,'all_destinations_create_only':True})
        passed=True
    except BaseException as e:
        failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
        if created:
            try:save(out/'FAILURE.json',failure)
            except BaseException as x:errors.append({'stage':'failure_save','error':str(x)})
        print(failure['traceback'],file=sys.stderr)
    finally:
        if created:
            try:save(out/'PROCESS.json',{'passed_before_archive':passed,'error':failure,'finalization_errors':list(errors),
                'wall_seconds':time.monotonic()-start,'candidate_imports':0,'scientific_calls':0})
            except BaseException as x:errors.append({'stage':'process_save','error':str(x)})
            try:
                archive=ROOT/'preparation_v3.original.zip'
                listing={}
                for p in products+[ROOT/'SOURCE_PACKET.original.json',Path(__file__).absolute(),*sorted(out.rglob('*'))]:
                    if p.is_file():listing[str(p.relative_to(ROOT))]=identity(read(p,2<<20))
                save(out/'ARCHIVE_MEMBERS.json',listing)
                listing['preparation_v3/ARCHIVE_MEMBERS.json']=identity(read(out/'ARCHIVE_MEMBERS.json',2<<20))
                with archive.open('xb') as stream:
                    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                        for name in sorted(listing):z.writestr(name,read(ROOT/name,2<<20))
                    stream.flush();os.fsync(stream.fileno())
                if archive.stat().st_size>8<<20:raise ValueError('8MiB source-only archive limit')
                with zipfile.ZipFile(archive) as z:
                    if len(z.infolist())!=len(listing) or {x.filename for x in z.infolist()}!=set(listing):raise ValueError('Complete archive members')
                    for name,pin in listing.items():
                        if identity(z.read(name))!=pin:raise ValueError('Full ZIP SHA/CRC member readback')
                record={'path':str(archive),**identity(read(archive,8<<20)),'members':len(listing),'full_member_SHA_CRC_checked':True}
            except BaseException as x:
                errors.append({'stage':'archive','error':str(x)});record=None
            passed=bool(passed and failure is None and not errors)
            handoff={'schema':'ndu.text-block.normal-static-handoff.v3r2','passed':passed,'error':failure,'finalization_errors':errors,
                'source_root':str(ROOT/'source'),'executor_root':str(ROOT/'execution'),'packet_path':str(ROOT/'SOURCE_PACKET.original.json'),
                'STATIC_REPORT':str(out/'STATIC_REPORT.json'),'archive':record,'wall_seconds':time.monotonic()-start,
                'candidate_imports':0,'scientific_calls':0,'normal_terminal_and_streams_required_separately':True}
            try:save(ROOT/'STATIC_HANDOFF.json',handoff)
            except BaseException as x:errors.append({'stage':'handoff','error':str(x)});passed=False
            print(json.dumps({'passed':passed,'AST':54 if passed else None,'archive':record,'scientific_calls':0},sort_keys=True))
    return 0 if passed and not errors else 1

if __name__=='__main__':sys.exit(main())
