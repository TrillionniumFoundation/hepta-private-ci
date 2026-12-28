"""Prepare complete existing active-mask originals in Git; no science or push."""
from pathlib import Path
import hashlib, json, os, resource, signal, stat, subprocess, time

ROOT=Path('/home/qian-qi/work/ndu-artifact-publication-29c21622-v1')
REPO=ROOT/'repo.git'
STAGE=ROOT/'prepared_active_originals_v1'
FILES=STAGE/'files'
BASE='f65b3774c018b258899caa7805f23d3b7c3acd05'
BRANCH='research/ndu-output-control-20261225-29c216'
URL='https://github.com/TrillionniumFoundation/hepta-private-ci.git'
PREFIX='experiments/multimodal_output_portfolio/active_mask_fixed76_29c216_v1/actual'
ACT=Path('/home/qian-qi/work/ndu-active-mask-fixed76-29c21622-v1')
PRODUCER=ACT/'first_qualification_v1'
READER=ACT/'first_saved_readback_v1'
ARCHIVE={'bytes':142489808,'sha256':'a56e228bd68c1b235aa4131270c4ea24b578ed1d0078ce58470b9261347846da'}
READER_ARCHIVE={'bytes':3784582,'sha256':'1377d2d78f0fef3136388601eeccca98ed2a66c0d2036a141081e9bd548fe69c'}

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canon(v):return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def raw(path,cap):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        a=os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError('Bounded regular original')
        chunks=[]
        while True:
            b=os.read(fd,1<<20)
            if not b:break
            chunks.append(b)
        b=b''.join(chunks);z=os.fstat(fd)
        if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)!=(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns) or len(b)!=a.st_size:raise ValueError('Original changed')
        return b
    finally:os.close(fd)

def save(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    if raw(path,len(b))!=b:raise ValueError('Exact write readback')

sequence=0
def git(*args):
    global sequence
    sequence+=1;stem=STAGE/('GIT_%03d'%sequence)
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GIT_INDEX_FILE=str(STAGE/'prepared.index'),GIT_NO_LAZY_FETCH='1')
    save(Path(str(stem)+'.request.json'),canon({'args':list(args),'timeout_seconds':60}))
    try:
        p=subprocess.run(['/usr/bin/git','--git-dir',str(REPO),*args],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
    except subprocess.TimeoutExpired as e:
        save(Path(str(stem)+'.stdout.original'),e.stdout or b'');save(Path(str(stem)+'.stderr.original'),e.stderr or b'')
        save(Path(str(stem)+'.return.json'),canon({'timeout':True,'seconds':60}));raise
    save(Path(str(stem)+'.stdout.original'),p.stdout);save(Path(str(stem)+'.stderr.original'),p.stderr)
    save(Path(str(stem)+'.return.json'),canon({'returncode':p.returncode}))
    if p.returncode:raise RuntimeError('Git failed; complete originals at '+str(stem))
    return p.stdout.decode()

def main():
    began=time.monotonic();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(300,330));resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    signal.signal(signal.SIGALRM,lambda *unused:os._exit(124));signal.alarm(600)
    STAGE.mkdir(mode=0o700);FILES.mkdir(mode=0o700)
    if git('config','--get','remote.origin.url').strip()!=URL:raise ValueError('Repository identity')
    if git('rev-parse',BASE+'^{commit}').strip()!=BASE:raise ValueError('Existing exact parent')
    git('read-tree',BASE)
    additions={}
    def add(name,b,expected=None):
        if expected is not None and pin(b)!=expected:raise ValueError('Exact observed original '+name)
        rel=PREFIX+'/'+name;path=FILES/rel;save(path,b)
        blob=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        if git('hash-object','-w','--no-filters',str(path)).strip()!=blob:raise ValueError('Complete original Git object')
        git('update-index','--add','--cacheinfo','100644,'+blob+','+rel)
        additions[rel]=dict(pin(b),git_blob_sha1=blob)
        return dict(path=rel,**additions[rel])
    producer_receipt=raw(PRODUCER/'RECEIPT.json',65536)
    if pin(producer_receipt)!={'bytes':1040,'sha256':'172dc185c1ef5d0d30c370ccbf8c39491dcf0f64dd4a3520d86479656ce238dd'}:raise ValueError('Original producer receipt')
    pr=json.loads(producer_receipt)
    if pr['passed'] is not True or pr['error'] is not None or pr['preservation_errors']:raise ValueError('Producer conjunctive success')
    reader_receipt=raw(ACT/'first_saved_readback_v1.RECEIPT.json',65536)
    if pin(reader_receipt)!={'bytes':2914,'sha256':'f00ac776ae0ae073f7600700bb05a64733f946348a5a710dee0fe8290a8415e1'}:raise ValueError('Original reader receipt')
    rr=json.loads(reader_receipt)
    if not rr['passed'] or rr['error'] is not None or rr['checks']!=8689 or rr['scientific_calls']!=0:raise ValueError('Reader actual scope')
    add('producer/RECEIPT.json',producer_receipt)
    for name,expected in [('ARCHIVE_REPORT.json',pr['archive_report']),('RESULT.json',{'bytes':322074,'sha256':'da3eb9a34bfa0f7591bb3482a1ca05418c42c846e5835a204f5b859ccb2ebdec'})]:
        add('producer/'+name,raw(PRODUCER/('run/'+name if name=='RESULT.json' else name),16<<20),{k:expected[k] for k in ('bytes','sha256')})
    fd=os.open(PRODUCER/'ORIGINALS.zip',os.O_RDONLY|os.O_NOFOLLOW)
    parts=[];whole=hashlib.sha256();offset=0
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=ARCHIVE['bytes']:raise ValueError('Whole original archive')
        with os.fdopen(fd,'rb',closefd=False) as f:
            for i in range(9):
                b=f.read(16<<20)
                if not b:raise ValueError('Nine fixed complete archive parts')
                p=add('producer_originals/ORIGINALS.zip.part%04d'%i,b);p['offset']=offset
                parts.append(p);offset+=len(b);whole.update(b)
            if f.read(1):raise ValueError('Archive EOF')
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError('Archive changed')
    finally:os.close(fd)
    if {'bytes':offset,'sha256':whole.hexdigest()}!=ARCHIVE:raise ValueError('Whole partition SHA')
    names=sorted(p.name for p in READER.iterdir())
    if names!=sorted(rr['archive']['members']) or len(names)!=15:raise ValueError('All fifteen reader members')
    for name in names:add('reader/'+name,raw(READER/name,16<<20),rr['archive']['members'][name])
    add('reader_originals/RECEIPT.json',reader_receipt)
    add('reader_originals/ORIGINALS.zip',raw(ACT/'first_saved_readback_v1.original.zip',16<<20),READER_ARCHIVE)
    manifest={'schema':'ndu.complete-active-original-artifact-manifest.v1','archive':ARCHIVE,'ordered_parts':parts,
      'reader_archive':READER_ARCHIVE,'reader_members':rr['archive']['members'],'producer_original_job':'1a2bb691d08-49c7-4ca9',
      'reader_original_job':'1a2bb9b1f44-49c7-5446','new_scientific_calls':0,'part_size_limit':16<<20}
    add('ORIGINAL_ARTIFACT_MANIFEST.json',canon(manifest))
    base={}
    for item in git('ls-tree','-r','-z','--full-tree',BASE).split('\0'):
        if not item:continue
        h,path=item.split('\t',1);mode,kind,blob=h.split()
        if kind not in ('blob','commit'):raise ValueError('Base object kind')
        base[path]=(mode,blob)
    staged={}
    for item in git('ls-files','--stage','-z').split('\0'):
        if not item:continue
        h,path=item.split('\t',1);mode,blob,stage=h.split()
        if stage!='0' or path in staged:raise ValueError('Unique stage-zero entry')
        staged[path]=(mode,blob)
    if len(additions)!=30 or set(base)&set(additions):raise ValueError('Thirty new original paths')
    expected=dict(base);expected.update({k:('100644',v['git_blob_sha1']) for k,v in additions.items()})
    if staged!=expected:raise ValueError('Every base and added entry')
    tree=git('write-tree','--missing-ok').strip()
    commit=git('commit-tree',tree,'-p',BASE,'-m','Preserve complete active-mask fixed76 originals and independent 8689-check readback').strip()
    changed=git('diff-tree','--no-commit-id','--name-only','-r',BASE,commit).splitlines()
    if len(changed)!=len(additions) or set(changed)!=set(additions):raise ValueError('Exact prepared diff')
    result={'schema':'ndu.complete-active-original-prepared-commit.v1','passed':True,'prepared_commit':commit,'prepared_tree':tree,
      'expected_parent':BASE,'branch':BRANCH,'base_entries_checked':len(base),'files':additions,'whole_archive':ARCHIVE,
      'reader_archive':READER_ARCHIVE,'parts':9,'remote_ref_written':False,'remote_ref_recheck_required':True,'scientific_calls':0,
      'wall_seconds':time.monotonic()-began}
    save(STAGE/'RESULT.json',canon(result));print(json.dumps({k:v for k,v in result.items() if k!='files'},sort_keys=True),flush=True)

if __name__=='__main__':main()
