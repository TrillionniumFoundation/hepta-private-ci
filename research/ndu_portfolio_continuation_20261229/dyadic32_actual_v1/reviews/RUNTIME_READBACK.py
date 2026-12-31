import os,sys,json,hashlib,stat,signal,time,traceback,zipfile
from pathlib import Path,PurePosixPath
import resource
START=time.monotonic()
def deadline(signum,frame): raise TimeoutError('READBACK_DEADLINE')
signal.signal(signal.SIGALRM,deadline);signal.setitimer(signal.ITIMER_REAL,60)
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
resource.setrlimit(resource.RLIMIT_CPU,(60,60))
resource.setrlimit(resource.RLIMIT_FSIZE,(2097152,2097152))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
ROOT=Path('/home/qian-qi/.local/state/hepta-compute/jobs/a11ecffb893a1734c8e4b1d240d62a36f85a208c9d69c19c86e934552a5791c5/outputs')
OUT=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/execution/dyadic32_artifact_readback_v1')
checks=[];raws={};originals=[];read_bytes=0;primary=None;primary_tb=None;secondary=[]
def check(name,value):
    checks.append({'name':name,'passed':bool(value)})
    if not value: raise ValueError(name)
def sha(b): return hashlib.sha256(b).hexdigest()
def read(path,maximum=8388608):
    global read_bytes
    check('deadline',time.monotonic()-START<60)
    st=path.lstat();check('regular:'+str(path),stat.S_ISREG(st.st_mode) and not stat.S_ISLNK(st.st_mode))
    check('file_cap:'+str(path),0<=st.st_size<=maximum)
    with path.open('rb') as f: b=f.read(maximum+1)
    en=path.lstat()
    check('unchanged_during_read:'+str(path),(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)==(en.st_dev,en.st_ino,en.st_size,en.st_mtime_ns,en.st_ctime_ns) and len(b)==st.st_size)
    read_bytes+=len(b);check('read_budget',read_bytes<=67108864)
    return b
def create(path,b):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
def original(rel,size,digest):
    path=ROOT/rel;b=read(path)
    check('source_pin:'+rel,len(b)==size and sha(b)==digest)
    originals.append({'path':str(path),'bytes':size,'sha256':digest})
    return b
try:
    OUT.mkdir(mode=0o700,parents=False)
    create(OUT/'READBACK.py',Path(__file__).read_bytes())
    delivery_raw=original('artifacts/DYADIC32_DELIVERY.json',31591,'a9d941fcafff8da6ce5fdef5fe0e8a852c7fb5076d9d71e5c3902662221c0d51')
    delivery=json.loads(delivery_raw)
    create(OUT/'retained/DYADIC32_DELIVERY.json',delivery_raw)
    for role,size,digest in [('stdout',1073,'3e6d1b12b38aeaf30dc0ae10ef7ad444658c15adc3298903457ea043f41772ff'),('stderr',0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855')]:
        b=original('logs/'+role+'.log',size,digest)
        create(OUT/('retained/platform.'+role+'.log'),b)
    check('delivery_passed',delivery['passed_before_final_exit'] is True and delivery['scientific_passed'] is True and delivery['complete_tree_quiescent'] is True and delivery['primary'] is None)
    check('two_archives',[a['name'] for a in delivery['archives']]==['DYADIC32_EVIDENCE_00.zip','DYADIC32_EVIDENCE_01.zip'])
    for archive in delivery['archives']:
        b=original('artifacts/'+archive['name'],archive['bytes'],archive['sha256'])
        check('archive_file_cap',len(b)<=33554432)
        with zipfile.ZipFile(ROOT/'artifacts'/archive['name'],'r') as z:
            infos=z.infolist();expected={x['path']:x for x in archive['members']}
            check('zip_unique',len(infos)==len({x.filename for x in infos})==len(expected))
            check('zip_exact_set',{x.filename for x in infos}==set(expected))
            for info in infos:
                name=info.filename;parts=PurePosixPath(name)
                check('safe_member:'+name,not parts.is_absolute() and all(x not in ('','.', '..') for x in parts.parts) and '\\' not in name and '\x00' not in name and name==parts.as_posix() and not info.is_dir() and not stat.S_ISLNK(info.external_attr>>16))
                row=expected[name]
                check('zip_member_size:'+name,info.file_size==row['bytes'] and info.file_size<=2097152 and info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) and not(info.flag_bits&1))
                data=z.read(info)
                check('crc_sha:'+name,len(data)==row['bytes'] and sha(data)==row['sha256'])
                check('cross_archive_unique:'+name,name not in raws)
                raws[name]=data;create(OUT/'originals'/name,data)
            check('archive_member_sum',sum(x.file_size for x in infos)==archive['member_bytes'])
    check('all_original_count',len(raws)==199==delivery['original_files'])
    check('all_original_bytes',sum(map(len,raws.values()))==4337452==delivery['original_bytes'])
    check('packet_pin',len(raws['PACKET.json'])==743106 and sha(raws['PACKET.json'])=='c6ffe212f2e50519cb2497aff540a717608717f404109c84a58462b8f7abfd6d')
    check('public_source_pin',len(raws['PUBLIC_SOURCE.py'])==224280 and sha(raws['PUBLIC_SOURCE.py'])=='ea1bc4594e3a3f2353b0d0b71fccf11687943da94c89160f3e9217c75346fd6c')
    check('run_pin',len(raws['RUN_FREEZE_V1.json'])==28644 and sha(raws['RUN_FREEZE_V1.json'])=='8a79b9bf13372ba80481560a0dfd5473c83b6bd2f99b2cf672dfee709828e56f')
    packet=json.loads(raws['PACKET.json']);check('packet_88',len(packet['files'])==88)
    for row in packet['files']:
        content=row['text'].encode('utf-8')
        check('packet_payload:'+row['path'],len(content)==row['bytes'] and sha(content)==row['sha256'] and raws[row['path']]==content)
    check('science_source_count',sum(x.startswith('science_source/') for x in raws)==67)
    check('science_output_count',sum(x.startswith('actual/science/') for x in raws)==104)
    check('actual_count',sum(x.startswith('actual/') for x in raws)==109)
    check('actual_capacity',sum(len(b) for n,b in raws.items() if n.startswith('actual/'))<=50331648)
    check('science_capacity',sum(len(b) for n,b in raws.items() if n.startswith('actual/science/'))<=41943040)
    for row in originals:
        b=read(Path(row['path']));check('after:'+row['path'],len(b)==row['bytes'] and sha(b)==row['sha256'])
except BaseException as exc:
    primary=exc;primary_tb=exc.__traceback__
report={'schema':'hepta.dyadic32.artifact-readback.v1','passed':primary is None,'scope':'CRC/SHA/full original identities/packet bindings/capacity only; no scientific recomputation or candidate import','checks':checks,'check_count':len(checks),'originals':originals,'member_identities':[{'path':n,'bytes':len(b),'sha256':sha(b)} for n,b in sorted(raws.items())],'member_count':len(raws),'member_bytes':sum(map(len,raws.values())),'read_bytes':read_bytes,'elapsed_seconds':time.monotonic()-START,'primary':None if primary is None else {'type':type(primary).__name__,'message':str(primary),'traceback':''.join(traceback.format_exception(type(primary),primary,primary_tb))},'secondary':secondary}
try:
    create(OUT/'ARTIFACT_READBACK_V1.json',(json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
except BaseException as exc:
    if primary is None: primary=exc;primary_tb=exc.__traceback__
    else: secondary.append({'stage':'report_write','type':type(exc).__name__})
try:
    print(json.dumps({'passed':primary is None,'check_count':len(checks),'members':len(raws),'member_bytes':sum(map(len,raws.values())),'output':str(OUT),'primary_type':None if primary is None else type(primary).__name__},sort_keys=True),flush=True)
except BaseException as exc:
    if primary is None: primary=exc;primary_tb=exc.__traceback__
if primary is not None: raise primary.with_traceback(primary_tb)
signal.setitimer(signal.ITIMER_REAL,0)
