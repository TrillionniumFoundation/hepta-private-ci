"""Root-owned whole-byte verification of three already completed corners."""
import time
START=time.monotonic()
import hashlib,json,os,resource,signal,stat,sys,zipfile
from pathlib import Path,PurePosixPath
ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-corner-archive-check-29c21622-v1')
SOURCE=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-gap-corners-29c21622-v1/source_package')
SOURCE_SHA='ce498e1813f8171d3af840583eb774afeb5c9a4cbb2c7da6354f156b20018764'
def expired(*unused):os._exit(124)
signal.signal(signal.SIGALRM,expired);signal.setitimer(signal.ITIMER_REAL,max(.001,120+START-time.monotonic()))
resource.setrlimit(resource.RLIMIT_CPU,(45,60));resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
def need(v,m):
    if not v:raise ValueError(m)
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def token(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
observed={}
def read(p,cap,wanted=None):
    p=Path(p);need(p.is_absolute() and p.resolve(strict=True)==p,'Canonical original path')
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,'Bounded single-link original')
        chunks=[];n=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            n+=len(b);need(n<=cap,'Full original cap');chunks.append(b)
        raw=b''.join(chunks);need(len(raw)==before.st_size and token(before)==token(os.fstat(fd))==token(p.lstat()),'Stable complete original EOF')
    finally:os.close(fd)
    if wanted is not None:need(pin(raw)==wanted,'Whole original pin')
    if str(p) in observed:need(observed[str(p)]==token(before),'Original changed between reads')
    observed[str(p)]=token(before)
    return raw
def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:need(k not in out,'Unique JSON keys');out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs)
def enc(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def put(name,raw):
    p=ROOT/name;fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);need(n>0,'Write progress');at+=n
        os.fsync(fd)
    finally:os.close(fd)
    sync(ROOT);need(read(p,1<<20)==raw,'Whole saved report readback')
    return {'path':str(p),**pin(raw)}
raw=sys.stdin.buffer.read(65537);need(len(raw)<=65536,'Finite explicit input');spec=parse(raw)
need(set(spec)=={'schema','corners','origin'} and spec['schema']=='ndu.root.corner-archive-check.v1','Fixed contract')
need([r['name'] for r in spec['corners']]==['baseline','trial_control_baseline_hard','trial_actual'],'Fixed three real corners')
need(ROOT.parent.resolve(strict=True)==ROOT.parent and not ROOT.exists(),'New root verification namespace')
ROOT.mkdir(mode=0o700);sync(ROOT.parent);put('INPUT.original.json',raw)
mfraw=read(SOURCE/'SOURCE_MANIFEST.json',65536);need(pin(mfraw)['sha256']==SOURCE_SHA,'Fixed source manifest')
mf=parse(mfraw)['files'];need({p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob('*') if p.is_file() or p.is_symlink()}==set(mf)|{'SOURCE_MANIFEST.json'},'Complete source namespace')
for name,wanted in mf.items():read(SOURCE/name,2<<20,wanted)
expected_source={'manifest':pin(mfraw),'files':mf}
origin=read(spec['origin']['path'],65536,{k:spec['origin'][k] for k in ('bytes','sha256')})
rows=[]
for row in spec['corners']:
    root=Path(row['root']);need(root.parent==SOURCE.parent,'Fixed original output parent')
    rr=read(root/'run/RECEIPT.json',65536,row['receipt']);receipt=parse(rr)
    need(receipt['passed'] is True and receipt['error'] is None and receipt['preservation_errors']==[] and receipt['corner']==row['name'] and receipt['source_manifest_sha256']==SOURCE_SHA and receipt['candidate_adoption'] is False,'Complete successful fixed-source receipt')
    desc=receipt['archive'];need(desc['path']==str(root/'ORIGINALS.zip') and desc['members']==143 and desc['full_readback'] is True,'Actual bounded complete archive')
    read(root/'ORIGINALS.zip',16<<20,{k:desc[k] for k in ('bytes','sha256')})
    expected=set(['SOURCE_BEFORE.json','SOURCE_AFTER.json','ORIGIN_REVIEW.original.json','RECORD_INDEX.json','PROCESS.json'])|{'records/%03d.original'%i for i in range(138)}
    members={};contents={};total=0
    with zipfile.ZipFile(root/'ORIGINALS.zip') as z:
        need(z.namelist()==sorted(expected) and not z.comment,'Every and only original member in exact order')
        for item in z.infolist():
            p=PurePosixPath(item.filename);need(not p.is_absolute() and '..' not in p.parts and not item.is_dir() and not item.flag_bits&1 and item.compress_type==zipfile.ZIP_STORED and item.file_size<=4<<20,'Safe complete original member')
            body=z.read(item);members[item.filename]=pin(body);total+=len(body);need(total<=8<<20,'Whole expanded cap')
            need(read(root/'run'/item.filename,4<<20,members[item.filename])==body,'Every archive CRC/EOF/SHA and standalone exact byte')
            contents[item.filename]=body
    need(parse(contents['SOURCE_BEFORE.json'])==parse(contents['SOURCE_AFTER.json'])==expected_source,'Entire exact source-before/source-after closure')
    need(contents['ORIGIN_REVIEW.original.json']==origin,'Same complete literal input origin')
    index=parse(contents['RECORD_INDEX.json']);process=parse(contents['PROCESS.json'])
    need(len(index)==138 and process['records']==138 and process['error'] is None and process['preservation_errors']==[],'Complete index and successful process')
    for i,r in enumerate(index):
        need(r['sequence']==i and r['file']=='records/%03d.original'%i and {k:r[k] for k in ('bytes','sha256')}==members[r['file']],'Every original record bound by complete index')
    need(sum(r['bytes'] for r in index)==process['record_bytes'] and index[-1]['label']=='corner.result','Complete final result index')
    rows.append({'name':row['name'],'archive':desc,'receipt':pin(rr),'source_before':members['SOURCE_BEFORE.json'],'source_after':members['SOURCE_AFTER.json'],'record_index':members['RECORD_INDEX.json'],'result_record':members['records/137.original'],'process':members['PROCESS.json'],'members':len(members),'expanded_bytes':total,'ordered_member_pins':members,'all_member_SHA_CRC_EOF_and_standalone_bytes_checked':True,'source_before_after_and_current_closure_checked':True})
for p,t in observed.items():need(token(Path(p).lstat())==t,'All observed originals stable through final closure')
usage=resource.getrusage(resource.RUSAGE_SELF)
result={'schema':'ndu.root.corner-archive-check.v1.result','passed':True,'corners':rows,'source':expected_source,'origin':pin(origin),'wall_seconds':time.monotonic()-START,'user_CPU_seconds':usage.ru_utime,'system_CPU_seconds':usage.ru_stime,'new_model_or_math_calls':0,'full_archives_downloaded_to_chat_workspace':False}
saved=put('RESULT.json',enc(result));print(json.dumps({'passed':True,'result':saved,'complete_archives':3,'members':429,'new_scientific_calls':0}),flush=True);os._exit(0)
