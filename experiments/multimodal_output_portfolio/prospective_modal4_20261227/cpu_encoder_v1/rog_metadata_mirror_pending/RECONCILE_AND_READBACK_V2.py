"""Only immutable metadata: reconcile existing bytes and create two absent leaves."""
import base64,gzip,hashlib,io,json,os,re,resource,stat,sys,time,traceback
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(20,25));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20));resource.setrlimit(resource.RLIMIT_CORE,(0,0))
ROOT=Path('/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1')
start=time.monotonic();job=os.environ.get('HEPTA_RUNTIME_JOB_ID')
assert isinstance(job,str) and re.fullmatch('[0-9a-f]+-[0-9a-f]+-[0-9a-f]+',job)
wire=json.load(sys.stdin);packed=base64.b64decode(wire['body_gzip_base64'],validate=True)
assert len(packed)==wire['compressed_bytes']<512<<10 and hashlib.sha256(packed).hexdigest()==wire['compressed_sha256']
with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:
    original=f.read((1<<20)+1);assert len(original)==wire['original_bytes']<1<<20 and f.read(1)==b''
assert hashlib.sha256(original).hexdigest()==wire['original_sha256']
request=json.loads(original);plan=request['plan'];rows=plan['files'];assert len(rows)==10
assert request['schema']=='ndu.cpu28.rog-metadata-reconcile-request.v1'
assert plan['schema']=='ndu.cpu28.rog-samepath-environment-transfer.v1' and plan['destination_host']=='rog'
assert set(request['complete_bytes_base64'])=={'8','9'}
assert all(not p.is_symlink() for p in (ROOT,*ROOT.parents)) and ROOT.stat().st_uid==os.geteuid()
out=ROOT/'rog_transport_v1';out.mkdir(mode=0o700,exist_ok=False)
def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
syncdir(ROOT)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def can(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def rawfile(p,cap):
    assert all(not x.is_symlink() for x in (p,*p.parents))
    with p.open('rb') as f:
        a=os.fstat(f.fileno());assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    token=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    assert token(a)==token(b) and len(raw)==a.st_size
    return raw
def write(p,raw):
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    syncdir(p.parent);assert rawfile(p,len(raw))==raw
    return pin(raw)
write(out/'INTENT.json',can({'normal_job':job,'plan':plan,'prior_binary_write_index8':'MCP timeout; execution history remains UNKNOWN',
    'new_candidate_or_model_or_target':0,'overwrite_allowed':False}))
errors=[];observations=[];originals=[];bundle=None
try:
    for i,row in enumerate(rows):
        p=Path(row['destination']);assert p.parent in (ROOT,ROOT/'environment_actual_v1')
        expected={k:row[k] for k in ('bytes','sha256')};assert row['bytes']<512<<10
        created=False;race_existing=False
        if not p.exists():
            assert i in (8,9),'Previously confirmed immutable original is missing'
            raw=base64.b64decode(request['complete_bytes_base64'][str(i)],validate=True);assert pin(raw)==expected
            tmp=p.with_name('.cpu28-transfer-%d-%d.tmp'%(i,os.getpid()))
            write(tmp,raw)
            try:os.link(tmp,p);created=True
            except FileExistsError:race_existing=True
            tmp.unlink();syncdir(p.parent)
        raw=rawfile(p,row['bytes']);assert pin(raw)==expected
        originals.append({'path':str(p),'original_utf8':raw.decode('utf-8'),**expected})
        observations.append({'index':i,'path':str(p),'created':created,'existing_won_publication_race':race_existing,
                             'complete_sha_readback':True,**expected})
    body=can({'schema':'ndu.cpu28.ten-originals-readback.v1','normal_job':job,'originals':originals})
    assert len(body)<2<<20
    packed=gzip.compress(body,compresslevel=6,mtime=0);assert len(packed)<512<<10
    bundle=write(out/'TEN_ORIGINALS.json.gz',packed)
    process={'schema':'ndu.cpu28.rog-metadata-reconcile.v1','passed':True,'normal_job':job,'files':observations,
      'full_original_bytes':sum(x['bytes'] for x in observations),'bundle':bundle,'uncompressed_bundle':pin(body),
      'prior_binary_write_index8_history':'UNKNOWN; current file state separately confirmed',
      'ROG_scientific_environment_changed':False,'candidate_installation':False,'model_media_target_calls':0,
      'wall_seconds':time.monotonic()-start}
    receipt=write(out/'RECEIPT.json',can(process))
    print(json.dumps({'passed':True,'normal_job':job,'receipt':receipt,'report':process,
       'bundle_original_base64':base64.b64encode(packed).decode()},sort_keys=True,separators=(',',':')))
except BaseException as exc:
    failure={'passed':False,'normal_job':job,'error':repr(exc),'traceback':traceback.format_exc(),'files':observations,
             'original_write_index8_history':'UNKNOWN','wall_seconds':time.monotonic()-start,'model_media_target_calls':0}
    write(out/'FAILURE.json',can(failure));print(json.dumps(failure,sort_keys=True));raise
