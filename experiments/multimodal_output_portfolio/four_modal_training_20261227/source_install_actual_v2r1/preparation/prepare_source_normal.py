"""Create-only frozen text materialization, SHA and AST/compile only."""
import ast,hashlib,json,os,resource,stat,sys,time,traceback,zipfile
from pathlib import Path
ROOT=Path('/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1')
PRIOR=Path('/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1')
PACKET=PRIOR/'FOUR_MODAL_SPLIT_SOURCE_PACKET_V2R1.json'
EXTRA=PRIOR/'FOUR_MODAL_SPLIT_STATIC_EXTRA_V2R1.json'
REQUEST=PRIOR/'FOUR_MODAL_SPLIT_STATIC_REQUEST_V2R1.json'
KEY='ndu-modal4-two-stage-source-static-29c21622-20261226-v2r1'
EXPECTED={'bytes': 1003583, 'sha256': 'f9a2f30bba27b1fa80353e356982b99f25bb0064bda292e2f4425729781bcd09'}
EXTRA_EXPECTED={'bytes': 126308, 'sha256': 'b59ed489efe556e5ec6821491217fed99d8ee69f3fc509c6ee3314b0cf76e1b1'}
START=time.monotonic();CAP=8<<20
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def raw_json(x):return (json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
def read(p,cap,wanted=None):
    if any(q.is_symlink() for q in (p,*p.parents)):raise ValueError('No symbolic link original')
    with p.open('rb') as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>cap:raise ValueError('Bounded regular original')
        b=f.read(cap+1);after=os.fstat(f.fileno())
    if (len(b)!=before.st_size or (before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)):
        raise ValueError('Original changed')
    if wanted is not None and pin(b)!=wanted:raise ValueError('Complete original pin')
    return b
def write(p,b):
    sidecar=Path(str(ROOT)+'.STATIC_HANDOFF.json')
    if (not p.is_relative_to(ROOT) and p!=sidecar) or any(q.is_symlink() for q in (p,*p.parents)):raise ValueError('Owned create-only target')
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    if read(p,len(b))!=b:raise ValueError('Full written readback')
    return pin(b)
def save(p,x):return write(p,raw_json(x))
def rel(s):
    p=Path(s)
    if type(s) is not str or p.is_absolute() or '..' in p.parts or '\\' in s or p.as_posix()!=s:raise ValueError('Relative source member')
    return p
def inventory(root):
    rows={};total=0
    paths=sorted(root.rglob('*'))
    if len(paths)>1024:raise ValueError('Finite metadata traversal')
    for p in paths:
        if p.is_symlink():raise ValueError('No output links')
        if p.is_file():
            b=read(p,CAP);total+=len(b)
            if total>CAP or len(rows)>=512:raise ValueError('Complete static output cap')
            rows[p.relative_to(root).as_posix()]=pin(b)
    return rows
def verify_sources(packet):
    result={}
    for key,folder,mfname in (('source_files','source','SOURCE_MANIFEST.json'),('executor_files','execution','EXECUTOR_MANIFEST.json')):
        expected=packet[key];mfraw=expected[mfname].encode();mf=json.loads(mfraw)
        authority=packet['source_manifest' if folder=='source' else 'executor_manifest']
        if pin(mfraw)!=authority or set(expected)!=set(mf['files'])|{mfname}:raise ValueError('Manifest closure')
        observed={name:pin(read(ROOT/folder/rel(name),1<<20)) for name in expected}
        if observed!={name:pin(text.encode()) for name,text in expected.items()}:raise ValueError('Complete member original byte comparison')
        if {k:v for k,v in observed.items() if k!=mfname}!=mf['files']:raise ValueError('Frozen manifest members')
        if set(p.relative_to(ROOT/folder).as_posix() for p in (ROOT/folder).rglob('*') if p.is_file())!=set(expected):raise ValueError('No extra files')
        result[folder]={'manifest':authority,'files':observed}
    return result

created=False;failure=None;errors=[];success=False;archive_pin=None;result=None
try:
    resource.setrlimit(resource.RLIMIT_CPU,(45,50));resource.setrlimit(resource.RLIMIT_AS,(512<<20,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(CAP,)*2);resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    allowed=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{allowed[0]});os.umask(0o077)
    raw=read(PACKET,1<<20,EXPECTED);extra_raw=read(EXTRA,1<<20,EXTRA_EXPECTED)
    reqraw=read(REQUEST,1<<20);req=json.loads(reqraw)
    if req['idempotency_key']!=KEY or req['host']!='rog' or req['args']!=['-I','-B','-'] or req['executable']!='/usr/bin/python3.14':raise ValueError('Fixed exact normal metadata request')
    packet=json.loads(raw);extra=json.loads(extra_raw)
    if packet['root']!=str(ROOT) or extra['source_packet']!=EXPECTED:raise ValueError('Same immutable packet')
    if ROOT.exists():raise FileExistsError('Exact new profile already exists: stop, do not replace')
    ROOT.mkdir(parents=False,exist_ok=False);created=True
    out=ROOT/'static_preparation_q1';out.mkdir(exist_ok=False)
    write(ROOT/'SOURCE_PACKET.original.json',raw);write(out/'EXTRA_PACKET.original.json',extra_raw)
    write(out/'REQUEST.original.json',reqraw);write(out/'PROGRAM.original.py',req['stdin'].encode())
    for key,folder in (('source_files','source'),('executor_files','execution')):
        for name,text in packet[key].items():write(ROOT/folder/rel(name),text.encode())
    for name,text in extra['files'].items():write(ROOT/'preparation_metadata'/rel(name),text.encode())
    before=verify_sources(packet);save(out/'SOURCE_BEFORE.json',before)
    ast_rows=[]
    for key,folder in (('source_files','source'),('executor_files','execution')):
        for name,text in packet[key].items():
            if name.endswith('.py'):
                tree=ast.parse(text,filename=str(ROOT/folder/name));compile(tree,str(ROOT/folder/name),'exec')
                ast_rows.append({'member':folder+'/'+name,**pin(text.encode()),'AST_compile_only':True})
    if len(ast_rows)!=67:raise ValueError('Fixed67 source-only Python files')
    after=verify_sources(packet);save(out/'SOURCE_AFTER.json',after)
    if before!=after:raise ValueError('Original source changed during static read')
    environment={'executable':sys.executable,'version':sys.version,'job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),
        'affinity':sorted(os.sched_getaffinity(0)),'limits':{'AS':list(resource.getrlimit(resource.RLIMIT_AS)),
        'CPU':list(resource.getrlimit(resource.RLIMIT_CPU))},'numpy_imported':any(n=='numpy' or n.startswith('numpy.') for n in sys.modules)}
    if environment['numpy_imported'] or sys.executable!='/usr/bin/python3.14' or tuple(sys.version_info[:3])!=(3,14,4):raise ValueError('Locked host interpreter, zero NumPy/candidate imports')
    result={'schema':'ndu.modal4.normal-static-result.v2','passed':True,'packet':EXPECTED,'extra_packet':EXTRA_EXPECTED,
        'source_manifest':packet['source_manifest'],'executor_manifest':packet['executor_manifest'],
        'source_members':len(packet['source_files'])-1,'executor_members':len(packet['executor_files'])-1,
        'AST_compile_count':len(ast_rows),'AST_members':ast_rows,'environment':environment,
        'candidate_imports':0,'scientific_calls':0,'input_media_embedding_target_reads':0,
        'source_after_equal':True,'no_scientific_or_readback_job_started':True}
    save(out/'STATIC_REPORT.json',result);success=True
except BaseException as e:
    failure={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    if created:
        try:save(ROOT/'static_preparation_q1/FAILURE.json',failure)
        except BaseException as caught:errors.append({'where':'failure','type':type(caught).__name__,'message':str(caught)})
    sys.stderr.write(failure['traceback']+'\n')
finally:
    if created:
        out=ROOT/'static_preparation_q1'
        try:save(out/'PROCESS.json',{'status':'PASSED' if success and failure is None else 'FAILED',
            'failure':failure,'finalization_errors':list(errors),'wall_seconds':time.monotonic()-START,
            'scientific_calls':0,'candidate_imports':0})
        except BaseException as e:errors.append({'where':'process','type':type(e).__name__,'message':str(e)})
        try:
            files=inventory(ROOT);save(ROOT/'STATIC_FILE_MANIFEST.json',{'files':files})
            files=inventory(ROOT)
            archive=Path(str(ROOT)+'.static.original.zip')
            with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
                for name in files:z.write(ROOT/name,name)
            fd=os.open(archive,os.O_RDONLY)
            try:os.fsync(fd)
            finally:os.close(fd)
            archive_pin=pin(read(archive,CAP))
            with zipfile.ZipFile(archive,'r') as z:
                if set(z.namelist())!=set(files) or len(z.namelist())!=len(files):raise ValueError('Complete unique ZIP')
                for name,wanted in files.items():
                    if pin(z.read(name))!=wanted:raise ValueError('Full member SHA/CRC/EOF')
            archive_record={'path':str(archive),**archive_pin,'members':len(files),'full_member_SHA_CRC_EOF':True}
        except BaseException as e:
            errors.append({'where':'complete_archive','type':type(e).__name__,'message':str(e)});archive_record=None
        success=bool(success and failure is None and not errors and archive_record)
        try:save(Path(str(ROOT)+'.STATIC_HANDOFF.json'),{'schema':'ndu.modal4.normal-static-handoff.v2','passed':success,
            'source_manifest':None if result is None else result['source_manifest'],
            'executor_manifest':None if result is None else result['executor_manifest'],
            'archive':archive_record,'failure':failure,'finalization_errors':errors,'normal_exit0_full_logs_separately_required':True,
            'scientific_calls':0,'candidate_imports':0,'wall_seconds':time.monotonic()-START})
        except BaseException as e:errors.append({'where':'handoff','type':type(e).__name__,'message':str(e)});success=False
    print(json.dumps({'passed':success,'root':str(ROOT),'archive':archive_pin,'science':0,'failure':failure,'errors':errors},sort_keys=True))
sys.exit(0 if success else 1)
